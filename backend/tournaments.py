import base64
import json
import logging
import math
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

logger = logging.getLogger("glimmerfall.tournaments")

COPY_MAX = 3
DECK_MIN = 30
DECK_MAX = 40
STRICT_DECK_SIZE = 40

VALID_FORMATS = ("swiss", "single_elimination")
VALID_STATUSES = ("open", "active", "completed")

_FALLBACK_CARDS_CACHE: Optional[List[Dict[str, Any]]] = None


def load_fallback_cards() -> List[Dict[str, Any]]:
    """Load the canonical 322-card catalog from disk when DB is unavailable."""
    global _FALLBACK_CARDS_CACHE
    if _FALLBACK_CARDS_CACHE is not None:
        return [dict(c) for c in _FALLBACK_CARDS_CACHE]

    json_path = Path(__file__).resolve().parents[1] / "card_engine" / "designer_cards_322.json"
    if not json_path.exists():
        return []
    try:
        with json_path.open("r", encoding="utf-8") as fh:
            data = json.load(fh)
        if isinstance(data, list):
            _FALLBACK_CARDS_CACHE = data
            return [dict(c) for c in data]
    except Exception as exc:
        logger.warning("Failed to load fallback card catalog: %s", exc)
    return []


def _b64_encode(text: str) -> str:
    return base64.b64encode(text.encode("utf-8")).decode("ascii")


def _b64_decode(raw: str) -> str:
    cleaned = raw.strip()
    if not cleaned:
        raise ValueError("Empty base64 payload")
    # Support both standard and URL-safe base64, padding if stripped
    cleaned = cleaned.replace("-", "+").replace("_", "/")
    pad = len(cleaned) % 4
    if pad:
        cleaned += "=" * (4 - pad)
    return base64.b64decode(cleaned.encode("ascii"), validate=True).decode("utf-8")


def build_card_indexes(
    catalog_cards: List[Dict[str, Any]],
) -> Tuple[Dict[str, Dict[str, Any]], Dict[str, Dict[str, Any]], Dict[str, Dict[str, Any]]]:
    by_id: Dict[str, Dict[str, Any]] = {}
    by_collector: Dict[str, Dict[str, Any]] = {}
    by_name: Dict[str, Dict[str, Any]] = {}

    for c in catalog_cards:
        if not isinstance(c, dict):
            continue
        cid = c.get("id")
        if cid is not None:
            by_id[str(cid).strip()] = c
        cn = c.get("collector_number")
        if cn is not None and str(cn).strip() != "":
            by_collector[str(cn).strip()] = c
        name = c.get("name")
        if name:
            by_name[str(name).strip().lower()] = c

    return by_id, by_collector, by_name


def _resolve_card(
    ref: Any,
    by_id: Dict[str, Dict[str, Any]],
    by_collector: Dict[str, Dict[str, Any]],
    by_name: Dict[str, Dict[str, Any]],
) -> Optional[Dict[str, Any]]:
    if ref is None:
        return None
    key = str(ref).strip()
    if not key:
        return None
    return by_id.get(key) or by_collector.get(key) or by_name.get(key.lower())


def encode_deck_code(entries: List[Dict[str, Any]], portable: bool = True) -> str:
    """
    Encode deck entries into a deterministic deck code.
    - portable=True emits 'GF1:<base64>' using collector_number (fallback to id).
    - portable=False emits legacy DeckEditor raw base64 'id:count,...'.
    """
    aggregated: Dict[str, Tuple[Any, int]] = {}
    for entry in entries:
        card = entry.get("card") if isinstance(entry.get("card"), dict) else entry
        count = int(entry.get("count") or 1)
        if count <= 0:
            continue
        if portable:
            ref = card.get("collector_number")
            if ref is None or str(ref).strip() == "":
                ref = card.get("id") or card.get("card_id") or card.get("name") or card.get("card_name")
        else:
            ref = card.get("id") or card.get("card_id") or card.get("collector_number") or card.get("name")
        if ref is None:
            continue
        ref_str = str(ref).strip()
        if not ref_str:
            continue
        sort_key = (0, int(ref_str)) if ref_str.isdigit() else (1, ref_str)
        prev = aggregated.get(ref_str)
        aggregated[ref_str] = (sort_key, min(COPY_MAX, (prev[1] if prev else 0) + count))

    if not aggregated:
        return ""

    ordered = sorted(aggregated.items(), key=lambda kv: kv[1][0])
    payload = ",".join(f"{ref}:{cnt}" for ref, (_, cnt) in ordered)
    encoded = _b64_encode(payload)
    return f"GF1:{encoded}" if portable else encoded


