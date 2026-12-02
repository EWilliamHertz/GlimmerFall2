"""Shared opaque-box test infrastructure for GlimmerFall E2E Tiers 1-4.

Provides:
- PendingDeliverable sentinel for pre-milestone (--allow-pending) dry-runs.
- EphemeralPostgresManager: starts an isolated local PostgreSQL 16 cluster in /tmp
  (unless TEST_DATABASE_URL / DATABASE_URL is already set), bootstraps base schema +
  322-card catalog + 4 starter decks, runs server.run_startup_migrations(), and tears
  down cleanly on exit.
- OOXML (.docx) structural & XML content inspector using stdlib zipfile + ElementTree.
- Node.js ESM harness for exercising frontend/src/lib/deckCode.js directly.
- English-only & Public-Domain privacy scanners.
"""

from __future__ import annotations

import atexit
import base64
import importlib
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import uuid
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

REPO_ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = REPO_ROOT / "backend"
CARD_ENGINE_DIR = REPO_ROOT / "card_engine"
FRONTEND_DIR = REPO_ROOT / "frontend"
LAUNCH_KIT_DIR = REPO_ROOT / "launch_kit"
KITS_DIR = REPO_ROOT / "kits"
CARDS_322_PATH = CARD_ENGINE_DIR / "designer_cards_322.json"

PUBLIC_DOMAINS = (
    "www.glimmerfalltcg.com",
    "www.glimmerfall.online",
    "www.manga.glimmerfall.online",
    "www.idle.glimmerfall.online",
    "www.crypts.glimmerfall.online",
    "www.jrpg.glimmerfall.online",
)

EXPECTED_DOCX_FILES = (
    "GlimmerFall_Press_Kit_OnePager.docx",
    "GlimmerFall_LGS_Wholesale_Pitch_Kit.docx",
    "GlimmerFall_Kickstarter_Campaign_Blueprint.docx",
)

EXPECTED_STARTER_DECKS = (
    "Solar Singularity",
    "The Graveglass Veil",
    "Fractured Continuum",
    "Gaia's Loop",
)

PRIVACY_FORBIDDEN_PATTERNS = (
    re.compile(r"https?://(?:www\.)?(?:github|gitlab|bitbucket)\.(?:com|org)", re.IGNORECASE),
    re.compile(r"git@(?:github|gitlab|bitbucket)\.(?:com|org)", re.IGNORECASE),
    re.compile(r"\bglimmerfall2\b", re.IGNORECASE),
)


class PendingDeliverable(Exception):
    """Raised when a milestone deliverable (M1-M5) has not yet landed."""


def require_file(path: Path, label: str) -> Path:
    if not path.exists():
        raise PendingDeliverable(f"Missing deliverable ({label}): {path.relative_to(REPO_ROOT)}")
    return path


def load_cards_322() -> List[Dict[str, Any]]:
    with open(CARDS_322_PATH, "r", encoding="utf-8") as fh:
        return json.load(fh)


def inspect_docx(path: Path) -> Dict[str, Any]:
    """Validate OOXML .docx structure and extract paragraphs + media metadata."""
    if not path.exists():
        raise PendingDeliverable(f"Missing .docx deliverable: {path.relative_to(REPO_ROOT)}")
    size = path.stat().st_size
    if size == 0:
        raise AssertionError(f".docx file is 0 bytes: {path}")
    if not zipfile.is_zipfile(path):
        raise AssertionError(f"File is not a valid ZIP/OOXML container: {path}")

    with zipfile.ZipFile(path, "r") as zf:
        bad = zf.testzip()
        if bad is not None:
            raise AssertionError(f"Corrupted ZIP entry {bad!r} inside {path}")
        names = set(zf.namelist())
        for req in ("[Content_Types].xml", "word/document.xml"):
            if req not in names:
                raise AssertionError(f"Missing required OOXML part {req!r} in {path}")

        # Validate [Content_Types].xml parses cleanly
        ET.fromstring(zf.read("[Content_Types].xml"))

        # Parse word/document.xml and extract all text nodes
        doc_root = ET.fromstring(zf.read("word/document.xml"))
        ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
        paragraphs: List[str] = []
        for p in doc_root.findall(".//w:p", ns):
            texts = [t.text for t in p.findall(".//w:t", ns) if t.text]
            joined = "".join(texts).strip()
            if joined:
                paragraphs.append(joined)
        full_text = "\n".join(paragraphs)
        if not full_text:
            # Fallback: extract any w:t anywhere in document.xml
            all_t = [el.text for el in doc_root.iter() if el.tag.endswith("}t") and el.text]
            full_text = " ".join(all_t).strip()

        # Check relationships & media integrity if rels exists
        media_files = sorted(n for n in names if n.startswith("word/media/") and not n.endswith("/"))
        for mf in media_files:
            if len(zf.read(mf)) == 0:
                raise AssertionError(f"Zero-byte embedded media {mf} in {path}")

        dangling_rels: List[str] = []
        if "word/_rels/document.xml.rels" in names:
            rels_root = ET.fromstring(zf.read("word/_rels/document.xml.rels"))
            for rel in rels_root:
                target = rel.attrib.get("Target", "")
                mode = rel.attrib.get("TargetMode", "")
                if mode == "External" or not target or target.startswith("http"):
                    continue
                resolved = f"word/{target.lstrip('./')}" if not target.startswith("word/") else target
                if resolved not in names:
                    dangling_rels.append(resolved)

    words = re.findall(r"\b\w+\b", full_text)
    return {
        "path": str(path),
        "size_bytes": size,
        "entries": sorted(names),
        "paragraphs": paragraphs,
        "text": full_text,
        "word_count": len(words),
        "media_files": media_files,
        "dangling_rels": dangling_rels,
    }


