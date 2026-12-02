import os
import json
import logging
import re
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, APIRouter, HTTPException, Query, Request
from starlette.middleware.cors import CORSMiddleware
from dotenv import load_dotenv
from pydantic import BaseModel
import psycopg2
from psycopg2.extras import RealDictCursor, Json
from psycopg2 import pool as pgpool

import game_engine as ge
import resend
import bcrypt
import jwt
import datetime
import uuid
from pydantic import BaseModel, Field

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / ".env")

import stripe
stripe.api_key = os.environ.get("STRIPE_SECRET_KEY")

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("glimmerfall")

DATABASE_URL = os.environ.get("DATABASE_URL", "")
if not DATABASE_URL:
    logger.warning("DATABASE_URL environment variable is not set. Ensure .env is loaded.")

CARDBACK_URL = os.environ.get("CARDBACK_URL", "")

JWT_SECRET = os.environ.get("JWT_SECRET") or "glimmerfall_super_secret_key"
if not os.environ.get("JWT_SECRET"):
    logger.warning("JWT_SECRET not set; using development default. Set JWT_SECRET in production!")


def get_user_from_request(request: Request):
    auth = request.headers.get("Authorization")
    if not auth or not auth.startswith("Bearer "):
        return None
    token = auth.split(" ")[1]
    try:
        return jwt.decode(token, JWT_SECRET, algorithms=["HS256"])
    except:
        return None

def get_rank_tier(mmr: int) -> dict:
    """
    Computes competitive seasonal tier and division based on Elo/MMR rating.
    - Master: 2000+
    - Diamond: 1800 - 1999 (II: 1800-1899, I: 1900-1999)
    - Platinum: 1600 - 1799 (II: 1600-1699, I: 1700-1799)
    - Gold: 1400 - 1599 (II: 1400-1499, I: 1500-1599)
    - Silver: 1200 - 1399 (II: 1200-1299, I: 1300-1399)
    - Bronze: 0 - 1199 (II: 0-999, I: 1000-1199)
    """
    val = int(mmr if mmr is not None else 1400)
    if val >= 2000:
        return {
            "tier": "Master",
            "division": "I",
            "name": "Master",
            "badge": "master",
            "color": "#FF4500",
            "min_mmr": 2000,
            "max_mmr": 3000,
            "tier_rank": 6
        }
    elif val >= 1800:
        div = "I" if val >= 1900 else "II"
        return {
            "tier": "Diamond",
            "division": div,
            "name": f"Diamond {div}",
            "badge": "diamond",
            "color": "#B9F2FF",
            "min_mmr": 1800,
            "max_mmr": 1999,
            "tier_rank": 5
        }
    elif val >= 1600:
        div = "I" if val >= 1700 else "II"
        return {
            "tier": "Platinum",
            "division": div,
            "name": f"Platinum {div}",
            "badge": "platinum",
            "color": "#00BFFF",
            "min_mmr": 1600,
            "max_mmr": 1799,
            "tier_rank": 4
        }
    elif val >= 1400:
        div = "I" if val >= 1500 else "II"
        return {
            "tier": "Gold",
            "division": div,
            "name": f"Gold {div}",
            "badge": "gold",
            "color": "#F2A900",
            "min_mmr": 1400,
            "max_mmr": 1599,
            "tier_rank": 3
        }
    elif val >= 1200:
        div = "I" if val >= 1300 else "II"
        return {
            "tier": "Silver",
            "division": div,
            "name": f"Silver {div}",
            "badge": "silver",
            "color": "#C0C0C0",
            "min_mmr": 1200,
            "max_mmr": 1399,
            "tier_rank": 2
        }
    else:
        div = "I" if val >= 1000 else "II"
        return {
            "tier": "Bronze",
            "division": div,
            "name": f"Bronze {div}",
            "badge": "bronze",
            "color": "#CD7F32",
            "min_mmr": 0,
            "max_mmr": 1199,
            "tier_rank": 1
        }


import queue as _queue
import threading
import time as _time

DB_POOL = None
DB_POOL_MAX = int(os.environ.get("DB_POOL_MAX", "4" if os.environ.get("VERCEL") else "24"))
DB_IDLE_TTL = 180.0  # recycle idle sockets before Neon's 300s idle drop
DB_SEM = threading.BoundedSemaphore(DB_POOL_MAX)


class _WarmLifoPool:
    """Lock-free LIFO connection pool that keeps up to `maxconn` warm connections
    alive (unlike psycopg2's SimpleConnectionPool which closes every connection
    above `minconn` on putconn and holds a global lock during TLS connect)."""

    def __init__(self, maxconn: int, dsn: str):
        self.maxconn = maxconn
        self.dsn = dsn
        self._idle = _queue.LifoQueue(maxsize=maxconn)
        self._ts = {}

    def _open_new(self):
        conn = psycopg2.connect(
            dsn=self.dsn,
            connect_timeout=8,
            keepalives=1,
            keepalives_idle=30,
            keepalives_interval=10,
            keepalives_count=5,
        )
        self._ts[id(conn)] = _time.monotonic()
        return conn

    def getconn(self):
        now = _time.monotonic()
        while True:
            try:
                conn = self._idle.get_nowait()
            except _queue.Empty:
                return self._open_new()
            last_used = self._ts.pop(id(conn), 0.0)
            if conn.closed or (now - last_used) > DB_IDLE_TTL:
                try:
                    conn.close()
                except Exception:
                    pass
                continue
            return conn

    def putconn(self, conn, close=False):
        if conn is None:
            return
        self._ts.pop(id(conn), None)
        if close or conn.closed:
            try:
                conn.close()
            except Exception:
                pass
            return
        try:
            status = conn.info.transaction_status
            if status == psycopg2.extensions.TRANSACTION_STATUS_UNKNOWN:
                conn.close()
                return
            if status != psycopg2.extensions.TRANSACTION_STATUS_IDLE:
                conn.rollback()
            self._ts[id(conn)] = _time.monotonic()
            self._idle.put_nowait(conn)
        except Exception:
            try:
                conn.close()
            except Exception:
                pass

    def closeall(self):
        while True:
            try:
                conn = self._idle.get_nowait()
            except _queue.Empty:
                break
            self._ts.pop(id(conn), None)
            try:
                conn.close()
            except Exception:
                pass


def init_db_pool():
    global DB_POOL, DB_SEM
    if not DATABASE_URL:
        DB_POOL = None
        return
    try:
        DB_SEM = threading.BoundedSemaphore(DB_POOL_MAX)
        DB_POOL = _WarmLifoPool(DB_POOL_MAX, dsn=DATABASE_URL)
        logger.info("Database connection pool initialized successfully")
    except Exception as e:
        logger.error(f"Failed to initialize database connection pool: {e}")
        DB_POOL = None

init_db_pool()


def _acquire_pooled_conn():
    global DB_POOL
    if DB_POOL is None:
        init_db_pool()
    if DB_POOL is None:
        raise HTTPException(status_code=503, detail="Database unavailable")
    if not DB_SEM.acquire(timeout=10.0):
        raise HTTPException(status_code=503, detail="Database busy, please retry")
    try:
        return DB_POOL.getconn()
    except Exception:
        DB_SEM.release()
        raise


def _release_pooled_conn(conn, close=False):
    try:
        if conn and DB_POOL:
            DB_POOL.putconn(conn, close=close)
    finally:
        try:
            DB_SEM.release()
        except ValueError:
            pass


class DB:
    """Resilient DB context manager. Queues burst requests via DB_SEM and recycles
    dropped SSL connections cleanly, including cold-wake connect retries."""

    def __enter__(self):
        self.conn = None
        self.cur = None
        last_err = None
        for attempt in range(3):
            try:
                self.conn = _acquire_pooled_conn()
                self.conn.autocommit = True
                self.cur = self.conn.cursor(cursor_factory=RealDictCursor)
                self.cur.execute("SELECT 1")
                return self.cur
            except (psycopg2.OperationalError, psycopg2.InterfaceError) as e:
                last_err = e
                if self.conn is not None:
                    _release_pooled_conn(self.conn, close=True)
                    self.conn = None
                if attempt < 2:
                    _time.sleep(0.15 * (attempt + 1))
        raise HTTPException(status_code=503, detail="Database reconnecting, please try again.") from last_err

    def __exit__(self, exc_type, *a):
        try:
            if self.cur:
                self.cur.close()
        except Exception:
            pass
        if self.conn:
            _release_pooled_conn(self.conn, close=exc_type is not None)
            self.conn = None


class DBTx:
    """Transactional DB context manager (autocommit=False).

    Commits on clean exit, rolls back on exception, and restores autocommit=True
    before returning the connection to DB_POOL so pooled connections stay clean.
    """

    def __enter__(self):
        self.conn = None
        self.cur = None
        last_err = None
        for attempt in range(3):
            try:
                self.conn = _acquire_pooled_conn()
                self.conn.autocommit = True
                self.cur = self.conn.cursor(cursor_factory=RealDictCursor)
                self.cur.execute("SELECT 1")
                self.conn.autocommit = False
                return self.cur
            except (psycopg2.OperationalError, psycopg2.InterfaceError) as e:
                last_err = e
                if self.conn is not None:
                    _release_pooled_conn(self.conn, close=True)
                    self.conn = None
                if attempt < 2:
                    _time.sleep(0.15 * (attempt + 1))
        raise HTTPException(status_code=503, detail="Database reconnecting, please try again.") from last_err

    def __exit__(self, exc_type, *a):
        bad_conn = False
        try:
            if self.conn:
                if exc_type is None:
                    self.conn.commit()
                else:
                    self.conn.rollback()
        except Exception:
            bad_conn = True
        try:
            if self.cur:
                self.cur.close()
        except Exception:
            pass
        if self.conn:
            if not bad_conn:
                try:
                    self.conn.autocommit = True
                except Exception:
                    bad_conn = True
            _release_pooled_conn(self.conn, close=bad_conn)
            self.conn = None


def run_startup_migrations():
    if not DATABASE_URL:
        return
    from migrations.remodel_2026_11 import run_statements
    with DBTx() as cur:
        run_statements(cur)
        cur.execute("ALTER TABLE users ADD COLUMN IF NOT EXISTS glimmer_pass_id TEXT;")
        cur.execute("ALTER TABLE users ADD COLUMN IF NOT EXISTS unlocked_sleeves JSONB NOT NULL DEFAULT '[\"default\"]'::jsonb;")
        cur.execute("ALTER TABLE users ADD COLUMN IF NOT EXISTS equipped_sleeve TEXT NOT NULL DEFAULT 'default';")
        cur.execute("ALTER TABLE users ADD COLUMN IF NOT EXISTS digital_packs INTEGER NOT NULL DEFAULT 0;")
        cur.execute("ALTER TABLE users ADD COLUMN IF NOT EXISTS unlocked_cosmetics JSONB NOT NULL DEFAULT '[]'::jsonb;")
        cur.execute("""
            CREATE TABLE IF NOT EXISTS redemption_batches (
                batch_id TEXT PRIMARY KEY,
                product_type TEXT NOT NULL,
                label TEXT NOT NULL,
                quantity INTEGER NOT NULL,
                rewards JSONB NOT NULL DEFAULT '{}'::jsonb,
                created_by TEXT,
                created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
            );
        """)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS redemption_codes (
                code_hash TEXT PRIMARY KEY,
                code_prefix TEXT NOT NULL,
                batch_id TEXT NOT NULL REFERENCES redemption_batches(batch_id) ON DELETE CASCADE,
                product_type TEXT NOT NULL,
                rewards JSONB NOT NULL DEFAULT '{}'::jsonb,
                redeemed_by_user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
                redeemed_at TIMESTAMPTZ,
                created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
            );
        """)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS collector_waitlist (
                id SERIAL PRIMARY KEY,
                email TEXT NOT NULL UNIQUE,
                interest_tier TEXT NOT NULL DEFAULT 'founder_box',
                quantity INTEGER NOT NULL DEFAULT 1,
                source TEXT NOT NULL DEFAULT 'shop',
                created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
            );
        """)
        import tournaments as _tournaments
        _tournaments.ensure_tournament_tables(cur)


app = FastAPI(title="GlimmerFall TCG API")
api = APIRouter(prefix="/api")


def load_cards():
    try:
        with DB() as cur:
            cur.execute("""
                SELECT * FROM (
                    SELECT id, name, card_type, cost, power, health, description, 
                           image_url, created_at, faction, keywords, rarity, 
                           ai_art_prompt, COALESCE(set_name, 'The Awakening') as set_name, 
                           collector_number, COALESCE(set_code, 'AWK') as set_code, lore 
                    FROM cards
                    UNION ALL
                    SELECT id, name, card_type, cost, power, health, description, 
                           image_url, created_at, faction, keywords, rarity, 
                           ai_art_prompt, COALESCE(set_name, 'The Awakening') as set_name, 
                           collector_number, COALESCE(set_code, 'AWK') as set_code, lore 
                    FROM cards2
                ) combined
                ORDER BY collector_number ASC NULLS LAST
            """)
            return [dict(r) for r in cur.fetchall()]
    except Exception as e:
        logger.error(f"Failed to load cards: {e}")
        return []


# ---------------- static content endpoints ----------------

@api.get("/")
def root():
    return {"game": "GlimmerFall TCG", "status": "online", "cardback": CARDBACK_URL}


@api.get("/debug")
def get_debug():
    cards_count = 0
    db_ok = False
    err = None
    try:
        with DB() as cur:
            cur.execute("SELECT count(*) FROM cards")
            cards_count = cur.fetchone()["count"]
            db_ok = True
    except Exception as e:
        err = str(e)
    return {
        "status": "online",
        "db_connected": db_ok,
        "cards_count": cards_count,
        "db_error": err,
        "database_url_target": DATABASE_URL.split("@")[-1] if "@" in DATABASE_URL else "not_configured"
    }