def _summarize_entries(
    merged: Dict[str, Dict[str, Any]],
    errors: List[str],
    strict_size: bool = False,
) -> Dict[str, Any]:
    resolved_list: List[Dict[str, Any]] = []
    faction_breakdown: Dict[str, int] = {}
    type_breakdown: Dict[str, int] = {}
    total_cards = 0

    for item in merged.values():
        card = item["card"]
        count = item["count"]
        total_cards += count
        faction = card.get("faction") or "Neutral"
        ctype = card.get("card_type") or "Other"
        faction_breakdown[faction] = faction_breakdown.get(faction, 0) + count
        type_breakdown[ctype] = type_breakdown.get(ctype, 0) + count
        resolved_list.append({
            "id": card.get("id"),
            "name": card.get("name"),
            "collector_number": card.get("collector_number"),
            "faction": card.get("faction"),
            "card_type": card.get("card_type"),
            "cost": card.get("cost"),
            "power": card.get("power"),
            "health": card.get("health"),
            "rarity": card.get("rarity"),
            "image_url": card.get("image_url"),
            "count": count,
        })

    resolved_list.sort(
        key=lambda c: (
            int(c["collector_number"]) if c.get("collector_number") is not None and str(c["collector_number"]).isdigit() else 99999,
            str(c.get("name") or ""),
        )
    )

    if total_cards == 0:
        if not errors:
            errors.append("Deck contains no valid cards.")
    elif strict_size:
        if total_cards != STRICT_DECK_SIZE:
            errors.append(f"Tournament deck must contain exactly {STRICT_DECK_SIZE} cards (got {total_cards}).")
    else:
        if total_cards < DECK_MIN:
            errors.append(f"Deck must contain at least {DECK_MIN} cards (got {total_cards}).")
        elif total_cards > DECK_MAX:
            errors.append(f"Deck cannot exceed {DECK_MAX} cards (got {total_cards}).")

    primary_faction = None
    if faction_breakdown:
        primary_faction = max(faction_breakdown.items(), key=lambda kv: (kv[1], kv[0]))[0]

    normalized_code = encode_deck_code(resolved_list, portable=True) if resolved_list else ""
    legacy_code = encode_deck_code(resolved_list, portable=False) if resolved_list else ""

    return {
        "valid": len(errors) == 0 and total_cards > 0,
        "total_cards": total_cards,
        "cards": resolved_list,
        "deck_code": normalized_code,
        "legacy_code": legacy_code,
        "faction_breakdown": faction_breakdown,
        "type_breakdown": type_breakdown,
        "primary_faction": primary_faction,
        "errors": errors,
    }


def decode_deck_code(
    code: str,
    catalog_cards: List[Dict[str, Any]],
    strict_size: bool = False,
) -> Dict[str, Any]:
    """
    Decode either portable 'GF1:<base64>' or legacy DeckEditor raw base64 ('id:count,...').
    Resolves cards by id, collector_number, or case-insensitive name.
    """
    errors: List[str] = []
    raw = (code or "").strip()
    if not raw:
        return _summarize_entries({}, ["Deck code cannot be empty."], strict_size=strict_size)

    # Allow pasting a full share URL containing ?code=...
    if "code=" in raw:
        from urllib.parse import parse_qs, urlparse

        parsed = urlparse(raw)
        qs = parse_qs(parsed.query)
        if qs.get("code"):
            raw = qs["code"][0].strip()

    body = raw[4:].strip() if raw.upper().startswith("GF1:") else raw

    try:
        decoded_payload = _b64_decode(body)
    except Exception:
        return _summarize_entries({}, ["Invalid deck code format (could not decode Base64 payload)."], strict_size=strict_size)

    by_id, by_collector, by_name = build_card_indexes(catalog_cards)
    merged: Dict[str, Dict[str, Any]] = {}

    parts = [p.strip() for p in decoded_payload.split(",") if p.strip()]
    if not parts:
        return _summarize_entries({}, ["Deck code contains no card entries."], strict_size=strict_size)

    for part in parts:
        if ":" not in part:
            errors.append(f"Malformed card entry '{part}'.")
            continue
        ref, cnt_str = part.rsplit(":", 1)
        ref = ref.strip()
        try:
            cnt = int(cnt_str.strip())
        except ValueError:
            errors.append(f"Invalid copy count for '{ref}'.")
            continue
        if cnt <= 0:
            errors.append(f"Copy count must be at least 1 for '{ref}'.")
            continue

        card = _resolve_card(ref, by_id, by_collector, by_name)
        if not card:
            errors.append(f"Unknown card reference '{ref}'.")
            continue

        cid = str(card.get("id") or card.get("name"))
        prev_cnt = merged[cid]["count"] if cid in merged else 0
        combined = prev_cnt + cnt
        if combined > COPY_MAX:
            errors.append(f"Card '{card.get('name')}' exceeds maximum {COPY_MAX} copies (got {combined}).")
            combined = COPY_MAX
        merged[cid] = {"card": card, "count": combined}

    return _summarize_entries(merged, errors, strict_size=strict_size)