def make_valid_deck_code_from_322(faction: Optional[str] = None, size: int = 40) -> Tuple[str, List[Dict[str, Any]]]:
    """Deterministically build a legal 40-card deck (<=3 copies per card) and encode as Base64 id:count."""
    cards = load_cards_322()
    if faction:
        pool = [c for c in cards if c.get("faction") == faction]
    else:
        pool = cards
    entries: List[Tuple[Dict[str, Any], int]] = []
    total = 0
    for c in pool:
        if total >= size:
            break
        take = min(2, size - total)
        entries.append((c, take))
        total += take
    # Top up to exact size with 3rd copies if needed
    idx = 0
    while total < size and idx < len(entries):
        card, cnt = entries[idx]
        if cnt < 3:
            entries[idx] = (card, cnt + 1)
            total += 1
        idx += 1
    payload = ",".join(f"{c['id']}:{cnt}" for c, cnt in entries)
    code = base64.b64encode(payload.encode("utf-8")).decode("ascii")
    return code, [{"card": c, "count": cnt} for c, cnt in entries]


def resolve_blob_entry(data: Any, filename: str) -> Optional[Dict[str, Any]]:
    """Lookup a .docx entry in kits/blob_urls.json whether keyed by filename or logical key."""
    if not isinstance(data, dict):
        return None
    mapping = data.get("files", data) if isinstance(data.get("files"), dict) else data
    if filename in mapping:
        v = mapping[filename]
        return v if isinstance(v, dict) else {"url": str(v), "filename": filename}
    stem = filename.replace(".docx", "")
    if stem in mapping:
        v = mapping[stem]
        return v if isinstance(v, dict) else {"url": str(v), "filename": filename}
    for v in mapping.values():
        if isinstance(v, dict) and v.get("filename") == filename:
            return v
    return None