@api.post("/upload")
async def upload_file(request: Request):
    token = os.environ.get("BLOB_READ_WRITE_TOKEN")
    if not token:
        raise HTTPException(status_code=500, detail="Vercel Blob token not configured")
    content = await request.body()
    content_type = request.headers.get("content-type", "application/octet-stream")
    filename = request.headers.get("x-filename", "upload.png")
    clean_name = re.sub(r"[^\w\.\-]", "_", filename)
    pathname = f"glimmerfall/uploads/{int(datetime.datetime.now(datetime.timezone.utc).timestamp())}_{clean_name}"
    
    import urllib.request
    req = urllib.request.Request(
        f"https://blob.vercel-storage.com/{pathname}",
        data=content,
        headers={
            "Authorization": f"Bearer {token}",
            "x-api-version": "7",
            "content-type": content_type
        },
        method="PUT"
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = json.loads(resp.read().decode())
            return {"url": data["url"], "success": True}
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Vercel Blob upload failed: {e}")


RAW_BLOB_ART_FILE = ROOT_DIR / "raw_blob_art.json"


def load_raw_blob_art():
    try:
        with open(RAW_BLOB_ART_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


@api.get("/cards")
def get_cards(set: Optional[str] = None):
    # All 322 cards belong to First Edition: The Awakening (100 base + 222 expansion)
    # Unified in a single catalog ordered by collector_number 1 to 322
    return load_cards()


@api.get("/designer/cards")
def get_designer_cards():
    """Return all 322 cards ordered by collector_number with high-res raw Vercel Blob artwork."""
    cards = load_cards()
    raw_map = load_raw_blob_art()
    enriched = []
    for c in cards:
        item = dict(c)
        raw_override = raw_map.get(item.get("name"))
        item["raw_image_url"] = raw_override or item.get("image_url")
        item["framed_image_url"] = item.get("image_url") if raw_override else None
        enriched.append(item)
    return enriched


@api.get("/rules")
def get_rules():
    with DB() as cur:
        cur.execute("SELECT id, title, content, display_order FROM rulebook_sections ORDER BY display_order")
        return [dict(r) for r in cur.fetchall()]


@api.get("/booster")
def get_booster():
    with DB() as cur:
        cur.execute("SELECT * FROM cards ORDER BY RANDOM() LIMIT 10")
        return [dict(r) for r in cur.fetchall()]


@api.get("/starter-decks")
def get_starter_decks():
    with DB() as cur:
        cur.execute("SELECT * FROM starter_decks ORDER BY id")
        decks = [dict(r) for r in cur.fetchall()]
        cur.execute("SELECT * FROM starter_deck_cards ORDER BY id")
        cards = [dict(r) for r in cur.fetchall()]
    for d in decks:
        d["cards"] = [c for c in cards if c["starter_deck_id"] == d["id"]]
    return decks


@api.delete("/decks/{deck_id}")
def delete_deck(deck_id: int, request: Request):
    user = get_user_from_request(request)
    with DB() as cur:
        cur.execute("DELETE FROM deck_cards WHERE deck_id IN (SELECT id FROM decks WHERE id=%s AND username=%s)", (deck_id, user['nickname']))
        cur.execute("DELETE FROM decks WHERE id=%s AND username=%s", (deck_id, user['nickname']))
        if cur.rowcount == 0:
            raise HTTPException(403, "Deck not found or access denied")
    return {"ok": True}

@api.post("/decks")
def save_community_deck(payload: dict):
    # payload: { username, deck_name, deck_cards: [{card_name, count}] }
    username = payload.get("username", "Anonymous")
    deck_name = payload.get("deck_name", "Untitled Deck")
    cards = payload.get("deck_cards", [])
    
    with DB() as cur:
        # insert deck
        cur.execute("INSERT INTO decks (username, deck_name) VALUES (%s, %s) RETURNING id", (username, deck_name))
        deck_id = cur.fetchone()["id"]
        
        # insert cards
        for c in cards:
            cur.execute("INSERT INTO deck_cards (deck_id, card_name, count) VALUES (%s, %s, %s)",
                        (deck_id, c["card_name"], c["count"]))
                        
    return {"status": "success", "deck_id": deck_id}


@api.get("/community-decks")
def get_community_decks():
    with DB() as cur:
        # fetch all decks
        cur.execute("SELECT d.id, d.username, d.deck_name, d.created_at FROM decks d ORDER BY d.created_at DESC LIMIT 50")
        decks = [dict(r) for r in cur.fetchall()]
        
        if not decks:
            return []
            
        deck_ids = tuple(d["id"] for d in decks)
        
        # fetch all associated cards for these decks
        cur.execute("SELECT dc.deck_id, dc.card_name, dc.count, c.faction, c.image_url FROM deck_cards dc JOIN cards c ON dc.card_name = c.name WHERE dc.deck_id IN %s", (deck_ids,))
        cards = [dict(r) for r in cur.fetchall()]
        
    for d in decks:
        # Format dates properly
        d["created_at"] = str(d["created_at"])
        d["cards"] = [c for c in cards if c["deck_id"] == d["id"]]
        
    return decks


# ---------------- the forge (custom cards) ----------------

@api.get("/custom-cards")
def get_custom_cards():
    with DB() as cur:
        cur.execute("SELECT * FROM custom_cards ORDER BY upvotes DESC, created_at DESC LIMIT 50")
        cards = [dict(r) for r in cur.fetchall()]
        for c in cards:
            c["created_at"] = str(c["created_at"])
        return cards

@api.post("/custom-cards")
def create_custom_card(payload: dict):
    # Payload matches the custom_cards schema
    name = payload.get("name", "Untitled")
    faction = payload.get("faction", "Neutral")
    card_type = payload.get("card_type", "Entity")
    cost = payload.get("cost", 0)
    power = payload.get("power", None)
    health = payload.get("health", None)
    description = payload.get("description", "")
    lore = payload.get("lore", "")
    author = payload.get("author", "Anonymous")

    with DB() as cur:
        cur.execute("""
            INSERT INTO custom_cards (name, faction, card_type, cost, power, health, description, lore, author)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s) RETURNING id
        """, (name, faction, card_type, cost, power, health, description, lore, author))
        card_id = cur.fetchone()["id"]
        
    return {"status": "success", "id": card_id}

@api.post("/custom-cards/{card_id}/upvote")
def upvote_custom_card(card_id: int):
    with DB() as cur:
        cur.execute("UPDATE custom_cards SET upvotes = upvotes + 1 WHERE id = %s RETURNING upvotes", (card_id,))
        res = cur.fetchone()
        if not res:
            raise HTTPException(status_code=404, detail="Card not found")
        return {"status": "success", "upvotes": res["upvotes"]}


# ---------------- polls ----------------

class PollCreateReq(BaseModel):
    title: str
    description: Optional[str] = None
    finish_at: Optional[datetime.datetime] = None
    options: list[str]

class PollVoteReq(BaseModel):
    option_id: int

@api.get("/polls")
def get_polls():
    with DB() as cur:
        cur.execute("SELECT * FROM polls ORDER BY created_at DESC")
        polls = [dict(r) for r in cur.fetchall()]
        
        if not polls:
            return []
            
        poll_ids = tuple(p["id"] for p in polls)
        cur.execute("SELECT * FROM poll_options WHERE poll_id IN %s", (poll_ids,))
        options = [dict(r) for r in cur.fetchall()]
        
        cur.execute("SELECT option_id, COUNT(*) as vote_count FROM poll_votes WHERE poll_id IN %s GROUP BY option_id", (poll_ids,))
        vote_counts = {r["option_id"]: r["vote_count"] for r in cur.fetchall()}
        
        for opt in options:
            opt["vote_count"] = vote_counts.get(opt["id"], 0)
            
        for p in polls:
            p["created_at"] = str(p["created_at"])
            if p["finish_at"]:
                p["finish_at"] = str(p["finish_at"])
            p["options"] = [opt for opt in options if opt["poll_id"] == p["id"]]
            
        return polls

@api.post("/polls")
def create_poll(req: PollCreateReq, request: Request):
    user = get_user_from_request(request)
    if not user or not user.get("is_admin"):
        raise HTTPException(403, "Access denied")
        
    with DB() as cur:
        cur.execute(
            "INSERT INTO polls (title, description, finish_at) VALUES (%s, %s, %s) RETURNING id",
            (req.title, req.description, req.finish_at)
        )
        poll_id = cur.fetchone()["id"]
        
        for opt in req.options:
            cur.execute("INSERT INTO poll_options (poll_id, option_text) VALUES (%s, %s)", (poll_id, opt))
            
    return {"status": "success", "id": poll_id}

@api.post("/polls/{poll_id}/vote")
def vote_poll(poll_id: int, req: PollVoteReq, request: Request):
    user = get_user_from_request(request)
    if not user:
        raise HTTPException(401, "Not logged in")
        
    with DB() as cur:
        cur.execute("SELECT * FROM polls WHERE id=%s", (poll_id,))
        poll = cur.fetchone()
        if not poll:
            raise HTTPException(404, "Poll not found")
        if not poll["is_active"] or (poll["finish_at"] and poll["finish_at"] < datetime.datetime.now()):
            raise HTTPException(400, "Poll is closed")
            
        cur.execute("SELECT * FROM poll_options WHERE id=%s AND poll_id=%s", (req.option_id, poll_id))
        if not cur.fetchone():
            raise HTTPException(400, "Invalid option")
            
        cur.execute(
            "INSERT INTO poll_votes (poll_id, option_id, user_email) VALUES (%s, %s, %s) "
            "ON CONFLICT (poll_id, user_email) DO UPDATE SET option_id = EXCLUDED.option_id",
            (poll_id, req.option_id, user["email"])
        )
    return {"status": "success"}

# ---------------- decks ----------------

@api.get("/decks")
def get_all_decks(request: Request):
    user = get_user_from_request(request)
    user_email = user["email"] if user else None
    
    with DB() as cur:
        cur.execute("""
            SELECT d.id, d.username, d.deck_name, d.created_at, d.is_preconstructed,
                   (SELECT COUNT(*) FROM deck_likes dl WHERE dl.deck_id = d.id) as likes_count
            FROM decks d
            ORDER BY d.created_at DESC
            LIMIT 100
        """)
        decks = [dict(r) for r in cur.fetchall()]
        
        if not decks:
            return []
            
        deck_ids = tuple(d["id"] for d in decks)
        
        cur.execute("SELECT dc.deck_id, dc.card_name, dc.count, c.faction, c.image_url FROM deck_cards dc JOIN cards c ON dc.card_name = c.name WHERE dc.deck_id IN %s", (deck_ids,))
        cards = [dict(r) for r in cur.fetchall()]
        
        user_likes = set()
        if user_email:
            cur.execute("SELECT deck_id FROM deck_likes WHERE user_email=%s AND deck_id IN %s", (user_email, deck_ids))
            user_likes = {r["deck_id"] for r in cur.fetchall()}
            
        for d in decks:
            d["created_at"] = str(d["created_at"])
            d["cards"] = [c for c in cards if c["deck_id"] == d["id"]]
            d["liked_by_me"] = d["id"] in user_likes
            
        return decks

@api.post("/decks/{deck_id}/like")
def toggle_deck_like(deck_id: int, request: Request):
    user = get_user_from_request(request)
    if not user:
        raise HTTPException(401, "Not logged in")
        
    with DB() as cur:
        cur.execute("SELECT * FROM decks WHERE id=%s", (deck_id,))
        if not cur.fetchone():
            raise HTTPException(404, "Deck not found")
            
        cur.execute("SELECT * FROM deck_likes WHERE deck_id=%s AND user_email=%s", (deck_id, user["email"]))
        existing = cur.fetchone()
        
        if existing:
            cur.execute("DELETE FROM deck_likes WHERE deck_id=%s AND user_email=%s", (deck_id, user["email"]))
            liked = False
        else:
            cur.execute("INSERT INTO deck_likes (deck_id, user_email) VALUES (%s, %s)", (deck_id, user["email"]))
            liked = True
            
        cur.execute("SELECT COUNT(*) as likes_count FROM deck_likes WHERE deck_id=%s", (deck_id,))
        likes_count = cur.fetchone()["likes_count"]
        
    return {"status": "success", "liked": liked, "likes_count": likes_count}

class CommentCreateReq(BaseModel):
    content: str
    parent_id: Optional[int] = None

@api.get("/decks/{deck_id}/comments")
def get_deck_comments(deck_id: int):
    with DB() as cur:
        cur.execute("SELECT * FROM decks WHERE id=%s", (deck_id,))
        if not cur.fetchone():
            raise HTTPException(404, "Deck not found")
            
        cur.execute("SELECT * FROM deck_comments WHERE deck_id=%s ORDER BY created_at ASC", (deck_id,))
        comments = [dict(r) for r in cur.fetchall()]
        
        for c in comments:
            c["created_at"] = str(c["created_at"])
            
        return comments

@api.post("/decks/{deck_id}/comments")
def create_deck_comment(deck_id: int, req: CommentCreateReq, request: Request):
    user = get_user_from_request(request)
    if not user:
        raise HTTPException(401, "Not logged in")
        
    with DB() as cur:
        cur.execute("SELECT * FROM decks WHERE id=%s", (deck_id,))
        if not cur.fetchone():
            raise HTTPException(404, "Deck not found")
            
        if req.parent_id:
            cur.execute("SELECT * FROM deck_comments WHERE id=%s AND deck_id=%s", (req.parent_id, deck_id))
            if not cur.fetchone():
                raise HTTPException(404, "Parent comment not found")
                
        cur.execute(
            "INSERT INTO deck_comments (deck_id, user_email, content, parent_id) VALUES (%s, %s, %s, %s) RETURNING id, created_at",
            (deck_id, user["email"], req.content, req.parent_id)
        )
        res = cur.fetchone()
        
    return {"status": "success", "id": res["id"], "created_at": str(res["created_at"])}



# ---------------- matchmaking + match ----------------

class MatchmakeReq(BaseModel):
    username: str
    roomCode: Optional[str] = None
    faction: Optional[str] = None
    deckCards: Optional[list] = None
    deckName: Optional[str] = None
    vsAI: bool = False


class ActionReq(BaseModel):
    matchId: int
    slot: int
    action: str
    payload: Optional[dict] = None


def save_match(match_id, state):
    """Persist a state via the shared commit path (version bump, Elo once on end, realtime notify)."""
    with DBTx() as cur:
        cur.execute("SELECT * FROM matches WHERE id=%s FOR UPDATE", (match_id,))
        m = cur.fetchone()
        if m:
            PLAY["commit_state"](cur, m, state)



def insert_match(room_code, p1, p2, state, p1_deck=None, p2_deck=None, is_ranked=False):
    active_name = state["players"][state.get("activePlayer", 1) and str(state.get("activePlayer", 1))]["username"] if state.get("phase") == "PLAYING" else p1
    with DB() as cur:
        cur.execute(
            "INSERT INTO matches (room_code, player1, player2, status, current_turn, active_player, state, player1_deck, player2_deck, is_ranked, history) "
            "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING id",
            (room_code, p1, p2, state.get("phase", "WAITING"), state.get("turn", 1), active_name, Json(state), p1_deck, p2_deck, is_ranked, Json([state])),
        )
        return cur.fetchone()["id"]



@api.delete("/matchmaking/{match_id}")
def cancel_matchmaking(match_id: int, request: Request):
    who = PLAY["ident"](request)
    with DB() as cur:
        cur.execute("DELETE FROM matches WHERE id=%s AND status='WAITING' AND player1=%s", (match_id, who.name))
    return {"status": "cancelled"}

def _rand_room():
    import random, string
    return "".join(random.choices(string.ascii_uppercase + string.digits, k=5))


@api.post("/matchmaking")
def matchmaking(req: MatchmakeReq, request: Request):
    """Legacy entry point kept for old clients & test suites.

    PvP / Ranked / Room matches strictly require a valid auth or guest token and
    derive identity from the token. Unauthenticated `vsAI=True` is allowed only
    when `req.username` does not belong to any registered user.
    """
    who = PLAY["ident"](request, required=False)
    legacy_anon_ai = False
    if who:
        req.username = who.name
        if not req.roomCode and not req.vsAI and not who.registered:
            raise HTTPException(403, "Create a free account to play Ranked.")
    else:
        if not req.vsAI:
            raise HTTPException(401, "Sign in or start a guest session to play multiplayer.")
        clean_name = (req.username or "").strip() or "PracticeGuest"
        with DB() as cur:
            cur.execute("SELECT 1 FROM users WHERE nickname ILIKE %s", (clean_name,))
            if cur.fetchone():
                raise HTTPException(401, "That nickname belongs to a registered account — please sign in.")
        req.username = clean_name
        legacy_anon_ai = True

    with DB() as cur:
        # 1. Clean up abandoned queue lobbies first (last ping > 10s ago)
        cur.execute("DELETE FROM matches WHERE status='WAITING' AND last_polled < NOW() - INTERVAL '10 seconds'")
        
        cur.execute("SELECT status FROM users WHERE nickname=%s", (req.username,))
        u = cur.fetchone()
        if u and u["status"] in ["suspended", "banned"]:
            raise HTTPException(403, f"Account is {u['status']}")

    pool = load_cards()
    deck1 = ge.build_deck(pool, req.faction, req.deckCards)

    # ----- vs AI -----
    if req.vsAI:
        import random
        with DB() as cur:
            cur.execute("SELECT id, deck_name FROM decks WHERE is_preconstructed = TRUE")
            precons = cur.fetchall()
            ai_deck = random.choice(precons) if precons else {"id": None, "deck_name": "Random Chaos"}
            
            ai_card_names = None
            if ai_deck["id"]:
                cur.execute("SELECT card_name, count FROM deck_cards WHERE deck_id = %s", (ai_deck["id"],))
                rows = cur.fetchall()
                if rows:
                    ai_card_names = [r["card_name"] for r in rows for _ in range(r["count"])]
                            
        deck2 = ge.build_deck(pool, faction=None, card_ids=ai_card_names)
        state = ge.new_match_state(req.username, deck1, ge.AI_NAME, deck2, is_ai=True)
        if legacy_anon_ai:
            state["legacyAnonAI"] = True
        with DB() as cur:
            cur.execute("SELECT mmr FROM users WHERE nickname=%s", (req.username,))
            u_row = cur.fetchone()
            state["players"]["1"]["mmr"] = u_row["mmr"] if u_row else 1400
            state["players"]["2"]["mmr"] = 1400
        state["log"].insert(1, f"GlimmerBot is to play {ai_deck['deck_name']}.")
        room = _rand_room()
        mid = insert_match(room, req.username, ge.AI_NAME, state, req.deckName or "Custom", ai_deck.get("deck_name", "Random Chaos"))
        with DB() as cur:
            cur.execute("UPDATE matches SET player1_deck=%s, player2_deck=%s WHERE id=%s", (req.deckName or 'Unknown Deck', ai_deck['deck_name'], mid))
        return {"matchId": mid, "slot": 1, "roomCode": room, "status": "PLAYING", "vsAI": True}

    room = (req.roomCode or "").strip().upper()
    is_ranked = not bool(room)

    # ----- join an existing waiting room -----
    with DB() as cur:
        if room:
            cur.execute(
                "SELECT * FROM matches WHERE room_code=%s AND status='WAITING' AND player2 IS NULL ORDER BY id DESC LIMIT 1",
                (room,),
            )
            waiting = cur.fetchone()
        else:
            # Look for an opponent using expanding Elo rating range (chicago-card-game matchmaking engine)
            cur.execute("SELECT mmr FROM users WHERE nickname=%s", (req.username,))
            user_row = cur.fetchone()
            my_mmr = user_row["mmr"] if user_row and user_row.get("mmr") is not None else 1400

            cur.execute(
                """
                SELECT m.*, u.mmr as opp_mmr,
                       EXTRACT(EPOCH FROM (NOW() - COALESCE(m.created_at, NOW()))) as wait_seconds
                FROM matches m
                LEFT JOIN users u ON m.player1 = u.nickname
                WHERE m.status='WAITING' AND m.player2 IS NULL AND m.player1 != %s AND m.is_ranked = TRUE
                ORDER BY m.id ASC
                """,
                (req.username,)
            )
            waiting_candidates = cur.fetchall()

            best_match = None
            min_elo_diff = float("inf")

            for cand in waiting_candidates:
                opp_mmr = cand.get("opp_mmr") or 1400
                wait_time = float(cand.get("wait_seconds") or 0.0)
                elo_diff = abs(opp_mmr - my_mmr)

                # Expanding Elo tolerance window:
                # < 15s: ±150 MMR
                # < 30s: ±300 MMR
                # < 60s: ±500 MMR
                # >= 60s: any MMR
                if wait_time < 15:
                    max_diff = 150
                elif wait_time < 30:
                    max_diff = 300
                elif wait_time < 60:
                    max_diff = 500
                else:
                    max_diff = float("inf")

                if elo_diff <= max_diff:
                    if elo_diff < min_elo_diff:
                        min_elo_diff = elo_diff
                        best_match = cand

            waiting = best_match
            if not waiting:
                # No compatible opponent found within tolerance, check if we already have our own waiting room
                cur.execute(
                    "SELECT * FROM matches WHERE status='WAITING' AND player2 IS NULL AND player1 = %s AND is_ranked = TRUE ORDER BY id DESC LIMIT 1", (req.username,)
                )
                waiting = cur.fetchone()

    if waiting:
        if waiting["player1"] == req.username:
            # Rejoin our own waiting room (update deck just in case)
            waiting_state = waiting["state"]
            waiting_state["p1_deck"] = deck1
            with DB() as cur:
                cur.execute("UPDATE matches SET state=%s WHERE id=%s", (Json(waiting_state), waiting["id"]))
            return {"matchId": waiting["id"], "slot": 1, "roomCode": waiting["room_code"], "status": "WAITING", "vsAI": False}
        else:
            # Join as player 2
            with DB() as cur:
                # Clean up any stale waiting rooms we might have created
                cur.execute("DELETE FROM matches WHERE status='WAITING' AND player1=%s", (req.username,))
            wstate = waiting["state"]
            deck_p1 = wstate["p1_deck"]
            state = ge.new_match_state(waiting["player1"], deck_p1, req.username, deck1, is_ai=False)
            with DB() as cur:
                cur.execute("SELECT nickname, mmr FROM users WHERE nickname IN (%s, %s)", (waiting["player1"], req.username))
                for row in cur.fetchall():
                    if row["nickname"] == waiting["player1"]:
                        state["players"]["1"]["mmr"] = row["mmr"]
                    else:
                        state["players"]["2"]["mmr"] = row["mmr"]
                if "mmr" not in state["players"]["1"]: state["players"]["1"]["mmr"] = 1400
                if "mmr" not in state["players"]["2"]: state["players"]["2"]["mmr"] = 1400
                cur.execute("UPDATE matches SET player2=%s, player2_deck=%s WHERE id=%s", (req.username, req.deckName or "Custom", waiting["id"]))
            save_match(waiting["id"], state)
            return {"matchId": waiting["id"], "slot": 2, "roomCode": waiting["room_code"], "status": "PLAYING", "vsAI": False}

    # ----- create a new waiting room -----
    if not room:
        room = _rand_room()
    waiting_state = {"phase": "WAITING", "activePlayer": 1, "turn": 1,
                     "players": {"1": {"username": req.username}},
                     "p1_deck": deck1, "p1_deck_name": req.deckName or "Custom", "log": [f"{req.username} created room {room}. Waiting for an opponent..."]}
    mid = insert_match(room, req.username, None, waiting_state, req.deckName or "Custom", None, is_ranked=is_ranked)
    return {"matchId": mid, "slot": 1, "roomCode": room, "status": "WAITING", "vsAI": False}


def redact_state(state, viewer_slot):
    """Hide opponent's hand contents + both libraries before sending to a client."""
    if state.get("phase") == "WAITING":
        return {"phase": "WAITING", "log": state.get("log", []), "players": state.get("players", {})}
    s = json.loads(json.dumps(state))  # deep copy
    s.pop("p1_deck", None)
    s.pop("p1_deck_cards", None)
    s.pop("p2_deck_cards", None)
    v = str(viewer_slot)
    # Pending choices can contain hidden library / hand cards: only the chooser sees them.
    pc = s.get("pendingChoice")
    if pc and v != "0" and str(pc.get("player")) != v:
        s["pendingChoice"] = {"player": pc.get("player"), "hidden": True}
    elif pc and v == "0" and s.get("phase") != "ENDED":
        s["pendingChoice"] = {"player": pc.get("player"), "hidden": True}
    for slot in ("1", "2"):
        pl = s["players"][slot]
        pl["libraryCount"] = len(pl.get("library", []))
        pl.pop("library", None)
        if v != "0" and slot != v:
            pl["handCount"] = len(pl.get("hand", []))
            if not pl.get("handRevealed"):
                pl["hand"] = [c if c.get("revealed") else {"instanceId": c["instanceId"], "hidden": True} for c in pl.get("hand", [])]
        else:
            pl["handCount"] = len(pl.get("hand", []))
    return s


PLAY = {}  # filled by play.register(); see bottom of file


@api.get("/match")
def get_match(request: Request, id: int = Query(...), slot: int = Query(1), isSpectator: bool = Query(False)):
    """Legacy endpoint. Viewer slot comes from auth token (with legacyAnonAI fallback for unauthed AI practice)."""
    who = PLAY["ident"](request, required=False)
    return PLAY["match_tick_and_view"](id, who, None, isSpectator, legacy_slot=slot)


@api.get("/match/{id}/history")
def get_match_history(id: int):
    with DB() as cur:
        cur.execute("SELECT status, history FROM matches WHERE id=%s", (id,))
        m = cur.fetchone()
        if not m:
            raise HTTPException(404, "Match not found")
        # Full (unredacted) history would reveal hands/libraries, so only finished matches are replayable.
        if m["status"] != "ENDED":
            raise HTTPException(403, "Replays are available once the match has ended.")
        return {"history": m.get("history") or []}


@api.get("/featured")
def get_featured_matches():
    with DB() as cur:
        cur.execute("SELECT id, player1, player2, room_code, created_at FROM matches WHERE status='PLAYING' AND last_polled > NOW() - INTERVAL '2 minutes' AND is_ranked=true ORDER BY created_at DESC LIMIT 5")
        ranked = cur.fetchall()
        if len(ranked) < 5:
            cur.execute("SELECT id, player1, player2, room_code, created_at FROM matches WHERE status='PLAYING' AND last_polled > NOW() - INTERVAL '2 minutes' AND is_ranked=false ORDER BY created_at DESC LIMIT %s", (5 - len(ranked),))
            ranked.extend(cur.fetchall())
        return [{"id": m["id"], "player1": m["player1"], "player2": m["player2"], "room_code": m["room_code"], "created_at": str(m["created_at"])} for m in ranked]

@api.post("/action")
def post_action(req: ActionReq, request: Request):
    """Legacy endpoint. Acting slot comes from auth token (never trusted in PvP)."""
    who = PLAY["ident"](request, required=False)
    from play import slot_for
    with DBTx() as cur:
        cur.execute("SELECT * FROM matches WHERE id=%s FOR UPDATE", (req.matchId,))
        m = cur.fetchone()
        if not m:
            raise HTTPException(404, "Match not found")
        state = m["state"] or {}
        if who:
            s = slot_for(m, who.name)
            if not s:
                raise HTTPException(403, "You are not a player in this match.")
        elif state.get("legacyAnonAI"):
            s = int(req.slot)
        else:
            raise HTTPException(401, "Sign in or start a guest session to play.")
        if state.get("phase") == "WAITING":
            raise HTTPException(400, "Match has not started yet.")
        try:
            new_state = ge.apply_action(state, s, req.action, req.payload or {})
        except ge.ActionError as e:
            raise HTTPException(400, str(e))
        if s in (1, 2):
            cur.execute(f"UPDATE matches SET p{s}_last_seen=NOW(), last_polled=NOW() WHERE id=%s", (req.matchId,))
        PLAY["commit_state"](cur, m, new_state)
    return {"ok": True, "state": redact_state(new_state, s)}

resend.api_key = os.environ.get("RESEND_API_KEY")

class RegisterReq(BaseModel):
    email: str
    password: str
    faction: Optional[str] = None
    referrer_code: Optional[str] = None

class LoginReq(BaseModel):
    email: str
    password: str

def get_verification_email_html(nickname: str, token: str, origin: str) -> str:
    return f"""
    <div style="font-family: 'Helvetica Neue', Arial, sans-serif; max-width: 600px; margin: 0 auto; background-color: #0B0C10; color: #FFFFFF; padding: 40px; border-radius: 12px; border: 1px solid #1F2937;">
      <div style="text-align: center; margin-bottom: 30px;">
        <h1 style="margin: 0; font-size: 36px; color: #F2A900; letter-spacing: 4px; text-transform: uppercase; font-weight: 900;">GLIMMER<span style="color: #00BFFF;">FALL</span></h1>
        <p style="margin: 10px 0 0; color: #A0A0A0; font-size: 14px; letter-spacing: 2px; text-transform: uppercase;">Awaken the Nexus. Master the Resonance.</p>
      </div>
      <p style="font-size: 18px; color: #F3F4F6;">Greetings, Summoner <strong>{nickname}</strong>.</p>
      <div style="background-color: #111827; padding: 20px; border-left: 4px solid #9B30FF; margin: 20px 0; font-style: italic; color: #D1D5DB; line-height: 1.6;">
        "Before time was given shape, there was only the radiance of the Glimmer and the silence of the Fall. Between them stood the Nexus, a crystalline heart that bound matter, memory, and possibility. The Nexus has shattered. Now, powerful Summoners channel Resonance to call Entities from the fragments of creation. You are one of them."
      </div>
      <p style="line-height: 1.6; color: #F3F4F6;">
        The war between Light and Void has begun. Before you can weave your spells and build your deck, you must awaken your account and secure your place in the arena.
      </p>
      <div style="text-align: center; margin: 40px 0;">
        <a href="{origin}/dashboard?verify={token}" style="background-color: #F2A900; color: #000000; padding: 16px 32px; text-decoration: none; font-weight: bold; border-radius: 8px; font-size: 16px; display: inline-block; text-transform: uppercase; letter-spacing: 1px; box-shadow: 0 4px 14px rgba(242,169,0,0.4);">Verify Account</a>
      </div>
      <hr style="border: 0; border-top: 1px solid #374151; margin-top: 40px; margin-bottom: 20px;" />
      <p style="font-size: 12px; color: #6B7280; text-align: center;">
        If you did not request this summons, please ignore this email. The Void shall consume it soon enough.<br/>
        &copy; 2026 GlimmerFall TCG. All rights reserved.
      </p>
    </div>
    """

@api.post("/auth/register")
def register(req: RegisterReq, request: Request):
    email_clean = (req.email or "").strip().lower()
    if not email_clean or "@" not in email_clean:
        raise HTTPException(400, "Please enter a valid email address")
    if not req.password or len(req.password) < 4:
        raise HTTPException(400, "Password must be at least 4 characters")

    hashed = bcrypt.hashpw(req.password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
    base_nick = email_clean.split('@')[0][:24] or "player"
    token = str(uuid.uuid4())
    is_admin = email_clean.endswith('@hatake.eu')

    # generate unique referral_code for the new user
    import re as _re_reg
    base = _re_reg.sub(r"[^a-zA-Z0-9]", "", base_nick)[:8].lower() or "user"

    with DB() as cur:
        cur.execute("SELECT 1 FROM users WHERE LOWER(email)=LOWER(%s)", (email_clean,))
        if cur.fetchone():
            raise HTTPException(400, "An account with this email already exists — try logging in.")

        nickname = base_nick
        for nsuf in range(0, 999):
            cand_nick = base_nick if nsuf == 0 else f"{base_nick}{nsuf}"
            cur.execute("SELECT 1 FROM users WHERE LOWER(nickname)=LOWER(%s)", (cand_nick,))
            if not cur.fetchone():
                nickname = cand_nick
                break

        try:
            # find unused referral code
            new_code = None
            for suffix in range(0, 999):
                cand = base if suffix == 0 else f"{base}{suffix}"
                cand = cand[:16]
                cur.execute("SELECT 1 FROM users WHERE referral_code=%s", (cand,))
                if not cur.fetchone():
                    new_code = cand
                    break
            cur.execute("""
                INSERT INTO users (email, password_hash, nickname, faction, is_admin, verification_token, referral_code)
                VALUES (%s, %s, %s, %s, %s, %s, %s) RETURNING *
            """, (email_clean, hashed, nickname, req.faction, is_admin, token, new_code))
            u = cur.fetchone()
        except psycopg2.IntegrityError:
            raise HTTPException(400, "Email or nickname already exists")

        # If a referrer_code was supplied, insert a pending referral (matured on verify)
        if req.referrer_code:
            cur.execute(
                "SELECT id, is_verified FROM users WHERE referral_code=%s",
                (req.referrer_code.strip().lower(),),
            )
            ref = cur.fetchone()
            if ref and ref["is_verified"] and ref["id"] != u["id"]:
                try:
                    cur.execute(
                        "INSERT INTO referrals (referrer_id, referee_id, status) "
                        "VALUES (%s, %s, 'pending') ON CONFLICT (referee_id) DO NOTHING",
                        (ref["id"], u["id"]),
                    )
                except Exception as e:
                    logger.warning(f"referral insert failed: {e}")

    try:
        origin = request.headers.get("origin", "http://localhost:3000")
        resend.Emails.send({
            "from": "GlimmerFall <noreply@glimmerfalltcg.com>",
            "to": [email_clean],
            "subject": "Awaken Your GlimmerFall Account",
            "html": get_verification_email_html(nickname, token, origin)
        })
    except Exception as e:
        logger.error(f"Resend error: {e}")

    jwt_token = jwt.encode({
        "id": u["id"],
        "email": u["email"],
        "nickname": u["nickname"],
        "is_admin": u["is_admin"],
    }, JWT_SECRET, algorithm="HS256")

    return {
        "ok": True,
        "message": f"Welcome, {u['nickname']}! Account created (check your email to verify).",
        "token": jwt_token,
        "user": {
            "id": u["id"],
            "email": u["email"],
            "nickname": u["nickname"],
            "isAdmin": u["is_admin"],
            "isVerified": u["is_verified"],
            "faction": u["faction"],
            "avatar": u.get("avatar"),
            "wins": u.get("wins") or 0,
            "losses": u.get("losses") or 0,
            "referrals": u.get("referrals") or 0,
            "referral_code": u.get("referral_code"),
            "glimmer_balance": u.get("glimmer_balance") or 0,
            "bookings": u.get("bookings") or 0,
            "badges": u.get("badges") or [],
            "status": u.get("status") or "active",
            "matchmaking": {"mmr": u.get("mmr") or 1400, "rank": u.get("rank") or "Gold II"},
        },
    }

class ResendVerifyReq(BaseModel):
    email: str

@api.post("/auth/resend-verify")
def resend_verify(req: ResendVerifyReq, request: Request):
    email_clean = (req.email or "").strip()
    with DB() as cur:
        cur.execute("SELECT email, nickname, verification_token, is_verified FROM users WHERE LOWER(email)=LOWER(%s) ORDER BY id ASC LIMIT 1", (email_clean,))
        u = cur.fetchone()
    if not u:
        raise HTTPException(404, "User not found")
    if u["is_verified"]:
        return {"ok": True, "message": "Already verified"}
    
    token = u["verification_token"]
    if not token:
        token = str(uuid.uuid4())
        with DB() as cur:
            cur.execute("UPDATE users SET verification_token=%s WHERE email=%s", (token, u["email"]))
    
    try:
        origin = request.headers.get("origin", "http://localhost:3000")
        resend.Emails.send({
            "from": "GlimmerFall <noreply@glimmerfalltcg.com>",
            "to": [u["email"]],
            "subject": "Awaken Your GlimmerFall Account",
            "html": get_verification_email_html(u['nickname'], token, origin)
        })
    except Exception as e:
        logger.error(f"Resend error: {e}")
        
    return {"ok": True, "message": "Verification email resent!"}

@api.post("/auth/login")
def login(req: LoginReq):
    email_clean = (req.email or "").strip()
    with DB() as cur:
        cur.execute("SELECT * FROM users WHERE LOWER(email)=LOWER(%s) ORDER BY id ASC LIMIT 1", (email_clean,))
        u = cur.fetchone()
    if not u or not bcrypt.checkpw(req.password.encode('utf-8'), u['password_hash'].encode('utf-8')):
        raise HTTPException(401, "Incorrect email or password")
    if u.get("status") == "banned":
        raise HTTPException(403, "Account is banned")
    
    token = jwt.encode({
        "id": u["id"],
        "email": u["email"],
        "nickname": u["nickname"],
        "is_admin": u["is_admin"]
    }, JWT_SECRET, algorithm="HS256")
    
    return {
        "token": token,
        "user": {
            "id": u["id"],
            "email": u["email"],
            "nickname": u["nickname"],
            "isAdmin": u["is_admin"],
            "isVerified": u["is_verified"],
            "faction": u["faction"],
            "avatar": u["avatar"],
            "wins": u["wins"],
            "losses": u["losses"],
            "referrals": u["referrals"],
            "referral_code": u.get("referral_code"),
            "glimmer_balance": u.get("glimmer_balance") or 0,
            "bookings": u["bookings"],
            "badges": u.get("badges") or [],
            "status": u.get("status") or "active",
            "glimmer_pass_id": u.get("glimmer_pass_id"),
            "unlocked_sleeves": u.get("unlocked_sleeves") or ["default"],
            "equipped_sleeve": u.get("equipped_sleeve") or "default",
            "matchmaking": {"mmr": u["mmr"], "rank": u["rank"]}
        }
    }


@api.get("/auth/me")
def get_me(request: Request):
    u = get_user_from_request(request)
    if not u:
        raise HTTPException(401, "Not logged in")
    with DB() as cur:
        cur.execute("SELECT * FROM users WHERE id=%s", (u["id"],))
        db_u = cur.fetchone()
    if not db_u:
        raise HTTPException(401, "User not found")
        
    user_mmr = db_u.get("mmr") if db_u.get("mmr") is not None else 1400
    tier_info = get_rank_tier(user_mmr)
    return {
        "id": db_u["id"],
        "email": db_u["email"],
        "nickname": db_u["nickname"],
        "isAdmin": db_u["is_admin"],
        "isVerified": db_u["is_verified"],
        "faction": db_u["faction"],
        "avatar": db_u["avatar"],
        "wins": db_u["wins"] or 0,
        "losses": db_u["losses"] or 0,
        "ai_wins": db_u.get("ai_wins") or 0,
        "ai_losses": db_u.get("ai_losses") or 0,
        "referrals": db_u["referrals"] or 0,
        "referral_code": db_u.get("referral_code"),
        "glimmer_balance": db_u.get("glimmer_balance") or 0,
        "bookings": db_u.get("bookings") or 0,
        "badges": db_u.get("badges") or [],
        "status": db_u.get("status") or "active",
        "tutorial_done": bool(db_u.get("tutorial_done")),
        "glimmer_pass_id": db_u.get("glimmer_pass_id"),
        "unlocked_sleeves": db_u.get("unlocked_sleeves") or ["default"],
        "equipped_sleeve": db_u.get("equipped_sleeve") or "default",
        "digital_packs": int(db_u.get("digital_packs") or 0),
        "unlocked_cosmetics": db_u.get("unlocked_cosmetics") or [],
        "matchmaking": {
            "mmr": user_mmr,
            "rank": db_u.get("rank") or tier_info["name"],
            "tier": tier_info["tier"],
            "division": tier_info["division"],
            "badge": tier_info["badge"],
            "color": tier_info["color"],
            "min_mmr": tier_info["min_mmr"],
            "max_mmr": tier_info["max_mmr"],
            "placement_games_left": int(db_u["placement_games_left"]) if db_u.get("placement_games_left") is not None else 0,
        }
    }

@api.get("/users/{nickname}")
def get_user_profile(nickname: str):
    with DB() as cur:
        cur.execute("SELECT id, nickname, faction, avatar, wins, losses, mmr, rank, badges, status, placement_games_left FROM users WHERE nickname ILIKE %s", (nickname,))
        db_u = cur.fetchone()
        if not db_u:
            raise HTTPException(404, "User not found")
        
        # Get recent matches
        cur.execute("""
            SELECT m.id, m.created_at, m.status, m.player1, m.player2, m.state
            FROM matches m
            WHERE (m.player1 = %s OR m.player2 = %s) AND m.status = 'ENDED'
            ORDER BY m.created_at DESC
            LIMIT 10
        """, (db_u['nickname'], db_u['nickname']))
        recent_matches = []
        for m in cur.fetchall():
            state = m['state'] or {}
            winner_slot = str(state.get('winner', '0'))
            
            p1_name = m['player1']
            p2_name = m['player2']
            
            if winner_slot == '1':
                winner_name = p1_name
            elif winner_slot == '2':
                winner_name = p2_name
            else:
                winner_name = "Draw"
                
            opponent = p2_name if p1_name == db_u['nickname'] else p1_name
            is_win = (winner_name == db_u['nickname'])
            
            recent_matches.append({
                "id": m['id'],
                "date": m['created_at'].isoformat() if m['created_at'] else None,
                "opponent": opponent,
                "result": "Win" if is_win else "Loss",
                "winner": winner_name
            })
            
    user_mmr = db_u.get("mmr") if db_u.get("mmr") is not None else 1400
    tier_info = get_rank_tier(user_mmr)
    return {
        "id": db_u["id"],
        "nickname": db_u["nickname"],
        "faction": db_u["faction"],
        "avatar": db_u["avatar"],
        "wins": db_u["wins"] or 0,
        "losses": db_u.get("losses") or 0,
        "badges": db_u.get("badges") or [],
        "status": db_u.get("status") or "active",
        "matchmaking": {
            "mmr": user_mmr,
            "rank": db_u.get("rank") or tier_info["name"],
            "tier": tier_info["tier"],
            "division": tier_info["division"],
            "badge": tier_info["badge"],
            "color": tier_info["color"],
            "min_mmr": tier_info["min_mmr"],
            "max_mmr": tier_info["max_mmr"],
            "placement_games_left": int(db_u["placement_games_left"]) if db_u.get("placement_games_left") is not None else 0,
        },
        "matchHistory": recent_matches
    }
@api.post("/auth/verify")

def verify(token: str):
    with DB() as cur:
        cur.execute("UPDATE users SET is_verified=TRUE, verification_token=NULL WHERE verification_token=%s RETURNING id, nickname, email", (token,))
        u = cur.fetchone()
        if not u:
            raise HTTPException(400, "Invalid or expired token")

        # Signup bonus for the newly verified user
        try:
            grant_glimmer(cur, u["id"], 50, "signup_bonus", memo="Welcome to GlimmerFall")
        except HTTPException:
            pass

        # Mature any pending referral where this user is the referee
        cur.execute(
            "SELECT id, referrer_id, reward_amount FROM referrals "
            "WHERE referee_id=%s AND status='pending' FOR UPDATE",
            (u["id"],),
        )
        ref = cur.fetchone()
        if ref:
            try:
                grant_glimmer(
                    cur, ref["referrer_id"], ref["reward_amount"],
                    "referral", ref_id=str(u["id"]),
                    memo=f"Referred {u['nickname']}"
                )
                # Bonus to referee for verifying via referral
                grant_glimmer(
                    cur, u["id"], 50, "referral_bonus",
                    ref_id=str(ref["referrer_id"]),
                    memo="Bonus for joining via referral"
                )
                cur.execute(
                    "UPDATE referrals SET status='rewarded', verified_at=NOW() WHERE id=%s",
                    (ref["id"],),
                )
                cur.execute(
                    "UPDATE users SET referrals = COALESCE(referrals,0) + 1 WHERE id=%s",
                    (ref["referrer_id"],),
                )
                # notify referrer via email
                cur.execute("SELECT email, nickname FROM users WHERE id=%s", (ref["referrer_id"],))
                referrer = cur.fetchone()
                if referrer:
                    try:
                        resend.Emails.send({
                            "from": "GlimmerFall <noreply@glimmerfalltcg.com>",
                            "to": [referrer["email"]],
                            "subject": "Your friend joined GlimmerFall! +100 Glimmer",
                            "html": f"""
                            <div style="font-family: 'Helvetica Neue', Arial, sans-serif; max-width: 600px; margin: 0 auto; background:#0B0C10; color:#fff; padding:40px; border-radius:12px; border:1px solid #1F2937;">
                              <h1 style="color:#F2A900; text-align:center;">+100 Glimmer earned</h1>
                              <p>Greetings <strong>{referrer['nickname']}</strong>,</p>
                              <p>Your friend <strong>{u['nickname']}</strong> just verified their GlimmerFall account. As a thank-you for spreading the Resonance, <strong>100 Glimmer</strong> has been added to your balance.</p>
                              <p style="opacity:.6; font-size:12px;">Keep sharing your referral link to earn more.</p>
                            </div>
                            """
                        })
                    except Exception as e:
                        logger.warning(f"Failed referral email: {e}")
            except Exception as e:
                logger.warning(f"Referral maturation failed: {e}")

    return {"ok": True, "message": "Account verified!"}

class AvatarReq(BaseModel):
    avatar_url: str

@api.put("/auth/me/avatar")
def update_avatar(req: AvatarReq, request: Request):
    user = get_user_from_request(request)
    with DB() as cur:
        cur.execute("UPDATE users SET avatar=%s WHERE id=%s", (req.avatar_url, user["id"]))
    return {"ok": True, "avatar": req.avatar_url}


class PassExchangeReq(BaseModel):
    code: str


class PassSleeveReq(BaseModel):
    sleeve_id: str


@api.get("/pass/me")
def get_glimmer_pass_me(request: Request):
    user = get_user_from_request(request)
    if not user:
        raise HTTPException(401, "Not logged in")
    with DB() as cur:
        cur.execute(
            "SELECT id, nickname, glimmer_pass_id, unlocked_sleeves, equipped_sleeve, wins, ai_wins FROM users WHERE id=%s",
            (user["id"],),
        )
        db_u = cur.fetchone()
    if not db_u:
        raise HTTPException(404, "User not found")

    unlocked = list(db_u.get("unlocked_sleeves") or ["default"])
    if "default" not in unlocked:
        unlocked.insert(0, "default")
    equipped = db_u.get("equipped_sleeve") or "default"
    pass_id = db_u.get("glimmer_pass_id")
    remote_pass = None

    if pass_id:
        from glimmer_pass import fetch_server_profile
        res = fetch_server_profile(str(pass_id))
        if res.get("ok") and res.get("pass"):
            remote_pass = res["pass"]
            remote_sleeves = remote_pass.get("unlockedSleeves") or []
            merged = list(dict.fromkeys(unlocked + [s for s in remote_sleeves if s in ("default", "solari_sunburst")]))
            if merged != unlocked:
                unlocked = merged
                with DB() as cur:
                    cur.execute("UPDATE users SET unlocked_sleeves=%s WHERE id=%s", (Json(unlocked), db_u["id"]))

    return {
        "ok": True,
        "linked": bool(pass_id),
        "glimmer_pass_id": pass_id,
        "unlocked_sleeves": unlocked,
        "equipped_sleeve": equipped,
        "pass": remote_pass,
    }


@api.post("/pass/exchange")
def exchange_glimmer_pass_code(req: PassExchangeReq, request: Request):
    from glimmer_pass import verify_handoff_code
    user = get_user_from_request(request)
    if not user:
        raise HTTPException(401, "Please sign in to www.glimmerfalltcg.com first before linking Glimmer Pass.")

    with DB() as cur:
        cur.execute("SELECT id, nickname, wins, ai_wins, unlocked_sleeves, equipped_sleeve FROM users WHERE id=%s", (user["id"],))
        db_u = cur.fetchone()
    if not db_u:
        raise HTTPException(404, "User not found")

    total_wins = int(db_u.get("wins") or 0) + int(db_u.get("ai_wins") or 0)
    res = verify_handoff_code(req.code, db_u["id"], db_u["nickname"], total_wins)
    if not res.get("ok") or not res.get("pass"):
        raise HTTPException(400, res.get("error") or "Failed to verify Glimmer Pass handoff code.")

    remote_pass = res["pass"]
    pass_id = str(remote_pass["accountId"])
    unlocked = list(db_u.get("unlocked_sleeves") or ["default"])
    for s in remote_pass.get("unlockedSleeves") or []:
        if s in ("default", "solari_sunburst") and s not in unlocked:
            unlocked.append(s)

    with DB() as cur:
        cur.execute(
            "UPDATE users SET glimmer_pass_id=%s, unlocked_sleeves=%s WHERE id=%s",
            (pass_id, Json(unlocked), db_u["id"]),
        )

    return {
        "ok": True,
        "linked": True,
        "glimmer_pass_id": pass_id,
        "unlocked_sleeves": unlocked,
        "equipped_sleeve": db_u.get("equipped_sleeve") or "default",
        "pass": remote_pass,
    }


@api.post("/pass/sleeve")
def equip_card_sleeve(req: PassSleeveReq, request: Request):
    from glimmer_pass import VALID_SLEEVES
    user = get_user_from_request(request)
    if not user:
        raise HTTPException(401, "Not logged in")
    sleeve_id = (req.sleeve_id or "").strip()
    if sleeve_id not in VALID_SLEEVES:
        raise HTTPException(400, f"Invalid sleeve_id: {sleeve_id}")

    with DB() as cur:
        cur.execute("SELECT unlocked_sleeves FROM users WHERE id=%s", (user["id"],))
        row = cur.fetchone()
        unlocked = list((row or {}).get("unlocked_sleeves") or ["default"])
        if sleeve_id != "default" and sleeve_id not in unlocked:
            raise HTTPException(403, "Complete Read Manga Chapter 1 on www.manga.glimmerfall.online to unlock the Solari Card Sleeve.")
        cur.execute("UPDATE users SET equipped_sleeve=%s WHERE id=%s", (sleeve_id, user["id"]))

    return {"ok": True, "equipped_sleeve": sleeve_id, "unlocked_sleeves": unlocked}


class RedeemCodeReq(BaseModel):
    code: str


class GenerateBatchReq(BaseModel):
    product_type: str
    quantity: int = 10
    batch_label: Optional[str] = None


class WaitlistReq(BaseModel):
    email: str
    interest_tier: str = "founder_box"
    quantity: int = 1
    source: str = "shop"


@api.post("/redeem")
def redeem_physical_code(req: RedeemCodeReq, request: Request):
    from redemption import normalize_code, hash_code, PRODUCT_TIERS
    user = get_user_from_request(request)
    if not user:
        raise HTTPException(401, "Please sign in to claim physical-to-digital rewards.")

    normalized = normalize_code(req.code)
    code_h = hash_code(normalized)

    with DBTx() as cur:
        cur.execute(
            """
            UPDATE redemption_codes
            SET redeemed_by_user_id = %s, redeemed_at = NOW()
            WHERE code_hash = %s AND redeemed_at IS NULL
            RETURNING code_prefix, batch_id, product_type, rewards, redeemed_at
            """,
            (user["id"], code_h),
        )
        claimed = cur.fetchone()
        if not claimed:
            cur.execute("SELECT redeemed_at FROM redemption_codes WHERE code_hash = %s", (code_h,))
            existing = cur.fetchone()
            if existing and existing.get("redeemed_at"):
                raise HTTPException(409, "This redemption code has already been claimed.")
            raise HTTPException(404, "Invalid redemption code. Double-check the characters or scan the QR again.")

        tier = PRODUCT_TIERS.get(claimed["product_type"], {})
        rewards = dict(claimed.get("rewards") or {})
        packs = int(rewards.get("digital_packs", tier.get("digital_packs", 1)))
        glimmer = int(rewards.get("glimmer", tier.get("glimmer", 100)))
        new_badges = list(rewards.get("badges", tier.get("badges", ["First Edition Founder"])))
        new_sleeves = list(rewards.get("sleeves", tier.get("sleeves", [])))
        new_cosmetics = list(rewards.get("cosmetics", tier.get("cosmetics", [])))

        cur.execute(
            "SELECT badges, unlocked_sleeves, unlocked_cosmetics, digital_packs, glimmer_balance FROM users WHERE id = %s FOR UPDATE",
            (user["id"],),
        )
        u_row = cur.fetchone()
        if not u_row:
            raise HTTPException(404, "User account not found.")

        merged_badges = list(dict.fromkeys(list(u_row.get("badges") or []) + new_badges))
        merged_sleeves = list(dict.fromkeys(list(u_row.get("unlocked_sleeves") or ["default"]) + new_sleeves))
        merged_cosmetics = list(dict.fromkeys(list(u_row.get("unlocked_cosmetics") or []) + new_cosmetics))
        total_packs = int(u_row.get("digital_packs") or 0) + packs
        total_glimmer = int(u_row.get("glimmer_balance") or 0) + glimmer

        cur.execute(
            """
            UPDATE users
            SET digital_packs = %s,
                glimmer_balance = %s,
                badges = %s,
                unlocked_sleeves = %s,
                unlocked_cosmetics = %s
            WHERE id = %s
            """,
            (
                total_packs,
                total_glimmer,
                Json(merged_badges),
                Json(merged_sleeves),
                Json(merged_cosmetics),
                user["id"],
            ),
        )

    return {
        "ok": True,
        "product_type": claimed["product_type"],
        "product_label": tier.get("label", claimed["product_type"]),
        "batch_id": claimed["batch_id"],
        "granted": {
            "digital_packs": packs,
            "glimmer": glimmer,
            "badges": new_badges,
            "sleeves": new_sleeves,
            "cosmetics": new_cosmetics,
        },
        "totals": {
            "digital_packs": total_packs,
            "glimmer_balance": total_glimmer,
            "badges": merged_badges,
            "unlocked_sleeves": merged_sleeves,
            "unlocked_cosmetics": merged_cosmetics,
        },
    }


@api.get("/redeem/history")
def get_redemption_history(request: Request):
    from redemption import PRODUCT_TIERS
    user = get_user_from_request(request)
    if not user:
        raise HTTPException(401, "Not logged in")
    with DB() as cur:
        cur.execute(
            "SELECT digital_packs, glimmer_balance, badges, unlocked_sleeves, unlocked_cosmetics FROM users WHERE id = %s",
            (user["id"],),
        )
        u_row = cur.fetchone()
        cur.execute(
            """
            SELECT code_prefix, batch_id, product_type, rewards, redeemed_at
            FROM redemption_codes
            WHERE redeemed_by_user_id = %s
            ORDER BY redeemed_at DESC
            LIMIT 50
            """,
            (user["id"],),
        )
        rows = cur.fetchall()
    history = [
        {
            "code_prefix": r["code_prefix"],
            "batch_id": r["batch_id"],
            "product_type": r["product_type"],
            "product_label": PRODUCT_TIERS.get(r["product_type"], {}).get("label", r["product_type"]),
            "rewards": r["rewards"],
            "redeemed_at": r["redeemed_at"].isoformat() if r.get("redeemed_at") else None,
        }
        for r in rows
    ]
    return {
        "ok": True,
        "digital_packs": int((u_row or {}).get("digital_packs") or 0),
        "glimmer_balance": int((u_row or {}).get("glimmer_balance") or 0),
        "badges": (u_row or {}).get("badges") or [],
        "unlocked_sleeves": (u_row or {}).get("unlocked_sleeves") or ["default"],
        "unlocked_cosmetics": (u_row or {}).get("unlocked_cosmetics") or [],
        "history": history,
    }


@api.post("/admin/redeem/generate")
def admin_generate_redemption_batch(req: GenerateBatchReq, request: Request):
    from redemption import PRODUCT_TIERS, generate_batch_codes
    user = get_user_from_request(request)
    if not user or not user.get("is_admin"):
        raise HTTPException(403, "Admin access required")
    tier = PRODUCT_TIERS.get(req.product_type)
    if not tier:
        raise HTTPException(400, f"Invalid product_type. Choose from: {', '.join(PRODUCT_TIERS.keys())}")
    try:
        generated = generate_batch_codes(req.product_type, int(req.quantity))
    except ValueError as exc:
        raise HTTPException(400, str(exc))

    batch_id = f"{tier['prefix']}-{datetime.datetime.utcnow().strftime('%Y%m%d')}-{uuid.uuid4().hex[:6].upper()}"
    label = (req.batch_label or tier["label"]).strip()[:120]
    rewards_payload = {
        "digital_packs": tier["digital_packs"],
        "glimmer": tier["glimmer"],
        "badges": tier["badges"],
        "sleeves": tier["sleeves"],
        "cosmetics": tier["cosmetics"],
    }

    with DBTx() as cur:
        cur.execute(
            """
            INSERT INTO redemption_batches (batch_id, product_type, label, quantity, rewards, created_by)
            VALUES (%s, %s, %s, %s, %s, %s)
            """,
            (batch_id, req.product_type, label, len(generated), Json(rewards_payload), user.get("nickname") or "admin"),
        )
        for item in generated:
            cur.execute(
                """
                INSERT INTO redemption_codes (code_hash, code_prefix, batch_id, product_type, rewards)
                VALUES (%s, %s, %s, %s, %s)
                """,
                (item["code_hash"], item["code_prefix"], batch_id, req.product_type, Json(rewards_payload)),
            )

    return {
        "ok": True,
        "batch_id": batch_id,
        "product_type": req.product_type,
        "label": label,
        "quantity": len(generated),
        "codes": [{"code": g["code"], "qr_url": g["qr_url"]} for g in generated],
    }


@api.get("/waitlist/stats")
def get_collector_waitlist_stats():
    from redemption import PRINT_RUN_GOAL_BOXES
    with DB() as cur:
        cur.execute(
            """
            SELECT
                COUNT(*)::int AS signups,
                COALESCE(SUM(CASE WHEN interest_tier = 'founder_box' THEN quantity ELSE 1 END), 0)::int AS reserved_units
            FROM collector_waitlist
            """
        )
        row = cur.fetchone() or {"signups": 0, "reserved_units": 0}
    return {
        "ok": True,
        "signups": int(row["signups"] or 0),
        "reserved_boxes": int(row["reserved_units"] or 0),
        "goal_boxes": PRINT_RUN_GOAL_BOXES,
    }


@api.post("/waitlist")
def join_collector_waitlist(req: WaitlistReq):
    from redemption import validate_email, PRINT_RUN_GOAL_BOXES
    try:
        email = validate_email(req.email)
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    tier = req.interest_tier if req.interest_tier in ("founder_box", "starter_bundle", "booster_pack") else "founder_box"
    qty = max(1, min(20, int(req.quantity or 1)))
    src = (req.source or "shop")[:32]

    with DBTx() as cur:
        cur.execute(
            """
            INSERT INTO collector_waitlist (email, interest_tier, quantity, source)
            VALUES (%s, %s, %s, %s)
            ON CONFLICT (email) DO UPDATE SET
                interest_tier = EXCLUDED.interest_tier,
                quantity = EXCLUDED.quantity,
                source = EXCLUDED.source
            """,
            (email, tier, qty, src),
        )
        cur.execute(
            """
            SELECT
                COUNT(*)::int AS signups,
                COALESCE(SUM(CASE WHEN interest_tier = 'founder_box' THEN quantity ELSE 1 END), 0)::int AS reserved_units
            FROM collector_waitlist
            """
        )
        row = cur.fetchone() or {"signups": 1, "reserved_units": qty}

    return {
        "ok": True,
        "message": "Spot reserved on the First Edition 300-Box Collector Waitlist!",
        "signups": int(row["signups"] or 0),
        "reserved_boxes": int(row["reserved_units"] or 0),
        "goal_boxes": PRINT_RUN_GOAL_BOXES,
    }

# ----- SOCIAL & META FEATURES -----

@api.get("/leaderboard")
def get_leaderboard(
    region: Optional[str] = Query("all"),
    faction: Optional[str] = Query("all"),
    tier: Optional[str] = Query("all")
):
    with DB() as cur:
        query = "SELECT nickname, mmr, wins, losses, ai_wins, ai_losses, faction, avatar FROM users WHERE 1=1"
        params = []
        if faction and faction != "all":
            query += " AND faction = %s"
            params.append(faction)

        query += " ORDER BY mmr DESC NULLS LAST, wins DESC LIMIT 100"
        cur.execute(query, tuple(params))
        rows = cur.fetchall()

        annotated = []
        for idx, u in enumerate(rows):
            mmr_val = u.get("mmr") if u.get("mmr") is not None else 1400
            t_info = get_rank_tier(mmr_val)

            # Apply tier filter if requested
            if tier and tier != "all" and t_info["tier"].lower() != tier.lower():
                continue

            wins = u.get("wins") or 0
            losses = u.get("losses") or 0
            total_games = wins + losses
            win_rate = round((wins / total_games) * 100) if total_games > 0 else 0

            # Simulated region tagging for demonstration (EU, NA, APAC)
            user_region = "EU" if idx % 3 == 0 else ("NA" if idx % 3 == 1 else "APAC")
            if region and region != "all" and user_region.lower() != region.lower():
                continue

            annotated.append({
                "rank_num": len(annotated) + 1,
                "nickname": u["nickname"],
                "mmr": mmr_val,
                "tier": t_info["tier"],
                "division": t_info["division"],
                "tier_name": t_info["name"],
                "badge": t_info["badge"],
                "color": t_info["color"],
                "wins": wins,
                "losses": losses,
                "win_rate": win_rate,
                "ai_wins": u.get("ai_wins") or 0,
                "ai_losses": u.get("ai_losses") or 0,
                "faction": u.get("faction") or "Unaligned",
                "avatar": u.get("avatar") or "default_avatar.png",
                "region": user_region
            })

        season_info = {
            "number": 1,
            "name": "Season 1: Dawn of the Factions",
            "ends_in_days": 24,
            "total_competitors": len(annotated),
            "tiers": [
                {"name": "Master", "threshold": 2000, "color": "#FF4500", "badge": "master"},
                {"name": "Diamond", "threshold": 1800, "color": "#B9F2FF", "badge": "diamond"},
                {"name": "Platinum", "threshold": 1600, "color": "#00BFFF", "badge": "platinum"},
                {"name": "Gold", "threshold": 1400, "color": "#F2A900", "badge": "gold"},
                {"name": "Silver", "threshold": 1200, "color": "#C0C0C0", "badge": "silver"},
                {"name": "Bronze", "threshold": 0, "color": "#CD7F32", "badge": "bronze"}
            ]
        }

        return {
            "season": season_info,
            "players": annotated
        }

@api.get("/giveaway/eligible")
def get_giveaway_eligible():
    with DB() as cur:
        cur.execute("SELECT nickname, avatar FROM users WHERE (COALESCE(ai_wins, 0) + COALESCE(ai_losses, 0)) >= 3 AND COALESCE(referrals, 0) >= 1")
        return cur.fetchall()

@api.get("/auth/me/matches")
def get_my_matches(request: Request):
    user = get_user_from_request(request)
    if not user:
        raise HTTPException(401, "Not logged in")
    with DB() as cur:
        cur.execute("SELECT id, player1, player2, player1_deck, player2_deck, status, created_at, state->>'winner' as winner, state->>'turn' as turn FROM matches WHERE (player1=%s OR player2=%s) AND status='ENDED' ORDER BY id DESC LIMIT 20", (user['nickname'], user['nickname']))
        return cur.fetchall()

@api.get("/auth/me/quests")
def get_my_quests(request: Request):
    user = get_user_from_request(request)
    if not user:
        raise HTTPException(401, "Not logged in")
    with DB() as cur:
        cur.execute("SELECT * FROM user_quests WHERE user_id=%s AND created_at >= NOW() - INTERVAL '1 day'", (user['id'],))
        quests = cur.fetchall()
        
        # Check if there is an approved global daily quest for today that the user doesn't have
        cur.execute("SELECT * FROM daily_quests WHERE quest_date = CURRENT_DATE AND is_approved = TRUE")
        daily_quest = cur.fetchone()
        
        if daily_quest:
            # Check if user already has this specific quest active
            has_it = any(q['description'] == daily_quest['description'] for q in quests)
            if not has_it:
                cur.execute("INSERT INTO user_quests (user_id, description, target_value, reward) VALUES (%s, %s, %s, %s) RETURNING *", (user['id'], daily_quest['description'], daily_quest['target_value'], daily_quest['reward']))
                quests.append(cur.fetchone())
                
        # Fallback to random if they have nothing and there's no global quest
        if not quests:
            import random
            q_types = [
                ("Win 3 games", 3, "1 Booster Pack"),
                ("Play 10 Rites", 10, "50 Glimmer"),
            ]
            for desc, tgt, rw in random.sample(q_types, 1):
                cur.execute("INSERT INTO user_quests (user_id, description, target_value, reward) VALUES (%s, %s, %s, %s) RETURNING *", (user['id'], desc, tgt, rw))
                quests.append(cur.fetchone())
        return quests

@api.get("/auth/me/friends")
def get_friends(request: Request):
    user = get_user_from_request(request)
    if not user:
        raise HTTPException(401, "Not logged in")
    with DB() as cur:
        cur.execute('''
            SELECT f.id, f.status, u.nickname, u.avatar, u.mmr,
                   CASE WHEN f.user_id = %s THEN 'outgoing' ELSE 'incoming' END as direction,
                   (SELECT id FROM matches m WHERE (m.player1 = u.nickname OR m.player2 = u.nickname) AND m.status = 'PLAYING' ORDER BY m.id DESC LIMIT 1) as current_match_id,
                   (SELECT CASE WHEN player1 = u.nickname THEN 1 ELSE 2 END FROM matches m WHERE (m.player1 = u.nickname OR m.player2 = u.nickname) AND m.status = 'PLAYING' ORDER BY m.id DESC LIMIT 1) as current_match_slot,
                   (SELECT room_code FROM matches m WHERE (m.player1 = u.nickname OR m.player2 = u.nickname) AND m.status = 'PLAYING' ORDER BY m.id DESC LIMIT 1) as current_room_code
            FROM friendships f
            JOIN users u ON (f.user_id = u.id OR f.friend_id = u.id)
            WHERE (f.user_id = %s OR f.friend_id = %s) AND u.id != %s
        ''', (user['id'], user['id'], user['id'], user['id']))
        return cur.fetchall()

class FriendReq(BaseModel):
    nickname: str

@api.post("/auth/me/friends/request")
def request_friend(req: FriendReq, request: Request):
    user = get_user_from_request(request)
    if not user:
        raise HTTPException(401, "Not logged in")
    if user['nickname'].lower() == req.nickname.lower():
        raise HTTPException(400, "Cannot add yourself.")
    with DB() as cur:
        cur.execute("SELECT id FROM users WHERE nickname ILIKE %s", (req.nickname,))
        target = cur.fetchone()
        if not target:
            raise HTTPException(404, "User not found")
        cur.execute("INSERT INTO friendships (user_id, friend_id, status) VALUES (%s, %s, 'pending') ON CONFLICT (user_id, friend_id) DO NOTHING", (user['id'], target['id']))
    return {"ok": True}

@api.post("/auth/me/friends/{fid}/accept")
def accept_friend(fid: int, request: Request):
    user = get_user_from_request(request)
    with DB() as cur:
        cur.execute("UPDATE friendships SET status='accepted' WHERE id=%s AND friend_id=%s", (fid, user['id']))
    return {"ok": True}


@api.get("/admin/quests")
def get_admin_quests(request: Request):
    if not get_user_from_request(request).get('is_admin'): raise HTTPException(403)
    with DB() as cur:
        cur.execute("SELECT * FROM daily_quests ORDER BY quest_date ASC")
        return cur.fetchall()

class GenerateQuestsReq(BaseModel):
    days: int

@api.post("/admin/quests/generate")
def generate_admin_quests(req: GenerateQuestsReq, request: Request):
    if not get_user_from_request(request).get('is_admin'): raise HTTPException(403)
    import random
    from datetime import date, timedelta
    q_types = [
        ("Win 3 games", 3, "1 Booster Pack"),
        ("Play 10 Rites", 10, "50 Glimmer"),
        ("Deal 50 damage to enemy Nexus", 50, "100 Glimmer"),
        ("Play 5 Solari Entities", 5, "25 Glimmer"),
        ("Cast 5 Flash spells", 5, "25 Glimmer")
    ]
    with DB() as cur:
        # Get the latest quest date, or start from today
        cur.execute("SELECT MAX(quest_date) as max_date FROM daily_quests")
        max_date = cur.fetchone()["max_date"]
        start_date = max_date + timedelta(days=1) if max_date else date.today()
        
        for i in range(req.days):
            target_date = start_date + timedelta(days=i)
            desc, tgt, rw = random.choice(q_types)
            try:
                cur.execute("INSERT INTO daily_quests (quest_date, description, target_value, reward) VALUES (%s, %s, %s, %s)", (target_date, desc, tgt, rw))
            except:
                pass
    return {"ok": True}

@api.post("/admin/quests/{qid}/approve")
def approve_admin_quest(qid: int, request: Request):
    if not get_user_from_request(request).get('is_admin'): raise HTTPException(403)
    with DB() as cur:
        cur.execute("UPDATE daily_quests SET is_approved = TRUE WHERE id = %s", (qid,))
    return {"ok": True}

@api.delete("/admin/quests/{qid}")
def delete_admin_quest(qid: int, request: Request):
    if not get_user_from_request(request).get('is_admin'): raise HTTPException(403)
    with DB() as cur:
        cur.execute("DELETE FROM daily_quests WHERE id = %s", (qid,))
    return {"ok": True}

@api.get("/admin/stats")
def admin_stats():
    with DB() as cur:
        cur.execute("SELECT COUNT(*) as c FROM users")
        gamers = cur.fetchone()["c"]
        cur.execute("SELECT COUNT(*) as c FROM matches WHERE status='PLAYING'")
        matches = cur.fetchone()["c"]
        cur.execute("SELECT SUM(bookings) as b FROM users")
        preorders = cur.fetchone()["b"] or 0
    return {
        "registered_gamers": gamers,
        "active_matches": matches,
        "total_preorders": preorders,
        "gross_revenue": preorders * 80
    }

@api.get("/admin/stats/game")
def admin_telemetry(request: Request):
    with DB() as cur:
        # 1. Deck Win Rates
        cur.execute("""
            SELECT COALESCE(deck_name, 'Unknown Deck') as deck, SUM(wins) as wins, SUM(total_games) as total_games
            FROM (
                SELECT player1_deck as deck_name, 
                       SUM(CASE WHEN CAST(state->>'winner' AS INTEGER) = 1 THEN 1 ELSE 0 END) as wins,
                       COUNT(id) as total_games
                FROM matches WHERE status='ENDED' AND player1_deck IS NOT NULL
                GROUP BY player1_deck
                UNION ALL
                SELECT player2_deck as deck_name, 
                       SUM(CASE WHEN CAST(state->>'winner' AS INTEGER) = 2 THEN 1 ELSE 0 END) as wins,
                       COUNT(id) as total_games
                FROM matches WHERE status='ENDED' AND player2_deck IS NOT NULL
                GROUP BY player2_deck
            ) as combined
            GROUP BY deck_name
            ORDER BY total_games DESC, wins DESC
        """)
        raw_decks = cur.fetchall()
        deck_win_rates = []
        for rd in raw_decks:
            win_rate = (rd["wins"] / rd["total_games"]) * 100 if rd["total_games"] > 0 else 0
            deck_win_rates.append({
                "deck": rd["deck"],
                "winRate": round(win_rate, 1),
                "totalGames": rd["total_games"]
            })

        # 2. Referrals
        cur.execute("SELECT COALESCE(referral_source, 'Direct/Organic') as source, COUNT(*) as count FROM users GROUP BY source")
        referrals = [dict(r) for r in cur.fetchall()]
        
        # 2b. Top Referrers (User Referral Links)
        cur.execute("""
            SELECT u.nickname as referrer, COUNT(r.id) as count
            FROM referrals r
            JOIN users u ON r.referrer_id = u.id
            GROUP BY u.nickname
            ORDER BY count DESC
            LIMIT 50
        """)
        top_referrers = [dict(r) for r in cur.fetchall()]
        
        # 3. First vs Second
        cur.execute("SELECT COUNT(*) as c FROM matches WHERE status='ENDED' AND CAST(state->>'winner' AS INTEGER) = 1")
        p1_wins = cur.fetchone()["c"]
        cur.execute("SELECT COUNT(*) as c FROM matches WHERE status='ENDED' AND CAST(state->>'winner' AS INTEGER) = 2")
        p2_wins = cur.fetchone()["c"]
        
        total_p = p1_wins + p2_wins
        first_win = round((p1_wins / total_p * 100), 1) if total_p > 0 else 50
        second_win = round((p2_wins / total_p * 100), 1) if total_p > 0 else 50

    return {
        "deck_win_rates": deck_win_rates,
        "referrals": referrals,
        "top_referrers": top_referrers,
        "first_vs_second": {
            "first": first_win,
            "second": second_win
        }
    }

class ReportReq(BaseModel):
    username: str
    title: str
    description: str

@api.get("/reports")
def get_reports():
    with DB() as cur:
        cur.execute("SELECT * FROM reports ORDER BY created_at DESC LIMIT 100")
        reports = [dict(r) for r in cur.fetchall()]
        for r in reports:
            r["created_at"] = str(r["created_at"])
        return reports

@api.post("/reports")
def create_report(req: ReportReq):
    with DB() as cur:
        cur.execute(
            "INSERT INTO reports (username, title, description) VALUES (%s, %s, %s) RETURNING id",
            (req.username, req.title, req.description)
        )
        report_id = cur.fetchone()["id"]
    return {"status": "success", "id": report_id}

@api.get("/admin/users")
def get_admin_users(request: Request):
    user = get_user_from_request(request)
    if not user or not user.get("is_admin"):
        raise HTTPException(403, "Access denied")
    with DB() as cur:
        cur.execute("SELECT id, nickname as username, email, is_admin FROM users ORDER BY id DESC")
        return [dict(r) for r in cur.fetchall()]

@api.post("/admin/users/{target_id}/toggle_admin")
def toggle_admin(target_id: int, request: Request):
    user = get_user_from_request(request)
    if not user:
        raise HTTPException(401, "Not logged in")
    
    # Check if caller is one of the owners
    owner_emails = ["swagyser9@gmail.com"]
    if user.get("email") not in owner_emails:
        raise HTTPException(403, "Only owners can modify admin roles")
        
    with DB() as cur:
        cur.execute("SELECT is_admin FROM users WHERE id=%s", (target_id,))
        target = cur.fetchone()
        if not target:
            raise HTTPException(404, "User not found")
        
        new_status = not target["is_admin"]
        cur.execute("UPDATE users SET is_admin=%s WHERE id=%s", (new_status, target_id))
    return {"status": "success", "is_admin": new_status}


class UserStatusReq(BaseModel):
    status: str

@api.put("/admin/users/{target_id}/status")
def admin_set_user_status(target_id: int, req: UserStatusReq, request: Request):
    user = get_user_from_request(request)
    if not user or not user.get("is_admin"): raise HTTPException(403)
    if req.status not in ["active", "suspended", "banned"]:
        raise HTTPException(400, "Invalid status")
    with DB() as cur:
        cur.execute("UPDATE users SET status=%s WHERE id=%s", (req.status, target_id))
    return {"status": "success", "new_status": req.status}

@api.get("/admin/shop/orders")
def admin_get_shop_orders(request: Request):
    user = get_user_from_request(request)
    if not user or not user.get("is_admin"):
        raise HTTPException(403, "Access denied")
    with DB() as cur:
        cur.execute("SELECT * FROM shop_orders WHERE status != 'PENDING' ORDER BY created_at DESC")
        orders = cur.fetchall()
        for o in orders:
            cur.execute("""
                SELECT i.*, p.name as product_name 
                FROM shop_order_items i
                LEFT JOIN shop_products p ON i.product_id = p.id
                WHERE i.order_id = %s
            """, (o["id"],))
            o["items"] = cur.fetchall()
        return orders


@api.get("/shop/products")
def get_public_products():
    with DB() as cur:
        cur.execute("SELECT * FROM shop_products ORDER BY id ASC")
        return cur.fetchall()

@api.get("/admin/shop/products")
def get_admin_products(request: Request):
    user = get_user_from_request(request)
    if not user or not user.get("is_admin"): raise HTTPException(403)
    with DB() as cur:
        cur.execute("SELECT * FROM shop_products ORDER BY id ASC")
        return cur.fetchall()

@api.get("/admin/shop/stats")
def get_admin_shop_stats(request: Request):
    user = get_user_from_request(request)
    if not user or not user.get("is_admin"): raise HTTPException(403)
    with DB() as cur:
        cur.execute("SELECT COUNT(*) as total_orders, COALESCE(SUM(total_amount), 0) as total_revenue FROM shop_orders WHERE status != 'PENDING'")
        stats = cur.fetchone()
        cur.execute("SELECT country, COUNT(*) as count FROM shop_orders WHERE status != 'PENDING' GROUP BY country")
        stats['by_country'] = cur.fetchall()
        return stats



@api.put("/admin/shop/products/{product_id}")
async def update_admin_product(product_id: int, request: Request):
    user = get_user_from_request(request)
    if not user or not user.get("is_admin"): raise HTTPException(403)
    data = await request.json()
    with DB() as cur:
        cur.execute('''
            UPDATE shop_products 
            SET name = %s, description = %s, price = %s, stock = %s, 
                is_preorder = %s, eta = %s, weight_kg = %s, image_url = %s, cost_price = %s
            WHERE id = %s
        ''', (
            data.get('name'), data.get('description'), data.get('price'), data.get('stock'),
            data.get('is_preorder'), data.get('eta'), data.get('weight_kg'), data.get('image_url'),
            data.get('cost_price', 0), product_id
        ))
        return {"success": True}

class CheckoutItem(BaseModel):
    id: int
    quantity: int

class CheckoutReq(BaseModel):
    items: list[CheckoutItem]
    currency: Optional[str] = "sek"

@api.post("/shop/checkout")
def shop_checkout(req: CheckoutReq, request: Request):
    user = get_user_from_request(request)
    curr = (req.currency or "sek").lower().strip()
    if curr not in ["sek", "eur", "usd"]:
        curr = "sek"

    with DB() as cur:
        line_items = []
        total_weight = 0.0
        total_amount = 0.0

        products_info = []
        for item in req.items:
            cur.execute("SELECT id, name, price, image_url, weight_kg, buy_in_price FROM shop_products WHERE id=%s", (item.id,))
            prod = cur.fetchone()
            if not prod: continue

            usd_price = float(prod.get("price") or 0.0)
            if curr == "sek":
                if abs(usd_price - 19.99) < 0.5:
                    unit_amount = 21900
                    display_price = 219.0
                elif abs(usd_price - 119.99) < 1.0:
                    unit_amount = 129900
                    display_price = 1299.0
                else:
                    unit_amount = int(round(usd_price * 11.0)) * 100
                    display_price = unit_amount / 100.0
            elif curr == "eur":
                if abs(usd_price - 19.99) < 0.5:
                    unit_amount = 1899
                    display_price = 18.99
                elif abs(usd_price - 119.99) < 1.0:
                    unit_amount = 10999
                    display_price = 109.99
                else:
                    unit_amount = int(round(usd_price * 0.95)) * 100
                    display_price = unit_amount / 100.0
            else:
                unit_amount = int(usd_price * 100)
                display_price = usd_price

            total_weight += float(prod.get("weight_kg") or 0.0) * item.quantity
            total_amount += display_price * item.quantity
            products_info.append((prod, item.quantity, display_price))

            line_item = {
                "price_data": {
                    "currency": curr,
                    "product_data": {
                        "name": prod["name"],
                    },
                    "unit_amount": unit_amount,
                },
                "quantity": item.quantity,
            }
            if prod["image_url"]:
                line_item["price_data"]["product_data"]["images"] = [prod["image_url"]]
            line_items.append(line_item)

        if not line_items:
            raise HTTPException(400, "Invalid products")

        if curr == "sek":
            shipping_options = [
                {
                    "shipping_rate_data": {
                        "type": "fixed_amount",
                        "fixed_amount": {"amount": 4900, "currency": "sek"},
                        "display_name": "PostNord Standard Inrikes (Spårbart)",
                        "delivery_estimate": {
                            "minimum": {"unit": "business_day", "value": 2},
                            "maximum": {"unit": "business_day", "value": 4},
                        },
                    },
                },
                {
                    "shipping_rate_data": {
                        "type": "fixed_amount",
                        "fixed_amount": {"amount": 9900, "currency": "sek"},
                        "display_name": "PostNord Norden & Europa (Spårbart)",
                        "delivery_estimate": {
                            "minimum": {"unit": "business_day", "value": 3},
                            "maximum": {"unit": "business_day", "value": 6},
                        },
                    },
                },
                {
                    "shipping_rate_data": {
                        "type": "fixed_amount",
                        "fixed_amount": {"amount": 18900, "currency": "sek"},
                        "display_name": "PostNord Priority Express International",
                        "delivery_estimate": {
                            "minimum": {"unit": "business_day", "value": 1},
                            "maximum": {"unit": "business_day", "value": 3},
                        },
                    },
                }
            ]
        elif curr == "eur":
            shipping_options = [
                {
                    "shipping_rate_data": {
                        "type": "fixed_amount",
                        "fixed_amount": {"amount": 500, "currency": "eur"},
                        "display_name": "PostNord Standard (EU Tracked)",
                        "delivery_estimate": {
                            "minimum": {"unit": "business_day", "value": 3},
                            "maximum": {"unit": "business_day", "value": 6},
                        },
                    },
                },
                {
                    "shipping_rate_data": {
                        "type": "fixed_amount",
                        "fixed_amount": {"amount": 1000, "currency": "eur"},
                        "display_name": "PostNord Priority Express EU",
                        "delivery_estimate": {
                            "minimum": {"unit": "business_day", "value": 2},
                            "maximum": {"unit": "business_day", "value": 4},
                        },
                    },
                },
                {
                    "shipping_rate_data": {
                        "type": "fixed_amount",
                        "fixed_amount": {"amount": 1900, "currency": "eur"},
                        "display_name": "International Global Tracked",
                        "delivery_estimate": {
                            "minimum": {"unit": "business_day", "value": 3},
                            "maximum": {"unit": "business_day", "value": 7},
                        },
                    },
                }
            ]
        else:
            shipping_options = [
                {
                    "shipping_rate_data": {
                        "type": "fixed_amount",
                        "fixed_amount": {"amount": 900, "currency": "usd"},
                        "display_name": "Standard Shipping (PostNord Tracked)",
                        "delivery_estimate": {
                            "minimum": {"unit": "business_day", "value": 3},
                            "maximum": {"unit": "business_day", "value": 7},
                        },
                    },
                },
                {
                    "shipping_rate_data": {
                        "type": "fixed_amount",
                        "fixed_amount": {"amount": 1900, "currency": "usd"},
                        "display_name": "Express / International Priority",
                        "delivery_estimate": {
                            "minimum": {"unit": "business_day", "value": 1},
                            "maximum": {"unit": "business_day", "value": 3},
                        },
                    },
                }
            ]

        session = stripe.checkout.Session.create(
            payment_method_types=["card"],
            line_items=line_items,
            mode="payment",
            shipping_address_collection={
                "allowed_countries": ["SE", "NO", "DK", "FI", "DE", "GB", "US", "CA", "FR", "NL", "BE", "AT", "CH", "ES", "IT", "PL", "AU", "NZ"]
            },
            phone_number_collection={
                "enabled": True
            },
            shipping_options=shipping_options,
            success_url=request.headers.get("origin", "http://localhost:3000") + f"/shop?success=true&session_id={{CHECKOUT_SESSION_ID}}&currency={curr}",
            cancel_url=request.headers.get("origin", "http://localhost:3000") + "/shop?canceled=true",
        )

        # Save pending order
        cur.execute(
            "INSERT INTO shop_orders (user_id, stripe_session_id, status, total_weight_kg, total_amount, total_cogs) VALUES (%s, %s, 'PENDING', %s, %s, %s) RETURNING id",
            (user['id'] if user else None, session.id, total_weight, total_amount, sum(float(p.get("cost_price") or p.get("buy_in_price") or 0.0) * q for p, q, _ in products_info))
        )
        order_id = cur.fetchone()["id"]

        for prod, qty, disp_p in products_info:
            cur.execute(
                "INSERT INTO shop_order_items (order_id, product_id, quantity, price_at_purchase, buy_in_price_at_purchase) VALUES (%s, %s, %s, %s, %s)",
                (order_id, prod["id"], qty, disp_p, prod.get("cost_price") or prod.get("buy_in_price") or 0.0)
            )

        return {"url": session.url}

@api.get("/shop/orders/session/{session_id}")
def get_order_by_session(session_id: str):
    with DB() as cur:
        cur.execute("SELECT * FROM shop_orders WHERE stripe_session_id = %s", (session_id,))
        order = cur.fetchone()
        if not order:
            raise HTTPException(404, "Order not found")
        
        cur.execute("""
            SELECT i.*, p.name as product_name 
            FROM shop_order_items i
            LEFT JOIN shop_products p ON i.product_id = p.id
            WHERE i.order_id = %s
        """, (order["id"],))
        order["items"] = cur.fetchall()
        
        # Add a rough ETA string based on current data
        # If it's a pre-order, the ETA is the product's ETA. Otherwise, 3-7 days.
        order["delivery_eta"] = "3-7 business days"
        return order

@api.post("/shop/webhook")
async def stripe_webhook(request: Request):
    payload = await request.body()
    sig_header = request.headers.get("stripe-signature")
    webhook_secret = os.environ.get("STRIPE_WEBHOOK_SECRET", "")
    
    event = None
    try:
        if webhook_secret:
            event = stripe.Webhook.construct_event(payload, sig_header, webhook_secret)
        else:
            event = json.loads(payload)
    except Exception as e:
        logger.error(f"Webhook error: {e}")
        raise HTTPException(400, "Webhook Error")

    if event['type'] == 'checkout.session.completed':
        session = event['data']['object']
        session_id = session.get('id')
        
        shipping = session.get('shipping_details') or {}
        customer_details = session.get('customer_details') or {}
        customer_email = customer_details.get('email')
        phone = customer_details.get('phone') or shipping.get('phone')
        
        # Address fallback to customer_details if shipping_details is empty
        addr_dict = shipping.get('address') or customer_details.get('address') or {}
        country = addr_dict.get('country', '')
        
        address_parts = [
            addr_dict.get('line1'),
            addr_dict.get('line2'),
            addr_dict.get('city'),
            addr_dict.get('state'),
            addr_dict.get('postal_code')
        ]
        address_str = ", ".join([p for p in address_parts if p])
        
        customer_name = shipping.get('name') or customer_details.get('name') or ""
        name_parts = customer_name.split(' ', 1)
        first_name = name_parts[0] if name_parts else ""
        last_name = name_parts[1] if len(name_parts) > 1 else ""
        
        shipping_json = json.dumps(addr_dict)
        
        total_details = session.get('total_details') or {}
        shipping_cost = (total_details.get('amount_shipping') or 0) / 100.0
        tax_amount = (total_details.get('amount_tax') or 0) / 100.0
        total_amount = (session.get('amount_total') or 0) / 100.0
            
        with DB() as cur:
            cur.execute(
                "UPDATE shop_orders SET status='PAID', first_name=%s, last_name=%s, address=%s, country=%s, shipping_cost=%s, tax_amount=%s, phone=%s, user_email=%s, customer_name=%s, shipping_address=%s, total_amount=%s WHERE stripe_session_id=%s RETURNING id",
                (first_name, last_name, address_str.strip(", "), country, shipping_cost, tax_amount, phone, customer_email, customer_name, shipping_json, total_amount, session_id)
            )
            updated = cur.fetchone()
            if updated and customer_email:
                order_id = updated["id"]
                
                # Fetch items for the email
                cur.execute("""
                    SELECT i.*, p.name as product_name 
                    FROM shop_order_items i
                    LEFT JOIN shop_products p ON i.product_id = p.id
                    WHERE i.order_id = %s
                """, (order_id,))
                items = cur.fetchall()
                
                items_html = ""
                for item in items:
                    items_html += f'''
                    <tr>
                        <td style="padding: 12px; border-bottom: 1px solid #333; color: #fff;">{item.get('product_name', 'Unknown Product')}</td>
                        <td style="padding: 12px; border-bottom: 1px solid #333; color: #aaa; text-align: center;">x{item.get('quantity', 1)}</td>
                        <td style="padding: 12px; border-bottom: 1px solid #333; color: #22E07B; text-align: right;">${item.get('price_at_purchase', 0)}</td>
                    </tr>
                    '''
                
                # Send receipt via Resend
                receipt_html = f'''
                <div style="font-family: 'Helvetica Neue', Helvetica, Arial, sans-serif; background-color: #0d0d0d; color: #ffffff; padding: 40px 20px; max-width: 600px; margin: 0 auto; border-radius: 8px;">
                    <div style="text-align: center; margin-bottom: 30px;">
                        <h1 style="color: #F2A900; margin: 0; font-size: 28px; text-transform: uppercase; letter-spacing: 2px;">GlimmerFall</h1>
                        <p style="color: #00BFFF; font-size: 14px; margin-top: 5px;">The Multiverse TCG</p>
                    </div>
                    
                    <p style="font-size: 16px; line-height: 1.5; color: #e0e0e0;">
                        Greetings <strong>{first_name} {last_name}</strong>,<br><br>
                        The Void acknowledges your tribute. Your order <strong>#{order_id}</strong> has been secured and is being prepared by our scribes. Whether you wield the blinding light of the Solari, the raw elemental wrath of Gaia, the necrotic persistence of the Graveglass, or the chronomancy of the Fractured Continuum, your journey is about to ascend.
                    </p>
                    
                    <div style="background-color: #1a1a1a; border-radius: 8px; padding: 20px; margin-top: 30px;">
                        <h3 style="color: #F2A900; margin-top: 0; border-bottom: 1px solid #333; padding-bottom: 10px;">Order Summary</h3>
                        <table style="width: 100%; border-collapse: collapse;">
                            {items_html}
                        </table>
                        <div style="margin-top: 20px; text-align: right;">
                            <p style="color: #aaa; margin: 5px 0;">Shipping: ${shipping_cost}</p>
                            <p style="color: #F2A900; font-size: 18px; font-weight: bold; margin: 5px 0;">Total Paid: ${total_amount}</p>
                        </div>
                    </div>
                    
                    <div style="background-color: #1a1a1a; border-radius: 8px; padding: 20px; margin-top: 20px;">
                        <h3 style="color: #00BFFF; margin-top: 0; border-bottom: 1px solid #333; padding-bottom: 10px;">Shipping Destination</h3>
                        <p style="color: #ccc; line-height: 1.5; margin-bottom: 0;">
                            {address_str.strip(", ")}<br>{country}
                        </p>
                    </div>
                    
                    <p style="text-align: center; color: #666; font-size: 12px; margin-top: 40px;">
                        May the Glimmer guide your path.<br>
                        © 2026 GlimmerFall TCG
                    </p>
                </div>
                '''
                
                try:
                    resend.Emails.send({
                        "from": "GlimmerFall <noreply@glimmerfalltcg.com>",
                        "to": [customer_email],
                        "subject": f"Your GlimmerFall Order #{order_id} is Confirmed",
                        "html": receipt_html
                    })
                except Exception as e:
                    logger.error(f"Failed to send receipt: {e}")

    return {"status": "success"}


# ============================================================================
# GLIMMER CURRENCY + REFERRALS + QUEST CLAIMS + PERSONAL DECKS
# ============================================================================

def grant_glimmer(cur, user_id: int, amount: int, source: str,
                  ref_id: str = None, memo: str = None) -> int:
    """Atomic credit/debit. Returns new balance. Raises 400 on insufficient."""
    if amount < 0:
        cur.execute("SELECT glimmer_balance FROM users WHERE id=%s FOR UPDATE", (user_id,))
        row = cur.fetchone()
        if not row:
            raise HTTPException(404, "User not found")
        if (row["glimmer_balance"] or 0) + amount < 0:
            raise HTTPException(400, "Insufficient Glimmer")
    cur.execute(
        "INSERT INTO glimmer_transactions (user_id, amount, source, ref_id, memo) "
        "VALUES (%s, %s, %s, %s, %s)",
        (user_id, amount, source, ref_id, memo),
    )
    cur.execute(
        "UPDATE users SET glimmer_balance = COALESCE(glimmer_balance, 0) + %s "
        "WHERE id=%s RETURNING glimmer_balance",
        (amount, user_id),
    )
    return cur.fetchone()["glimmer_balance"]


@api.get("/glimmer/balance")
def get_glimmer_balance(request: Request):
    user = get_user_from_request(request)
    if not user:
        raise HTTPException(401, "Not logged in")
    with DB() as cur:
        cur.execute("SELECT glimmer_balance, referral_code FROM users WHERE id=%s", (user["id"],))
        row = cur.fetchone()
        if not row:
            raise HTTPException(404)
    return {"balance": row["glimmer_balance"] or 0, "referral_code": row["referral_code"]}


@api.get("/glimmer/transactions")
def get_glimmer_transactions(request: Request):
    user = get_user_from_request(request)
    if not user:
        raise HTTPException(401, "Not logged in")
    with DB() as cur:
        cur.execute(
            "SELECT id, amount, source, ref_id, memo, created_at "
            "FROM glimmer_transactions WHERE user_id=%s "
            "ORDER BY created_at DESC LIMIT 50",
            (user["id"],),
        )
        rows = cur.fetchall()
        for r in rows:
            r["created_at"] = str(r["created_at"])
        return rows


@api.post("/quests/{qid}/claim")
def claim_quest_reward(qid: int, request: Request):
    user = get_user_from_request(request)
    if not user:
        raise HTTPException(401, "Not logged in")
    with DB() as cur:
        cur.execute(
            "SELECT id, reward_glimmer, is_completed, reward_claimed, description, reward "
            "FROM user_quests WHERE id=%s AND user_id=%s FOR UPDATE",
            (qid, user["id"]),
        )
        q = cur.fetchone()
        if not q:
            raise HTTPException(404, "Quest not found")
        if not q["is_completed"]:
            raise HTTPException(400, "Quest is not yet completed")
        if q["reward_claimed"]:
            raise HTTPException(400, "Reward already claimed")
        cur.execute("UPDATE user_quests SET reward_claimed=TRUE WHERE id=%s", (qid,))
        credited = q["reward_glimmer"] or 0
        new_balance = user.get("glimmer_balance") or 0
        if credited > 0:
            new_balance = grant_glimmer(
                cur, user["id"], credited, "quest",
                ref_id=str(qid), memo=q["description"][:250]
            )
        
        reward_str = q.get("reward") or ""
        credited_items = []
        if "Booster Pack" in reward_str or "Pack" in reward_str:
            import re
            m = re.search(r'(\d+)\s*x\s*(.*Pack.*)', reward_str, re.IGNORECASE)
            qty = int(m.group(1)) if m else 1
            item_name = m.group(2).strip() if m else reward_str.strip()
            cur.execute("""
                INSERT INTO user_inventory (user_id, item_name, quantity)
                VALUES (%s, %s, %s)
                ON CONFLICT (user_id, item_name)
                DO UPDATE SET quantity = user_inventory.quantity + EXCLUDED.quantity
            """, (user["id"], item_name, qty))
            credited_items.append(f"{qty}x {item_name}")
            
    return {"ok": True, "credited": credited, "balance": new_balance, "credited_items": credited_items}

@api.get("/auth/me/inventory")
def get_my_inventory(request: Request):
    user = get_user_from_request(request)
    if not user:
        raise HTTPException(401, "Not logged in")
    with DB() as cur:
        cur.execute("SELECT item_name, quantity FROM user_inventory WHERE user_id=%s AND quantity > 0", (user['id'],))
        return cur.fetchall()


# ---------- quest progress bumping (called from game_engine hooks) ----------
_QUEST_TRIGGERS = [
    # (regex on description.lower(), event, extra tag)
    (re.compile(r"\brites?\b"),                     "play_rite",   None),
    (re.compile(r"\bflash spells?\b"),              "play_flash",  None),
    (re.compile(r"damage to (enemy |the enemy )?nexus"), "nexus_damage", None),
    (re.compile(r"solari entit"),                   "play_faction_entity", "solari"),
    (re.compile(r"umbri entit"),                    "play_faction_entity", "umbri"),
    (re.compile(r"terra entit"),                    "play_faction_entity", "terra"),
    (re.compile(r"aether entit"),                   "play_faction_entity", "aether"),
    (re.compile(r"\bwin \d+ (game|match|matches)"), "win_game",    None),
    (re.compile(r"destroy \d+ (enemy )?entit"),     "entity_kill", None),
    (re.compile(r"draw \d+ cards?"),                "draw_card",   None),
]


def _quest_matches(description: str, event: str, meta: dict) -> bool:
    if not description:
        return False
    d = description.lower()
    for regex, ev, tag in _QUEST_TRIGGERS:
        if not regex.search(d):
            continue
        if ev != event:
            continue
        if tag and (meta.get("faction", "").lower() != tag):
            continue
        return True
    return False


def bump_quest_progress(nickname: str, event: str, meta: dict = None):
    """Increment matching user_quests. Called from game_engine hooks.
    Safe: swallow all exceptions so gameplay is never blocked."""
    if not nickname or nickname == "GlimmerBot":
        return
    meta = meta or {}
    amount = int(meta.get("amount", 1))
    try:
        with DB() as cur:
            cur.execute("SELECT id FROM users WHERE nickname=%s", (nickname,))
            u = cur.fetchone()
            if not u:
                return
            cur.execute(
                "SELECT id, description, target_value, current_value "
                "FROM user_quests WHERE user_id=%s AND is_completed=FALSE "
                "AND created_at >= NOW() - INTERVAL '1 day'",
                (u["id"],),
            )
            quests = cur.fetchall()
            for q in quests:
                if not _quest_matches(q["description"], event, meta):
                    continue
                new_val = min((q["current_value"] or 0) + amount, q["target_value"])
                done = new_val >= q["target_value"]
                cur.execute(
                    "UPDATE user_quests SET current_value=%s, is_completed=%s WHERE id=%s",
                    (new_val, done, q["id"]),
                )
    except Exception as e:
        logger.warning(f"bump_quest_progress error: {e}")


# Wire quest bumper into game engine (avoids circular import).
ge.set_quest_hook(bump_quest_progress)


# ---------- Personal (server-side) decks ----------
class PersonalDeckReq(BaseModel):
    deck_name: str
    deck_cards: list  # [{card_name: str, count: int}]


@api.get("/auth/me/decks")
def list_my_decks(request: Request):
    user = get_user_from_request(request)
    if not user:
        raise HTTPException(401, "Not logged in")
    with DB() as cur:
        cur.execute("""
            SELECT d.id, d.deck_name, d.is_public, d.created_at,
                   (SELECT COUNT(*) FROM deck_likes dl WHERE dl.deck_id = d.id) as likes_count
            FROM decks d
            WHERE d.user_id=%s
            ORDER BY d.created_at DESC
            LIMIT 60
        """, (user["id"],))
        decks = [dict(r) for r in cur.fetchall()]
        if not decks:
            return []
        deck_ids = tuple(d["id"] for d in decks)
        cur.execute(
            """SELECT dc.deck_id, dc.card_name, dc.count, c.faction, c.image_url, c.id as card_id
               FROM deck_cards dc
               LEFT JOIN (
                   SELECT id, name, faction, image_url FROM cards
                   UNION ALL
                   SELECT id, name, faction, image_url FROM cards2
               ) c ON dc.card_name = c.name
               WHERE dc.deck_id IN %s""",
            (deck_ids,),
        )
        cards = [dict(r) for r in cur.fetchall()]
        for d in decks:
            d["created_at"] = str(d["created_at"])
            d["cards"] = [c for c in cards if c["deck_id"] == d["id"]]
        return decks


@api.post("/auth/me/decks")
def create_my_deck(req: PersonalDeckReq, request: Request):
    user = get_user_from_request(request)
    if not user:
        raise HTTPException(401, "Not logged in")
    with DB() as cur:
        cur.execute(
            "INSERT INTO decks (username, deck_name, user_id, is_public) "
            "VALUES (%s, %s, %s, FALSE) RETURNING id",
            (user["nickname"], req.deck_name, user["id"]),
        )
        deck_id = cur.fetchone()["id"]
        for c in req.deck_cards:
            cur.execute(
                "INSERT INTO deck_cards (deck_id, card_name, count) VALUES (%s, %s, %s)",
                (deck_id, c.get("card_name") or c.get("name"), int(c.get("count", 1))),
            )
    return {"ok": True, "deck_id": deck_id}


@api.put("/auth/me/decks/{deck_id}")
def update_my_deck(deck_id: int, req: PersonalDeckReq, request: Request):
    user = get_user_from_request(request)
    if not user:
        raise HTTPException(401, "Not logged in")
    with DB() as cur:
        cur.execute("SELECT id FROM decks WHERE id=%s AND user_id=%s", (deck_id, user["id"]))
        if not cur.fetchone():
            raise HTTPException(404, "Deck not found")
        cur.execute("UPDATE decks SET deck_name=%s WHERE id=%s", (req.deck_name, deck_id))
        cur.execute("DELETE FROM deck_cards WHERE deck_id=%s", (deck_id,))
        for c in req.deck_cards:
            cur.execute(
                "INSERT INTO deck_cards (deck_id, card_name, count) VALUES (%s, %s, %s)",
                (deck_id, c.get("card_name") or c.get("name"), int(c.get("count", 1))),
            )
    return {"ok": True}


@api.delete("/auth/me/decks/{deck_id}")
def delete_my_deck(deck_id: int, request: Request):
    user = get_user_from_request(request)
    if not user:
        raise HTTPException(401, "Not logged in")
    with DB() as cur:
        cur.execute("DELETE FROM deck_cards WHERE deck_id IN (SELECT id FROM decks WHERE id=%s AND user_id=%s)", (deck_id, user["id"]))
        cur.execute("DELETE FROM decks WHERE id=%s AND user_id=%s", (deck_id, user["id"]))
        if cur.rowcount == 0:
            raise HTTPException(404, "Deck not found")
    return {"ok": True}


@api.post("/decks/{deck_id}/clone")
def clone_deck(deck_id: int, request: Request):
    """Copy a public deck into the caller's private decks."""
    user = get_user_from_request(request)
    if not user:
        raise HTTPException(401, "Not logged in")
    with DB() as cur:
        cur.execute("SELECT deck_name, is_public FROM decks WHERE id=%s", (deck_id,))
        src = cur.fetchone()
        if not src:
            raise HTTPException(404, "Deck not found")
        if not src["is_public"]:
            raise HTTPException(403, "Deck is private")
        cur.execute(
            "INSERT INTO decks (username, deck_name, user_id, is_public) "
            "VALUES (%s, %s, %s, FALSE) RETURNING id",
            (user["nickname"], src['deck_name'], user["id"]),
        )
        new_id = cur.fetchone()["id"]
        cur.execute("SELECT card_name, count FROM deck_cards WHERE deck_id=%s", (deck_id,))
        for c in cur.fetchall():
            cur.execute(
                "INSERT INTO deck_cards (deck_id, card_name, count) VALUES (%s, %s, %s)",
                (new_id, c["card_name"], c["count"]),
            )
    return {"ok": True, "deck_id": new_id}


@api.post("/auth/me/decks/{deck_id}/publish")
def publish_my_deck(deck_id: int, request: Request):
    user = get_user_from_request(request)
    if not user:
        raise HTTPException(401, "Not logged in")
    with DB() as cur:
        cur.execute(
            "UPDATE decks SET is_public=TRUE WHERE id=%s AND user_id=%s RETURNING id",
            (deck_id, user["id"]),
        )
        if not cur.fetchone():
            raise HTTPException(404, "Deck not found")
    return {"ok": True}


@api.post("/auth/me/decks/{deck_id}/unpublish")
def unpublish_my_deck(deck_id: int, request: Request):
    user = get_user_from_request(request)
    if not user:
        raise HTTPException(401, "Not logged in")
    with DB() as cur:
        cur.execute(
            "UPDATE decks SET is_public=FALSE WHERE id=%s AND user_id=%s RETURNING id",
            (deck_id, user["id"]),
        )
        if not cur.fetchone():
            raise HTTPException(404, "Deck not found")
    return {"ok": True}


# ---------- Community deck browser with sort ----------
@api.get("/decks/community")
def get_community_decks_sorted(
    sort: str = Query("upvotes", regex="^(upvotes|newest|trending)$"),
    faction: Optional[str] = None,
    request: Request = None,
):
    user = get_user_from_request(request) if request else None
    user_email = user["email"] if user else None

    order_sql = {
        "upvotes":  "likes_count DESC, d.created_at DESC",
        "newest":   "d.created_at DESC",
        "trending": "recent_likes DESC, d.created_at DESC",
    }[sort]

    with DB() as cur:
        cur.execute(f"""
            SELECT d.id, d.username, d.deck_name, d.created_at, d.is_preconstructed,
                   COALESCE(d.is_public, TRUE) as is_public,
                   (SELECT COUNT(*) FROM deck_likes dl WHERE dl.deck_id = d.id) as likes_count,
                   (SELECT COUNT(*) FROM deck_likes dl WHERE dl.deck_id = d.id AND dl.created_at >= NOW() - INTERVAL '7 days') as recent_likes
            FROM decks d
            WHERE COALESCE(d.is_public, TRUE) = TRUE
            ORDER BY {order_sql}
            LIMIT 80
        """)
        decks = [dict(r) for r in cur.fetchall()]
        if not decks:
            return []
        deck_ids = tuple(d["id"] for d in decks)
        cur.execute(
            "SELECT dc.deck_id, dc.card_name, dc.count, c.faction, c.image_url "
            "FROM deck_cards dc LEFT JOIN cards c ON dc.card_name = c.name "
            "WHERE dc.deck_id IN %s",
            (deck_ids,),
        )
        cards = [dict(r) for r in cur.fetchall()]
        user_likes = set()
        if user_email:
            cur.execute(
                "SELECT deck_id FROM deck_likes WHERE user_email=%s AND deck_id IN %s",
                (user_email, deck_ids),
            )
            user_likes = {r["deck_id"] for r in cur.fetchall()}
        result = []
        for d in decks:
            d["created_at"] = str(d["created_at"])
            d["cards"] = [c for c in cards if c["deck_id"] == d["id"]]
            d["liked_by_me"] = d["id"] in user_likes
            if faction:
                # faction filter: at least one card in the deck matches
                if not any(c.get("faction", "").lower() == faction.lower() for c in d["cards"]):
                    continue
            result.append(d)
        return result


# ---------- Referral link fetch for logged-in user ----------
@api.get("/auth/me/referral")
def get_my_referral(request: Request):
    user = get_user_from_request(request)
    if not user:
        raise HTTPException(401, "Not logged in")
    with DB() as cur:
        cur.execute("SELECT referral_code, referrals FROM users WHERE id=%s", (user["id"],))
        u = cur.fetchone()
        cur.execute(
            "SELECT COUNT(*) as c, COALESCE(SUM(reward_amount),0) as g "
            "FROM referrals WHERE referrer_id=%s AND status='rewarded'",
            (user["id"],),
        )
        stats = cur.fetchone()
    return {
        "referral_code": u["referral_code"] if u else None,
        "referrals": (u["referrals"] if u else 0) or 0,
        "verified_referrals": stats["c"] if stats else 0,
        "glimmer_from_referrals": stats["g"] if stats else 0,
    }


# ---------- Moved from tail: routes must be BEFORE include_router ----------

@api.get("/matchmaking/queue_size")
def get_queue_size():
    with DB() as cur:
        cur.execute("SELECT COUNT(*) as c FROM matches WHERE status='WAITING' AND player2 IS NULL AND is_ranked = TRUE")
        row = cur.fetchone()
        return {"queue_size": row["c"] if row else 0}


class OrderUpdateReq(BaseModel):
    status: Optional[str] = None
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    address: Optional[str] = None
    country: Optional[str] = None


@api.put("/admin/shop/orders/{order_id}")
def update_admin_shop_order(order_id: int, req: OrderUpdateReq, request: Request):
    user = get_user_from_request(request)
    if not user or not user.get("is_admin"):
        raise HTTPException(403)
    with DB() as cur:
        cur.execute("""
            UPDATE shop_orders
            SET status=COALESCE(%s, status), first_name=COALESCE(%s, first_name),
                last_name=COALESCE(%s, last_name), address=COALESCE(%s, address),
                country=COALESCE(%s, country)
            WHERE id=%s
        """, (req.status, req.first_name, req.last_name, req.address, req.country, order_id))
    return {"status": "success"}


@api.delete("/admin/shop/orders/{order_id}")
def delete_admin_shop_order(order_id: int, request: Request):
    user = get_user_from_request(request)
    if not user or not user.get("is_admin"):
        raise HTTPException(403)
    with DB() as cur:
        cur.execute("DELETE FROM shop_order_items WHERE order_id=%s", (order_id,))
        cur.execute("DELETE FROM shop_orders WHERE id=%s", (order_id,))
    return {"status": "success"}


@api.post("/admin/users/{target_id}/reset-password")
def admin_reset_user_password_v2(target_id: int, request: Request):
    user = get_user_from_request(request)
    if not user or not user.get("is_admin"):
        raise HTTPException(403)
    import string, random
    new_password = ''.join(random.choices(string.ascii_letters + string.digits, k=10))
    hashed = bcrypt.hashpw(new_password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
    with DB() as cur:
        cur.execute("SELECT email, nickname FROM users WHERE id=%s", (target_id,))
        target = cur.fetchone()
        if not target:
            raise HTTPException(404, "User not found")
        cur.execute("UPDATE users SET password_hash=%s WHERE id=%s", (hashed, target_id))
    html = f"""
    <div style="font-family: 'Helvetica Neue', Arial, sans-serif; max-width: 600px; margin: 0 auto; background-color: #0B0C10; color: #FFFFFF; padding: 40px; border-radius: 12px;">
      <h1 style="color: #00BFFF; text-align: center;">Password Reset</h1>
      <p>Hello {target['nickname']},</p>
      <p>Your new temporary password is:</p>
      <h2 style="text-align: center; color: #F2A900; background-color: #1a1a1a; padding: 10px; border-radius: 8px;">{new_password}</h2>
    </div>
    """
    try:
        resend.Emails.send({
            "from": "GlimmerFall <noreply@glimmerfalltcg.com>",
            "to": [target['email']],
            "subject": "Your GlimmerFall Password Has Been Reset",
            "html": html
        })
    except Exception as e:
        logger.error(f"Failed to send reset email: {e}")
    return {"status": "success", "message": "Password reset email sent."}

# --- Leadership & Diplomacy API ---

@api.get("/admin/leadership/transactions")
def get_leadership_transactions(request: Request):
    user = get_user_from_request(request)
    if not user or not user.get("is_admin"): raise HTTPException(403)
    with DB() as cur:
        # Shop orders total revenue (multiplied by 10 for SEK approximation)
        cur.execute("SELECT SUM(total_amount * 10) as total_usd FROM shop_orders WHERE status = 'PAID'")
        shop_rev = cur.fetchone()["total_usd"] or 0.0
        
        # Custom manual transactions sum
        cur.execute("SELECT SUM(amount) as custom_total FROM custom_transactions")
        custom_rev = cur.fetchone()["custom_total"] or 0.0
        
        usd = float(shop_rev) + float(custom_rev)
        
        # Glimmer purchases total
        cur.execute("SELECT SUM(amount) as total_glimmer FROM glimmer_transactions WHERE source != 'signup_bonus'")
        glimmer = cur.fetchone()["total_glimmer"] or 0
        # Campaign Expenses
        cur.execute("SELECT SUM(cost) as total_marketing FROM campaigns")
        marketing = cur.fetchone()["total_marketing"] or 0.0
        
        # Recent shop transactions (x10)
        cur.execute("SELECT id, user_email as email, (total_amount * 10) as total_price, status, created_at FROM shop_orders WHERE status = 'PAID' ORDER BY created_at DESC LIMIT 20")
        recent_shop = cur.fetchall()
        
        # Custom transactions
        cur.execute("SELECT * FROM custom_transactions ORDER BY date DESC LIMIT 50")
        custom_tx = cur.fetchall()
        
        return {
            "total_usd": usd, 
            "total_glimmer": glimmer, 
            "total_marketing": float(marketing),
            "recent_shop": recent_shop,
            "custom_transactions": custom_tx
        }

@api.post("/admin/leadership/transactions")
def create_custom_transaction(req: dict, request: Request):
    user = get_user_from_request(request)
    if not user or not user.get("is_admin"): raise HTTPException(403)
    with DB() as cur:
        cur.execute("INSERT INTO custom_transactions (description, amount, date) VALUES (%s, %s, %s)",
                    (req.get("description"), req.get("amount"), req.get("date")))
    return {"status": "success"}

@api.put("/admin/leadership/transactions/{tid}")
def update_custom_transaction(tid: int, req: dict, request: Request):
    user = get_user_from_request(request)
    if not user or not user.get("is_admin"): raise HTTPException(403)
    with DB() as cur:
        cur.execute("""
            UPDATE custom_transactions 
            SET description = COALESCE(%s, description), 
                amount = COALESCE(%s, amount),
                date = COALESCE(%s, date)
            WHERE id = %s
        """, (req.get("description"), req.get("amount"), req.get("date"), tid))
    return {"status": "success"}

@api.delete("/admin/leadership/transactions/{tid}")
def delete_custom_transaction(tid: int, request: Request):
    user = get_user_from_request(request)
    if not user or not user.get("is_admin"): raise HTTPException(403)
    with DB() as cur:
        cur.execute("DELETE FROM custom_transactions WHERE id = %s", (tid,))
    return {"status": "success"}

@api.get("/admin/leadership/campaigns")
def get_leadership_campaigns(request: Request):
    user = get_user_from_request(request)
    if not user or not user.get("is_admin"): raise HTTPException(403)
    with DB() as cur:
        cur.execute("SELECT * FROM campaigns ORDER BY created_at DESC")
        camps = cur.fetchall()
        for c in camps:
            sd = c["start_date"]
            ed = c.get("end_date") or '2099-01-01'
            cur.execute("SELECT COUNT(*) as rc FROM users WHERE created_at BETWEEN %s AND %s", (sd, ed))
            c["registrations"] = cur.fetchone()["rc"]
            cur.execute("SELECT COUNT(*) as mc FROM matches WHERE created_at BETWEEN %s AND %s", (sd, ed))
            c["matches_played"] = cur.fetchone()["mc"]
            cur.execute("SELECT COUNT(*) as pc FROM page_views WHERE created_at BETWEEN %s AND %s", (sd, ed))
            c["page_views"] = cur.fetchone()["pc"]
        return camps

@api.post("/admin/leadership/campaigns")
def create_leadership_campaign(req: dict, request: Request):
    user = get_user_from_request(request)
    if not user or not user.get("is_admin"): raise HTTPException(403)
    with DB() as cur:
        cur.execute("INSERT INTO campaigns (title, description, start_date, end_date, cost) VALUES (%s, %s, %s, %s, %s) RETURNING id",
                    (req.get("title"), req.get("description"), req.get("start_date"), req.get("end_date"), req.get("cost", 0)))
    return {"status": "success"}

@api.put("/admin/leadership/campaigns/{cid}")
def update_leadership_campaign(cid: int, req: dict, request: Request):
    user = get_user_from_request(request)
    if not user or not user.get("is_admin"): raise HTTPException(403)
    with DB() as cur:
        cur.execute("""
            UPDATE campaigns 
            SET title = COALESCE(%s, title), 
                description = COALESCE(%s, description), 
                start_date = COALESCE(%s, start_date), 
                end_date = COALESCE(%s, end_date),
                cost = COALESCE(%s, cost)
            WHERE id = %s
        """, (req.get("title"), req.get("description"), req.get("start_date"), req.get("end_date"), req.get("cost"), cid))
    return {"status": "success"}

@api.delete("/admin/leadership/campaigns/{cid}")
def delete_leadership_campaign(cid: int, request: Request):
    user = get_user_from_request(request)
    if not user or not user.get("is_admin"): raise HTTPException(403)
    with DB() as cur:
        cur.execute("DELETE FROM campaigns WHERE id = %s", (cid,))
    return {"status": "success"}

@api.get("/admin/leadership/suggestions")
def get_leadership_suggestions(request: Request):
    user = get_user_from_request(request)
    if not user or not user.get("is_admin"): raise HTTPException(403)
    with DB() as cur:
        cur.execute("SELECT * FROM suggestions ORDER BY created_at DESC")
        return cur.fetchall()

@api.post("/admin/leadership/suggestions")
def create_leadership_suggestion(req: dict, request: Request):
    user = get_user_from_request(request)
    if not user: raise HTTPException(403)
    with DB() as cur:
        cur.execute("INSERT INTO suggestions (user_email, suggestion_type, content) VALUES (%s, %s, %s)",
                    (user["email"], req.get("type", "Suggestion"), req.get("content")))
    return {"status": "success"}

@api.put("/admin/leadership/suggestions/{sid}")
def update_leadership_suggestion(sid: int, req: dict, request: Request):
    user = get_user_from_request(request)
    if not user or not user.get("is_admin"): raise HTTPException(403)
    with DB() as cur:
        cur.execute("""
            UPDATE suggestions 
            SET content = COALESCE(%s, content), 
                suggestion_type = COALESCE(%s, suggestion_type)
            WHERE id = %s
        """, (req.get("content"), req.get("suggestion_type"), sid))
    return {"status": "success"}

@api.delete("/admin/leadership/suggestions/{sid}")
def delete_leadership_suggestion(sid: int, request: Request):
    user = get_user_from_request(request)
    if not user or not user.get("is_admin"): raise HTTPException(403)
    with DB() as cur:
        cur.execute("DELETE FROM suggestions WHERE id = %s", (sid,))
    return {"status": "success"}

@api.post("/admin/leadership/suggestions/{sid}/vote")
def vote_leadership_suggestion(sid: int, req: dict, request: Request):
    user = get_user_from_request(request)
    if not user or not user.get("is_admin"): raise HTTPException(403)
    new_status = req.get("status")
    with DB() as cur:
        if new_status:
            cur.execute("UPDATE suggestions SET status=%s WHERE id=%s", (new_status, sid))
        else:
            cur.execute("UPDATE suggestions SET upvotes = upvotes + 1 WHERE id=%s", (sid,))
    return {"status": "success"}

# --- Upcoming Cards (Set 2) API ---

@api.get("/upcoming-cards")
def get_upcoming_cards(request: Request):
    user = get_user_from_request(request)
    email = user["email"] if user else None
    with DB() as cur:
        # Fetch all cards from cards2 along with total score and the user's vote
        query = """
            SELECT c.*, 
                   COALESCE(SUM(v.vote), 0) as vote_score,
                   (SELECT vote FROM cards2_votes WHERE card_id = c.id AND user_email = %s) as user_vote
            FROM cards2 c
            LEFT JOIN cards2_votes v ON c.id = v.card_id
            GROUP BY c.id
            ORDER BY c.collector_number ASC
        """
        cur.execute(query, (email,))
        return cur.fetchall()

@api.put("/auth/me/faction")
def update_faction(req: dict, request: Request):
    user = get_user_from_request(request)
    if not user: raise HTTPException(401)
    new_faction = req.get("faction")
    if not new_faction: raise HTTPException(400, "Missing faction")
    with DB() as cur:
        cur.execute("UPDATE users SET faction = %s WHERE email = %s", (new_faction, user["email"]))
    return {"status": "success", "faction": new_faction}

@api.post("/upcoming-cards/{card_id}/vote")
def vote_upcoming_card(card_id: str, req: dict, request: Request):
    user = get_user_from_request(request)
    if not user: raise HTTPException(401)
    vote_val = req.get("vote")
    if vote_val not in (1, -1): raise HTTPException(400)
    
    with DB() as cur:
        # Upsert the vote
        cur.execute("""
            INSERT INTO cards2_votes (card_id, user_email, vote)
            VALUES (%s, %s, %s)
            ON CONFLICT (card_id, user_email) 
            DO UPDATE SET vote = EXCLUDED.vote
        """, (card_id, user["email"], vote_val))
    return {"status": "success"}

import play as _play
PLAY.update({
    "DB": DB, "DBTx": DBTx, "load_cards": load_cards, "redact_state": redact_state,
    "get_rank_tier": get_rank_tier, "JWT_SECRET": JWT_SECRET,
    "run_migrations": run_startup_migrations,
})
_play.register(api, app, PLAY)  # mutates PLAY with ident/commit_state/etc.

import tournaments as _tournaments
_tournaments.register(api, {
    "DB": DB,
    "DBTx": DBTx,
    "load_cards": load_cards,
    "get_user_from_request": get_user_from_request,
})

import telemetry as _telemetry
_telemetry.register(api, {
    "DB": DB,
    "get_user_from_request": get_user_from_request,
})

app.include_router(api)
app.add_middleware(
    CORSMiddleware,
    allow_origins=os.environ.get("CORS_ORIGINS", "*").split(","),
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("shutdown")
def _shutdown():
    if DB_POOL:
        DB_POOL.closeall()