def validate_deck_submission(
    catalog_cards: List[Dict[str, Any]],
    deck_code: Optional[str] = None,
    deck_cards: Optional[List[Any]] = None,
    strict_size: bool = False,
) -> Dict[str, Any]:
    """Validate a tournament deck submitted via deck_code and/or deck_cards."""
    if deck_code and str(deck_code).strip():
        return decode_deck_code(str(deck_code), catalog_cards, strict_size=strict_size)

    if not deck_cards or not isinstance(deck_cards, list):
        return _summarize_entries({}, ["Provide a valid deck_code or deck_cards list."], strict_size=strict_size)

    by_id, by_collector, by_name = build_card_indexes(catalog_cards)
    merged: Dict[str, Dict[str, Any]] = {}
    errors: List[str] = []

    for item in deck_cards:
        if isinstance(item, str):
            ref = item
            cnt = 1
        elif isinstance(item, dict):
            src = item.get("card") if isinstance(item.get("card"), dict) else item
            ref = (
                src.get("id")
                or src.get("card_id")
                or src.get("collector_number")
                or src.get("card_name")
                or src.get("name")
            )
            try:
                cnt = int(item.get("count") or 1)
            except (TypeError, ValueError):
                errors.append(f"Invalid copy count for '{ref}'.")
                continue
        else:
            errors.append("Invalid card entry in deck_cards.")
            continue

        if cnt <= 0:
            errors.append(f"Copy count must be positive for '{ref}'.")
            continue

        card = _resolve_card(ref, by_id, by_collector, by_name)
        if not card:
            errors.append(f"Unknown card '{ref}'.")
            continue

        cid = str(card.get("id") or card.get("name"))
        prev_cnt = merged[cid]["count"] if cid in merged else 0
        combined = prev_cnt + cnt
        if combined > COPY_MAX:
            errors.append(f"Card '{card.get('name')}' exceeds maximum {COPY_MAX} copies (got {combined}).")
            combined = COPY_MAX
        merged[cid] = {"card": card, "count": combined}

    return _summarize_entries(merged, errors, strict_size=strict_size)


def max_rounds_for_tournament(num_players: int, format_type: str = "swiss") -> int:
    if num_players <= 1:
        return 1
    if format_type == "single_elimination":
        return max(1, int(math.ceil(math.log2(num_players))))
    # Swiss: ceil(log2(N)) capped at N - 1
    return max(1, min(num_players - 1, int(math.ceil(math.log2(num_players)))))