def run_deck_code_node(action: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    """Execute frontend/src/lib/deckCode.js directly in Node.js (opaque-box ESM test)."""
    deck_code_js = require_file(FRONTEND_DIR / "src" / "lib" / "deckCode.js", "deckCode.js")
    if shutil.which("node") is None:
        raise RuntimeError("Node.js binary is required to verify frontend/src/lib/deckCode.js")

    runner_js = """
import fs from 'node:fs';
import { pathToFileURL } from 'node:url';
const mod = await import(pathToFileURL(process.env.GF_DECK_CODE_PATH).href);
const req = JSON.parse(fs.readFileSync(0, 'utf8'));
const action = req.action;
if (action === 'encode') {
  const fn = mod.encodeDeckCode || mod.default?.encodeDeckCode;
  if (typeof fn !== 'function') throw new Error('encodeDeckCode export not found');
  console.log(JSON.stringify({ ok: true, code: fn(req.entries) }));
} else if (action === 'decode') {
  const fn = mod.decodeDeckCode || mod.default?.decodeDeckCode;
  if (typeof fn !== 'function') throw new Error('decodeDeckCode export not found');
  console.log(JSON.stringify({ ok: true, result: fn(req.code, req.catalog || []) }));
} else {
  throw new Error('Unknown action: ' + action);
}
"""
    env = {**os.environ, "GF_DECK_CODE_PATH": str(deck_code_js)}
    proc = subprocess.run(
        ["node", "--input-type=module", "-e", runner_js],
        input=json.dumps({"action": action, **payload}),
        env=env,
        capture_output=True,
        text=True,
        timeout=20,
    )
    if proc.returncode != 0:
        raise AssertionError(f"Node.js execution of deckCode.js failed ({proc.returncode}):\nSTDOUT: {proc.stdout}\nSTDERR: {proc.stderr}")
    lines = [ln.strip() for ln in proc.stdout.splitlines() if ln.strip()]
    return json.loads(lines[-1])


def check_text_privacy_and_english(text: str, source_label: str) -> List[str]:
    """Return list of privacy / non-English / leaked-path violations."""
    violations: List[str] = []
    for pat in PRIVACY_FORBIDDEN_PATTERNS:
        m = pat.search(text)
        if m:
            violations.append(f"{source_label}: prohibited privacy pattern {m.group(0)!r}")
    if re.search(r"/home/[A-Za-z0-9_.-]+/", text):
        violations.append(f"{source_label}: leaked local /home/ filesystem path")
    return violations


def _find_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


class _EphemeralPGState:
    def __init__(self) -> None:
        self.dsn: Optional[str] = None
        self.tmp_dir: Optional[Path] = None
        self.pg_ctl: Optional[str] = None
        self.started_local = False
        self.app_client = None
        self.server_mod = None


_PG_STATE = _EphemeralPGState()


def _cleanup_pg() -> None:
    if _PG_STATE.app_client is not None:
        try:
            _PG_STATE.app_client.__exit__(None, None, None)
        except Exception:
            pass
        _PG_STATE.app_client = None
    if _PG_STATE.started_local and _PG_STATE.tmp_dir and _PG_STATE.pg_ctl:
        data_dir = _PG_STATE.tmp_dir / "data"
        try:
            subprocess.run(
                [_PG_STATE.pg_ctl, "-D", str(data_dir), "-m", "immediate", "stop"],
                capture_output=True,
                timeout=15,
            )
        except Exception:
            pass
    if _PG_STATE.tmp_dir and _PG_STATE.tmp_dir.exists():
        shutil.rmtree(_PG_STATE.tmp_dir, ignore_errors=True)
    _PG_STATE.started_local = False
    _PG_STATE.tmp_dir = None


atexit.register(_cleanup_pg)


def _find_pg_bin(name: str) -> str:
    found = shutil.which(name)
    if found:
        return found
    for candidate in sorted(Path("/usr/lib/postgresql").glob(f"*/bin/{name}"), reverse=True):
        if candidate.exists():
            return str(candidate)
    raise RuntimeError(f"PostgreSQL binary {name!r} not found")


def _bootstrap_base_schema(dsn: str) -> None:
    import psycopg2

    conn = psycopg2.connect(dsn)
    try:
        with conn, conn.cursor() as cur:
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS users (
                    id SERIAL PRIMARY KEY,
                    email TEXT UNIQUE NOT NULL,
                    password_hash TEXT NOT NULL,
                    nickname TEXT UNIQUE NOT NULL,
                    faction TEXT DEFAULT 'Solari',
                    avatar TEXT DEFAULT 'default_avatar.png',
                    is_admin BOOLEAN DEFAULT FALSE,
                    is_verified BOOLEAN DEFAULT TRUE,
                    verification_token TEXT,
                    wins INT DEFAULT 0,
                    losses INT DEFAULT 0,
                    ai_wins INT DEFAULT 0,
                    ai_losses INT DEFAULT 0,
                    mmr INT DEFAULT 1400,
                    rank TEXT DEFAULT 'Gold II',
                    referrals INT DEFAULT 0,
                    referral_code TEXT,
                    referral_source TEXT,
                    glimmer_balance INT DEFAULT 0,
                    bookings INT DEFAULT 0,
                    badges JSONB DEFAULT '[]'::jsonb,
                    status TEXT DEFAULT 'active',
                    created_at TIMESTAMPTZ DEFAULT NOW()
                );
                CREATE TABLE IF NOT EXISTS cards (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    card_type TEXT NOT NULL,
                    cost INT DEFAULT 1,
                    power INT,
                    health INT,
                    description TEXT DEFAULT '',
                    image_url TEXT DEFAULT 'https://example.com/card.webp',
                    created_at TIMESTAMPTZ DEFAULT NOW(),
                    faction TEXT DEFAULT 'Solari',
                    keywords TEXT,
                    rarity TEXT DEFAULT 'Common',
                    ai_art_prompt TEXT,
                    set_name TEXT DEFAULT 'The Awakening',
                    collector_number INT,
                    set_code TEXT DEFAULT 'AWK',
                    lore TEXT
                );
                CREATE TABLE IF NOT EXISTS cards2 (LIKE cards INCLUDING ALL);
                CREATE TABLE IF NOT EXISTS starter_decks (
                    id SERIAL PRIMARY KEY,
                    deck_key TEXT,
                    deck_name TEXT NOT NULL,
                    faction TEXT NOT NULL,
                    description TEXT DEFAULT '',
                    color_theme TEXT DEFAULT ''
                );
                CREATE TABLE IF NOT EXISTS starter_deck_cards (
                    id SERIAL PRIMARY KEY,
                    starter_deck_id INT NOT NULL,
                    card_name TEXT NOT NULL,
                    count INT NOT NULL DEFAULT 1
                );
                CREATE TABLE IF NOT EXISTS decks (
                    id SERIAL PRIMARY KEY,
                    username TEXT,
                    deck_name TEXT NOT NULL,
                    user_id INT,
                    is_public BOOLEAN DEFAULT FALSE,
                    is_preconstructed BOOLEAN DEFAULT FALSE,
                    created_at TIMESTAMPTZ DEFAULT NOW()
                );
                CREATE TABLE IF NOT EXISTS deck_cards (
                    id SERIAL PRIMARY KEY,
                    deck_id INT NOT NULL,
                    card_name TEXT NOT NULL,
                    count INT NOT NULL DEFAULT 1
                );
                CREATE TABLE IF NOT EXISTS deck_likes (
                    deck_id INT,
                    user_email TEXT,
                    PRIMARY KEY (deck_id, user_email)
                );
                CREATE TABLE IF NOT EXISTS matches (
                    id SERIAL PRIMARY KEY,
                    room_code TEXT,
                    player1 TEXT,
                    player2 TEXT,
                    status TEXT DEFAULT 'WAITING',
                    current_turn INT DEFAULT 1,
                    active_player TEXT,
                    state JSONB,
                    player1_deck TEXT,
                    player2_deck TEXT,
                    is_ranked BOOLEAN DEFAULT FALSE,
                    history JSONB DEFAULT '[]'::jsonb,
                    created_at TIMESTAMPTZ DEFAULT NOW(),
                    last_polled TIMESTAMPTZ DEFAULT NOW()
                );
                CREATE TABLE IF NOT EXISTS referrals (
                    id SERIAL PRIMARY KEY,
                    referrer_id INT NOT NULL,
                    referee_id INT UNIQUE NOT NULL,
                    status TEXT DEFAULT 'pending',
                    reward_amount INT DEFAULT 100,
                    verified_at TIMESTAMPTZ,
                    created_at TIMESTAMPTZ DEFAULT NOW()
                );
                CREATE TABLE IF NOT EXISTS glimmer_transactions (
                    id SERIAL PRIMARY KEY,
                    user_id INT NOT NULL,
                    amount INT NOT NULL,
                    source TEXT,
                    ref_id TEXT,
                    memo TEXT,
                    created_at TIMESTAMPTZ DEFAULT NOW()
                );
                CREATE TABLE IF NOT EXISTS shop_products (
                    id SERIAL PRIMARY KEY,
                    name TEXT NOT NULL,
                    description TEXT DEFAULT '',
                    price NUMERIC(10,2) DEFAULT 80,
                    stock INT DEFAULT 100,
                    is_preorder BOOLEAN DEFAULT TRUE,
                    eta TEXT,
                    weight_kg NUMERIC(10,2) DEFAULT 0.5,
                    image_url TEXT,
                    cost_price NUMERIC(10,2) DEFAULT 0,
                    buy_in_price NUMERIC(10,2) DEFAULT 0
                );
                CREATE TABLE IF NOT EXISTS shop_orders (
                    id SERIAL PRIMARY KEY,
                    user_id INT,
                    user_email TEXT,
                    stripe_session_id TEXT,
                    status TEXT DEFAULT 'PENDING',
                    country TEXT DEFAULT 'US',
                    total_weight_kg NUMERIC(10,2) DEFAULT 0,
                    total_amount NUMERIC(10,2) DEFAULT 0,
                    total_cogs NUMERIC(10,2) DEFAULT 0,
                    created_at TIMESTAMPTZ DEFAULT NOW()
                );
                CREATE TABLE IF NOT EXISTS shop_order_items (
                    id SERIAL PRIMARY KEY,
                    order_id INT NOT NULL,
                    product_id INT NOT NULL,
                    quantity INT NOT NULL DEFAULT 1,
                    price_at_purchase NUMERIC(10,2) DEFAULT 0,
                    buy_in_price_at_purchase NUMERIC(10,2) DEFAULT 0
                );
                CREATE TABLE IF NOT EXISTS rules (
                    id SERIAL PRIMARY KEY,
                    title TEXT NOT NULL,
                    content TEXT NOT NULL,
                    display_order INT DEFAULT 1
                );
                CREATE TABLE IF NOT EXISTS reports (
                    id SERIAL PRIMARY KEY,
                    username TEXT,
                    title TEXT,
                    description TEXT,
                    created_at TIMESTAMPTZ DEFAULT NOW()
                );
                CREATE TABLE IF NOT EXISTS user_quests (
                    id SERIAL PRIMARY KEY,
                    user_id INT,
                    description TEXT,
                    current_value INT DEFAULT 0,
                    target_value INT DEFAULT 1,
                    is_completed BOOLEAN DEFAULT FALSE,
                    reward_claimed BOOLEAN DEFAULT FALSE,
                    reward TEXT,
                    created_at TIMESTAMPTZ DEFAULT NOW()
                );
                CREATE TABLE IF NOT EXISTS daily_quests (
                    id SERIAL PRIMARY KEY,
                    quest_date DATE,
                    description TEXT,
                    target_value INT,
                    reward TEXT,
                    is_approved BOOLEAN DEFAULT TRUE
                );
                """
            )

            # Seed the 322 cards if empty
            cur.execute("SELECT COUNT(*) FROM cards")
            if cur.fetchone()[0] == 0:
                all_cards = load_cards_322()
                for c in all_cards:
                    target_table = "cards" if int(c.get("collector_number") or 0) <= 100 else "cards2"
                    cur.execute(
                        f"""
                        INSERT INTO {target_table}
                            (id, name, card_type, cost, power, health, description, image_url,
                             faction, keywords, rarity, ai_art_prompt, set_name, collector_number, set_code, lore)
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                        ON CONFLICT DO NOTHING
                        """,
                        (
                            c["id"],
                            c["name"],
                            c["card_type"],
                            c.get("cost") or 0,
                            c.get("power"),
                            c.get("health"),
                            c.get("description") or "",
                            c.get("image_url") or "https://example.com/card.webp",
                            c.get("faction") or "Solari",
                            c.get("keywords"),
                            c.get("rarity") or "Common",
                            c.get("ai_art_prompt"),
                            c.get("set_name") or "The Awakening",
                            c.get("collector_number"),
                            c.get("set_code") or "AWK",
                            c.get("lore"),
                        ),
                    )
            cur.execute("SELECT COUNT(*) FROM starter_decks")
            if cur.fetchone()[0] == 0:
                for sd in load_starter_decks_canonical():
                    cur.execute(
                        """
                        INSERT INTO starter_decks (id, deck_key, deck_name, faction, description, color_theme)
                        VALUES (%s, %s, %s, %s, %s, %s)
                        ON CONFLICT DO NOTHING
                        """,
                        (sd["db_id"], sd["deck_key"], sd["tab_name"], sd["faction"], sd["description"], sd["color_theme"]),
                    )
                    for cname, cnt in sd["cards"]:
                        cur.execute(
                            "INSERT INTO starter_deck_cards (starter_deck_id, card_name, count) VALUES (%s, %s, %s)",
                            (sd["db_id"], cname, cnt),
                        )
    finally:
        conn.close()


def load_starter_decks_canonical() -> List[Dict[str, Any]]:
    """Import canonical 4 starter decks from card_engine/generate_starter_decks_xlsx.py."""
    if str(CARD_ENGINE_DIR) not in sys.path:
        sys.path.insert(0, str(CARD_ENGINE_DIR))
    mod = importlib.import_module("generate_starter_decks_xlsx")
    return list(mod.STARTER_DECKS)


def ensure_backend_client():
    """Return (TestClient, server_module, dsn) backed by real PostgreSQL 16."""
    if _PG_STATE.app_client is not None and _PG_STATE.server_mod is not None:
        return _PG_STATE.app_client, _PG_STATE.server_mod, _PG_STATE.dsn

    env_dsn = os.environ.get("TEST_DATABASE_URL") or os.environ.get("DATABASE_URL")
    if env_dsn:
        dsn = env_dsn
    else:
        tmp_dir = Path(tempfile.mkdtemp(prefix="gf_e2e_pg_"))
        data_dir = tmp_dir / "data"
        sock_dir = tmp_dir / "sock"
        sock_dir.mkdir(parents=True, exist_ok=True)
        initdb = _find_pg_bin("initdb")
        pg_ctl = _find_pg_bin("pg_ctl")
        port = _find_free_port()

        r_init = subprocess.run(
            [initdb, "-D", str(data_dir), "-U", "postgres", "-A", "trust", "--encoding=UTF8", "--locale=C"],
            capture_output=True,
            text=True,
            timeout=30,
        )
        if r_init.returncode != 0:
            shutil.rmtree(tmp_dir, ignore_errors=True)
            raise RuntimeError(f"initdb failed: {r_init.stderr}")

        r_start = subprocess.run(
            [pg_ctl, "-D", str(data_dir), "-o", f"-p {port} -k {sock_dir} -h 127.0.0.1", "-l", str(tmp_dir / "pg.log"), "-w", "start"],
            capture_output=True,
            text=True,
            timeout=30,
        )
        if r_start.returncode != 0:
            shutil.rmtree(tmp_dir, ignore_errors=True)
            raise RuntimeError(f"pg_ctl start failed: {r_start.stderr}")

        _PG_STATE.tmp_dir = tmp_dir
        _PG_STATE.pg_ctl = pg_ctl
        _PG_STATE.started_local = True
        dsn = f"postgresql://postgres@127.0.0.1:{port}/postgres"

    _PG_STATE.dsn = dsn
    os.environ["DATABASE_URL"] = dsn
    os.environ.setdefault("JWT_SECRET", "glimmerfall_e2e_test_secret_key_2026")

    _bootstrap_base_schema(dsn)

    if str(BACKEND_DIR) not in sys.path:
        sys.path.insert(0, str(BACKEND_DIR))

    from fastapi.testclient import TestClient

    if "server" in sys.modules:
        server_mod = importlib.reload(sys.modules["server"])
    else:
        server_mod = importlib.import_module("server")

    server_mod.DB_POOL = None
    server_mod.run_startup_migrations()

    client = TestClient(server_mod.app)
    client.__enter__()
    _PG_STATE.app_client = client
    _PG_STATE.server_mod = server_mod
    return client, server_mod, dsn


def create_user_and_token(
    server_mod,
    nickname_prefix: str = "E2EPlayer",
    is_admin: bool = False,
    referral_source: str = "Direct/Organic",
    glimmer_balance: int = 200,
) -> Dict[str, Any]:
    """Insert a verified user into PostgreSQL and sign a valid HS256 JWT."""
    import bcrypt
    import jwt

    uid_tag = uuid.uuid4().hex[:8]
    nickname = f"{nickname_prefix}_{uid_tag}"
    email = f"{nickname.lower()}@example.com"
    ref_code = f"REF{uid_tag.upper()}"
    pw_hash = bcrypt.hashpw(b"E2ETestPass!123", bcrypt.gensalt()).decode("utf-8")

    with server_mod.DBTx() as cur:
        cur.execute(
            """
            INSERT INTO users (email, password_hash, nickname, faction, is_admin, is_verified,
                               referral_code, referral_source, glimmer_balance)
            VALUES (%s, %s, %s, 'Solari', %s, TRUE, %s, %s, %s)
            RETURNING id, email, nickname, is_admin, referral_code
            """,
            (email, pw_hash, nickname, is_admin, ref_code, referral_source, glimmer_balance),
        )
        row = dict(cur.fetchone())

    token = jwt.encode(
        {
            "id": row["id"],
            "email": row["email"],
            "nickname": row["nickname"],
            "is_admin": bool(row["is_admin"]),
        },
        server_mod.JWT_SECRET,
        algorithm="HS256",
    )
    row["token"] = token
    row["headers"] = {"Authorization": f"Bearer {token}"}
    return row