def calculate_standings(
    participants: List[Dict[str, Any]],
    matches: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    """
    Compute tournament standings from participant records and matches.
    Points: Win = 3, Draw = 1, Loss = 0, Bye = 3 (1 win).
    Tiebreaker: Opponent Match Win % (OMW%).
    """
    stats: Dict[int, Dict[str, Any]] = {}
    opponents: Dict[int, List[int]] = {}

    for p in participants:
        pid = int(p["id"])
        stats[pid] = {
            "participant_id": pid,
            "player_name": p.get("player_name", "Player"),
            "deck_name": p.get("deck_name", "Untitled"),
            "deck_code": p.get("deck_code", ""),
            "primary_faction": p.get("primary_faction"),
            "seed": int(p.get("seed") or 0),
            "dropped": bool(p.get("dropped", False)),
            "wins": 0,
            "losses": 0,
            "draws": 0,
            "points": 0,
            "matches_played": 0,
            "omw_pct": 0.0,
        }
        opponents[pid] = []

    for m in matches:
        status = m.get("status")
        if status not in ("completed", "bye"):
            continue
        p1 = m.get("player1_id")
        p2 = m.get("player2_id")
        winner = m.get("winner_id")

        if status == "bye":
            if p1 is not None and int(p1) in stats:
                pid1 = int(p1)
                stats[pid1]["wins"] += 1
                stats[pid1]["points"] += 3
                stats[pid1]["matches_played"] += 1
            continue

        if p1 is None or p2 is None:
            continue
        pid1, pid2 = int(p1), int(p2)
        if pid1 not in stats or pid2 not in stats:
            continue

        opponents[pid1].append(pid2)
        opponents[pid2].append(pid1)
        stats[pid1]["matches_played"] += 1
        stats[pid2]["matches_played"] += 1

        if winner is None:
            stats[pid1]["draws"] += 1
            stats[pid2]["draws"] += 1
            stats[pid1]["points"] += 1
            stats[pid2]["points"] += 1
        elif int(winner) == pid1:
            stats[pid1]["wins"] += 1
            stats[pid1]["points"] += 3
            stats[pid2]["losses"] += 1
        elif int(winner) == pid2:
            stats[pid2]["wins"] += 1
            stats[pid2]["points"] += 3
            stats[pid1]["losses"] += 1

    def _mwp(pid: int) -> float:
        s = stats[pid]
        if s["matches_played"] == 0:
            return 0.33
        return max(0.33, s["points"] / (3.0 * s["matches_played"]))

    for pid, s in stats.items():
        opps = opponents.get(pid, [])
        if opps:
            s["omw_pct"] = round((sum(_mwp(oid) for oid in opps) / len(opps)) * 100.0, 1)
        else:
            s["omw_pct"] = 0.0

    ordered = sorted(
        stats.values(),
        key=lambda s: (-s["points"], -s["wins"], -s["omw_pct"], s["seed"], s["participant_id"]),
    )
    for idx, row in enumerate(ordered, start=1):
        row["rank"] = idx
    return ordered


def generate_pairings(
    participants: List[Dict[str, Any]],
    existing_matches: List[Dict[str, Any]],
    format_type: str = "swiss",
    round_number: int = 1,
) -> List[Dict[str, Any]]:
    """
    Generate pairings for the given round_number without DB dependencies.
    Returns list of match dicts: {round_number, match_index, player1_id, player2_id, winner_id, status}.
    """
    active = [p for p in participants if not p.get("dropped")]
    if len(active) < 2:
        return []

    if format_type == "single_elimination":
        if round_number == 1:
            ordered = sorted(active, key=lambda p: (int(p.get("seed") or 0), int(p["id"])))
            ids = [int(p["id"]) for p in ordered]
        else:
            prev = [
                m for m in existing_matches
                if int(m.get("round_number") or 0) == round_number - 1
            ]
            prev.sort(key=lambda m: int(m.get("match_index") or 0))
            ids = []
            for m in prev:
                w = m.get("winner_id")
                if w is not None:
                    ids.append(int(w))
            if len(ids) < 2:
                return []

        pairings: List[Dict[str, Any]] = []
        match_idx = 1
        i = 0
        while i < len(ids):
            if i + 1 < len(ids):
                pairings.append({
                    "round_number": round_number,
                    "match_index": match_idx,
                    "player1_id": ids[i],
                    "player2_id": ids[i + 1],
                    "winner_id": None,
                    "score_text": "",
                    "status": "pending",
                })
                i += 2
            else:
                pairings.append({
                    "round_number": round_number,
                    "match_index": match_idx,
                    "player1_id": ids[i],
                    "player2_id": None,
                    "winner_id": ids[i],
                    "score_text": "BYE",
                    "status": "bye",
                })
                i += 1
            match_idx += 1
        return pairings

    # Swiss pairing
    standings = calculate_standings(active, existing_matches)
    ordered_ids = [int(s["participant_id"]) for s in standings]

    played_against: Dict[int, set] = {pid: set() for pid in ordered_ids}
    bye_recipients: set = set()
    for m in existing_matches:
        p1, p2 = m.get("player1_id"), m.get("player2_id")
        if m.get("status") == "bye" and p1 is not None:
            bye_recipients.add(int(p1))
        elif p1 is not None and p2 is not None:
            pid1, pid2 = int(p1), int(p2)
            if pid1 in played_against:
                played_against[pid1].add(pid2)
            if pid2 in played_against:
                played_against[pid2].add(pid1)

    pairings = []
    pool = list(ordered_ids)
    bye_player: Optional[int] = None

    if len(pool) % 2 == 1:
        # Lowest-ranked player who hasn't had a bye yet
        for pid in reversed(pool):
            if pid not in bye_recipients:
                bye_player = pid
                break
        if bye_player is None:
            bye_player = pool[-1]
        pool.remove(bye_player)

    used = set()
    match_idx = 1
    for i, p1 in enumerate(pool):
        if p1 in used:
            continue
        opponent = None
        for p2 in pool[i + 1:]:
            if p2 not in used and p2 not in played_against.get(p1, set()):
                opponent = p2
                break
        if opponent is None:
            for p2 in pool[i + 1:]:
                if p2 not in used:
                    opponent = p2
                    break
        if opponent is not None:
            used.add(p1)
            used.add(opponent)
            pairings.append({
                "round_number": round_number,
                "match_index": match_idx,
                "player1_id": p1,
                "player2_id": opponent,
                "winner_id": None,
                "score_text": "",
                "status": "pending",
            })
            match_idx += 1

    if bye_player is not None:
        pairings.append({
            "round_number": round_number,
            "match_index": match_idx,
            "player1_id": bye_player,
            "player2_id": None,
            "winner_id": bye_player,
            "score_text": "BYE",
            "status": "bye",
        })

    return pairings


# ---------------- DB Schema Migration ----------------

def ensure_tournament_tables(cur) -> None:
    """Idempotently create tournament hub tables inside run_startup_migrations()."""
    cur.execute("""
        CREATE TABLE IF NOT EXISTS tournaments (
            id SERIAL PRIMARY KEY,
            title TEXT NOT NULL,
            format TEXT NOT NULL DEFAULT 'swiss',
            status TEXT NOT NULL DEFAULT 'open',
            max_players INTEGER NOT NULL DEFAULT 16,
            entry_fee_glimmer INTEGER NOT NULL DEFAULT 0,
            prize_pool_glimmer INTEGER NOT NULL DEFAULT 0,
            organizer_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
            organizer_name TEXT NOT NULL DEFAULT 'Community Organizer',
            description TEXT NOT NULL DEFAULT '',
            rules_summary TEXT NOT NULL DEFAULT 'Standard 40-card constructed (max 3 copies per card)',
            current_round INTEGER NOT NULL DEFAULT 0,
            total_rounds INTEGER NOT NULL DEFAULT 3,
            starts_at TIMESTAMPTZ,
            created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
        );
    """)
    cur.execute("ALTER TABLE tournaments ADD COLUMN IF NOT EXISTS organizer_name TEXT NOT NULL DEFAULT 'Community Organizer';")
    cur.execute("ALTER TABLE tournaments ADD COLUMN IF NOT EXISTS current_round INTEGER NOT NULL DEFAULT 0;")
    cur.execute("ALTER TABLE tournaments ADD COLUMN IF NOT EXISTS total_rounds INTEGER NOT NULL DEFAULT 3;")

    cur.execute("""
        CREATE TABLE IF NOT EXISTS tournament_participants (
            id SERIAL PRIMARY KEY,
            tournament_id INTEGER NOT NULL REFERENCES tournaments(id) ON DELETE CASCADE,
            user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
            player_name TEXT NOT NULL,
            deck_name TEXT NOT NULL,
            deck_code TEXT NOT NULL,
            deck_cards_json JSONB NOT NULL DEFAULT '[]'::jsonb,
            primary_faction TEXT,
            seed INTEGER NOT NULL DEFAULT 0,
            wins INTEGER NOT NULL DEFAULT 0,
            losses INTEGER NOT NULL DEFAULT 0,
            draws INTEGER NOT NULL DEFAULT 0,
            points INTEGER NOT NULL DEFAULT 0,
            dropped BOOLEAN NOT NULL DEFAULT FALSE,
            joined_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
        );
    """)
    cur.execute("ALTER TABLE tournament_participants ADD COLUMN IF NOT EXISTS primary_faction TEXT;")

    cur.execute("""
        CREATE TABLE IF NOT EXISTS tournament_matches (
            id SERIAL PRIMARY KEY,
            tournament_id INTEGER NOT NULL REFERENCES tournaments(id) ON DELETE CASCADE,
            round_number INTEGER NOT NULL,
            match_index INTEGER NOT NULL,
            player1_id INTEGER REFERENCES tournament_participants(id) ON DELETE SET NULL,
            player2_id INTEGER REFERENCES tournament_participants(id) ON DELETE SET NULL,
            winner_id INTEGER REFERENCES tournament_participants(id) ON DELETE SET NULL,
            score_text TEXT NOT NULL DEFAULT '',
            status TEXT NOT NULL DEFAULT 'pending',
            reported_at TIMESTAMPTZ
        );
    """)


# ---------------- Pydantic Request Models ----------------

class TournamentCreateReq(BaseModel):
    title: str = Field(..., min_length=2, max_length=120)
    format: str = "swiss"
    max_players: int = Field(default=16, ge=2, le=128)
    entry_fee_glimmer: int = Field(default=0, ge=0, le=100000)
    prize_pool_glimmer: int = Field(default=0, ge=0, le=1000000)
    organizer_name: Optional[str] = Field(default=None, max_length=60)
    description: str = Field(default="", max_length=1000)
    rules_summary: str = Field(
        default="Standard 40-card constructed (max 3 copies per card)",
        max_length=500,
    )
    starts_at: Optional[str] = None


class TournamentRegisterReq(BaseModel):
    player_name: Optional[str] = Field(default=None, max_length=60)
    deck_name: str = Field(default="Tournament Deck", min_length=1, max_length=80)
    deck_code: Optional[str] = None
    deck_cards: Optional[List[Any]] = None
    strict_size: bool = False


class MatchReportReq(BaseModel):
    winner_id: Optional[int] = None
    is_draw: bool = False
    score_text: str = Field(default="", max_length=40)


class ValidateDeckReq(BaseModel):
    deck_code: Optional[str] = None
    deck_cards: Optional[List[Any]] = None
    strict_size: bool = False


# ---------------- Router Registration ----------------

def register(api: APIRouter, deps: dict) -> None:
    """Attach /api/tournaments endpoints to api BEFORE app.include_router(api)."""
    DB = deps["DB"]
    DBTx = deps["DBTx"]
    load_cards_fn = deps["load_cards"]
    get_user_from_request = deps["get_user_from_request"]

    def _catalog() -> List[Dict[str, Any]]:
        cards = []
        try:
            cards = load_cards_fn() or []
        except Exception:
            cards = []
        if not cards:
            cards = load_fallback_cards()
        return cards

    def _actor(request: Request, explicit_name: Optional[str] = None) -> Dict[str, Any]:
        user = get_user_from_request(request)
        if user:
            uid = user.get("id")
            uname = (
                (explicit_name or "").strip()
                or user.get("nickname")
                or user.get("guest")
                or "Summoner"
            )
            return {
                "user_id": int(uid) if uid is not None else None,
                "name": uname,
                "is_admin": bool(user.get("is_admin")),
                "authenticated": True,
            }
        cleaned = (explicit_name or "").strip()
        return {
            "user_id": None,
            "name": cleaned,
            "is_admin": False,
            "authenticated": False,
        }

    def _serialize_dt(val: Any) -> Any:
        if hasattr(val, "isoformat"):
            return val.isoformat()
        return val

    def _load_tournament_detail(cur, tournament_id: int) -> Dict[str, Any]:
        cur.execute("SELECT * FROM tournaments WHERE id=%s", (tournament_id,))
        t_row = cur.fetchone()
        if not t_row:
            raise HTTPException(404, "Tournament not found.")
        t = dict(t_row)
        t["starts_at"] = _serialize_dt(t.get("starts_at"))
        t["created_at"] = _serialize_dt(t.get("created_at"))

        cur.execute(
            "SELECT * FROM tournament_participants WHERE tournament_id=%s ORDER BY seed ASC, id ASC",
            (tournament_id,),
        )
        participants = []
        p_map: Dict[int, Dict[str, Any]] = {}
        for r in cur.fetchall():
            item = dict(r)
            raw_cards = item.get("deck_cards_json")
            if isinstance(raw_cards, str):
                try:
                    raw_cards = json.loads(raw_cards)
                except Exception:
                    raw_cards = []
            item["deck_cards"] = raw_cards if isinstance(raw_cards, list) else []
            item["card_count"] = sum(int(c.get("count") or 1) for c in item["deck_cards"] if isinstance(c, dict))
            item["joined_at"] = _serialize_dt(item.get("joined_at"))
            participants.append(item)
            p_map[int(item["id"])] = item

        cur.execute(
            "SELECT * FROM tournament_matches WHERE tournament_id=%s ORDER BY round_number ASC, match_index ASC, id ASC",
            (tournament_id,),
        )
        matches = []
        for r in cur.fetchall():
            m = dict(r)
            p1 = p_map.get(m.get("player1_id")) if m.get("player1_id") is not None else None
            p2 = p_map.get(m.get("player2_id")) if m.get("player2_id") is not None else None
            w = p_map.get(m.get("winner_id")) if m.get("winner_id") is not None else None
            m["player1_name"] = p1["player_name"] if p1 else None
            m["player2_name"] = p2["player_name"] if p2 else ("BYE" if m.get("status") == "bye" else None)
            m["winner_name"] = w["player_name"] if w else None
            m["reported_at"] = _serialize_dt(m.get("reported_at"))
            matches.append(m)

        standings = calculate_standings(participants, matches)
        t["participant_count"] = len(participants)
        t["participants"] = participants
        t["matches"] = matches
        t["standings"] = standings
        return t

    def _sync_participant_records(cur, tournament_id: int) -> List[Dict[str, Any]]:
        cur.execute(
            "SELECT * FROM tournament_participants WHERE tournament_id=%s ORDER BY seed ASC, id ASC",
            (tournament_id,),
        )
        participants = [dict(r) for r in cur.fetchall()]
        cur.execute(
            "SELECT * FROM tournament_matches WHERE tournament_id=%s ORDER BY round_number ASC, match_index ASC, id ASC",
            (tournament_id,),
        )
        matches = [dict(r) for r in cur.fetchall()]
        standings = calculate_standings(participants, matches)
        for s in standings:
            cur.execute(
                """
                UPDATE tournament_participants
                SET wins=%s, losses=%s, draws=%s, points=%s
                WHERE id=%s AND tournament_id=%s
                """,
                (s["wins"], s["losses"], s["draws"], s["points"], s["participant_id"], tournament_id),
            )
        return standings

    def _insert_pairings(cur, tournament_id: int, pairings: List[Dict[str, Any]]) -> None:
        for m in pairings:
            cur.execute(
                """
                INSERT INTO tournament_matches
                    (tournament_id, round_number, match_index, player1_id, player2_id, winner_id, score_text, status)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    tournament_id,
                    m["round_number"],
                    m["match_index"],
                    m["player1_id"],
                    m["player2_id"],
                    m["winner_id"],
                    m["score_text"],
                    m["status"],
                ),
            )

    @api.post("/tournaments/validate-deck")
    def validate_deck(req: ValidateDeckReq):
        catalog = _catalog()
        return validate_deck_submission(
            catalog,
            deck_code=req.deck_code,
            deck_cards=req.deck_cards,
            strict_size=req.strict_size,
        )

    @api.get("/tournaments")
    def list_tournaments(status: Optional[str] = None):
        if status and status not in VALID_STATUSES:
            raise HTTPException(400, f"Invalid status filter. Must be one of: {', '.join(VALID_STATUSES)}")
        with DB() as cur:
            if status:
                cur.execute(
                    """
                    SELECT t.*,
                           (SELECT COUNT(*) FROM tournament_participants tp WHERE tp.tournament_id = t.id) AS participant_count,
                           (SELECT COUNT(*) FROM tournament_matches tm WHERE tm.tournament_id = t.id) AS match_count
                    FROM tournaments t
                    WHERE t.status = %s
                    ORDER BY t.created_at DESC, t.id DESC
                    """,
                    (status,),
                )
            else:
                cur.execute(
                    """
                    SELECT t.*,
                           (SELECT COUNT(*) FROM tournament_participants tp WHERE tp.tournament_id = t.id) AS participant_count,
                           (SELECT COUNT(*) FROM tournament_matches tm WHERE tm.tournament_id = t.id) AS match_count
                    FROM tournaments t
                    ORDER BY t.created_at DESC, t.id DESC
                    """
                )
            rows = []
            for r in cur.fetchall():
                item = dict(r)
                item["starts_at"] = _serialize_dt(item.get("starts_at"))
                item["created_at"] = _serialize_dt(item.get("created_at"))
                item["participant_count"] = int(item.get("participant_count") or 0)
                item["match_count"] = int(item.get("match_count") or 0)
                rows.append(item)
            return rows

    @api.post("/tournaments")
    def create_tournament(req: TournamentCreateReq, request: Request):
        fmt = (req.format or "swiss").strip().lower()
        if fmt not in VALID_FORMATS:
            raise HTTPException(400, f"Invalid format '{fmt}'. Must be 'swiss' or 'single_elimination'.")

        actor = _actor(request, req.organizer_name)
        if not actor["authenticated"] and not actor["name"]:
            raise HTTPException(401, "Sign in, start a guest session, or provide an organizer_name to create a tournament.")

        organizer_name = actor["name"] or "Community Organizer"
        total_rounds = max_rounds_for_tournament(req.max_players, fmt)

        with DBTx() as cur:
            cur.execute(
                """
                INSERT INTO tournaments (
                    title, format, status, max_players, entry_fee_glimmer, prize_pool_glimmer,
                    organizer_id, organizer_name, description, rules_summary, current_round, total_rounds, starts_at
                )
                VALUES (%s, %s, 'open', %s, %s, %s, %s, %s, %s, %s, 0, %s, %s)
                RETURNING id
                """,
                (
                    req.title.strip(),
                    fmt,
                    req.max_players,
                    req.entry_fee_glimmer,
                    req.prize_pool_glimmer,
                    actor["user_id"],
                    organizer_name,
                    req.description.strip(),
                    req.rules_summary.strip(),
                    total_rounds,
                    req.starts_at,
                ),
            )
            tid = cur.fetchone()["id"]
            return _load_tournament_detail(cur, tid)

    @api.get("/tournaments/{tournament_id}")
    def get_tournament(tournament_id: int):
        with DB() as cur:
            return _load_tournament_detail(cur, tournament_id)

    @api.post("/tournaments/{tournament_id}/register")
    def register_participant(tournament_id: int, req: TournamentRegisterReq, request: Request):
        actor = _actor(request, req.player_name)
        player_name = actor["name"]
        if not player_name:
            raise HTTPException(400, "Player name is required to register (or sign in first).")

        catalog = _catalog()
        validation = validate_deck_submission(
            catalog,
            deck_code=req.deck_code,
            deck_cards=req.deck_cards,
            strict_size=req.strict_size,
        )
        if not validation["valid"]:
            raise HTTPException(400, detail={"message": "Invalid tournament deck.", "errors": validation["errors"]})

        with DBTx() as cur:
            cur.execute("SELECT * FROM tournaments WHERE id=%s", (tournament_id,))
            t = cur.fetchone()
            if not t:
                raise HTTPException(404, "Tournament not found.")
            if t["status"] != "open":
                raise HTTPException(400, "Registration is closed; this tournament has already started.")

            cur.execute(
                "SELECT id, user_id, player_name FROM tournament_participants WHERE tournament_id=%s",
                (tournament_id,),
            )
            existing = [dict(r) for r in cur.fetchall()]
            if len(existing) >= int(t["max_players"]):
                raise HTTPException(400, "Tournament is at full capacity.")

            for ex in existing:
                if actor["user_id"] is not None and ex.get("user_id") == actor["user_id"]:
                    raise HTTPException(409, "You are already registered in this tournament.")
                if str(ex.get("player_name") or "").strip().lower() == player_name.lower():
                    raise HTTPException(409, f"Player '{player_name}' is already registered in this tournament.")

            seed = len(existing) + 1
            cur.execute(
                """
                INSERT INTO tournament_participants (
                    tournament_id, user_id, player_name, deck_name, deck_code,
                    deck_cards_json, primary_faction, seed
                )
                VALUES (%s, %s, %s, %s, %s, %s::jsonb, %s, %s)
                RETURNING id
                """,
                (
                    tournament_id,
                    actor["user_id"],
                    player_name,
                    req.deck_name.strip(),
                    validation["deck_code"],
                    json.dumps(validation["cards"]),
                    validation["primary_faction"],
                    seed,
                ),
            )
            pid = cur.fetchone()["id"]
            detail = _load_tournament_detail(cur, tournament_id)
            detail["registered_participant_id"] = pid
            detail["validation"] = validation
            return detail

    @api.post("/tournaments/{tournament_id}/start")
    def start_tournament(tournament_id: int):
        with DBTx() as cur:
            cur.execute("SELECT * FROM tournaments WHERE id=%s", (tournament_id,))
            t = cur.fetchone()
            if not t:
                raise HTTPException(404, "Tournament not found.")
            if t["status"] != "open":
                raise HTTPException(400, "Tournament has already started or completed.")

            cur.execute(
                "SELECT * FROM tournament_participants WHERE tournament_id=%s AND dropped=FALSE ORDER BY seed ASC, id ASC",
                (tournament_id,),
            )
            participants = [dict(r) for r in cur.fetchall()]
            if len(participants) < 2:
                raise HTTPException(400, "At least 2 participants are required to start a tournament.")

            fmt = t.get("format") or "swiss"
            total_rounds = max_rounds_for_tournament(len(participants), fmt)
            pairings = generate_pairings(participants, [], format_type=fmt, round_number=1)
            _insert_pairings(cur, tournament_id, pairings)
            _sync_participant_records(cur, tournament_id)

            cur.execute(
                "UPDATE tournaments SET status='active', current_round=1, total_rounds=%s WHERE id=%s",
                (total_rounds, tournament_id),
            )
            return _load_tournament_detail(cur, tournament_id)

    @api.post("/tournaments/{tournament_id}/matches/{match_id}/report")
    def report_match(tournament_id: int, match_id: int, req: MatchReportReq):
        with DBTx() as cur:
            cur.execute("SELECT * FROM tournaments WHERE id=%s", (tournament_id,))
            t = cur.fetchone()
            if not t:
                raise HTTPException(404, "Tournament not found.")
            if t["status"] != "active":
                raise HTTPException(400, "Tournament is not currently active.")

            cur.execute(
                "SELECT * FROM tournament_matches WHERE id=%s AND tournament_id=%s",
                (match_id, tournament_id),
            )
            m = cur.fetchone()
            if not m:
                raise HTTPException(404, "Match not found in this tournament.")
            if m["status"] != "pending":
                raise HTTPException(400, "Match result has already been recorded.")

            fmt = t.get("format") or "swiss"
            p1, p2 = m.get("player1_id"), m.get("player2_id")

            if req.is_draw:
                if fmt == "single_elimination":
                    raise HTTPException(400, "Draws are not permitted in Single Elimination brackets.")
                winner_id = None
                score_text = req.score_text.strip() or "1-1"
            else:
                if req.winner_id is None or int(req.winner_id) not in (p1, p2):
                    raise HTTPException(400, "winner_id must match one of the two players in this match.")
                winner_id = int(req.winner_id)
                score_text = req.score_text.strip() or "2-0"

            cur.execute(
                """
                UPDATE tournament_matches
                SET winner_id=%s, score_text=%s, status='completed', reported_at=NOW()
                WHERE id=%s AND tournament_id=%s
                """,
                (winner_id, score_text, match_id, tournament_id),
            )

            _sync_participant_records(cur, tournament_id)

            cur_round = int(t.get("current_round") or 1)
            total_rounds = int(t.get("total_rounds") or 1)

            cur.execute(
                "SELECT COUNT(*) AS cnt FROM tournament_matches WHERE tournament_id=%s AND round_number=%s AND status='pending'",
                (tournament_id, cur_round),
            )
            pending_cnt = int(cur.fetchone()["cnt"])

            if pending_cnt == 0:
                if cur_round >= total_rounds:
                    cur.execute("UPDATE tournaments SET status='completed' WHERE id=%s", (tournament_id,))
                else:
                    cur.execute(
                        "SELECT * FROM tournament_participants WHERE tournament_id=%s AND dropped=FALSE ORDER BY seed ASC, id ASC",
                        (tournament_id,),
                    )
                    participants = [dict(r) for r in cur.fetchall()]
                    cur.execute(
                        "SELECT * FROM tournament_matches WHERE tournament_id=%s ORDER BY round_number ASC, match_index ASC, id ASC",
                        (tournament_id,),
                    )
                    all_matches = [dict(r) for r in cur.fetchall()]
                    next_round = cur_round + 1
                    next_pairings = generate_pairings(
                        participants,
                        all_matches,
                        format_type=fmt,
                        round_number=next_round,
                    )
                    if not next_pairings:
                        cur.execute("UPDATE tournaments SET status='completed' WHERE id=%s", (tournament_id,))
                    else:
                        _insert_pairings(cur, tournament_id, next_pairings)
                        _sync_participant_records(cur, tournament_id)
                        cur.execute(
                            "UPDATE tournaments SET current_round=%s WHERE id=%s",
                            (next_round, tournament_id),
                        )

            return _load_tournament_detail(cur, tournament_id)
