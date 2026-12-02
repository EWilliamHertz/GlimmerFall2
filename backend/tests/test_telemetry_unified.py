import json
import os
import sys
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Dict, List, Optional

import jwt
from fastapi import APIRouter, FastAPI
from fastapi.testclient import TestClient

os.environ.setdefault("DATABASE_URL", "")

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import telemetry as tm


def _make_token(secret: str, *, is_admin: bool = False, user_id: int = 1) -> str:
    return jwt.encode(
        {
            "id": user_id,
            "email": "admin@glimmerfalltcg.com" if is_admin else "player@glimmerfalltcg.com",
            "nickname": "AdminOne" if is_admin else "PlayerOne",
            "is_admin": is_admin,
        },
        secret,
        algorithm="HS256",
    )


class _SchemaAwareFakeCursor:
    """
    In-memory PostgreSQL-compatible fake cursor that enforces table & column presence
    via to_regclass / information_schema.columns and raises errors if missing tables
    or columns are queried directly (mimicking PostgreSQL UndefinedTable/UndefinedColumn).
    """

    def __init__(
        self,
        *,
        existing_tables: set,
        existing_columns: Dict[str, set],
        data: Optional[Dict[str, Any]] = None,
    ):
        self.existing_tables = set(existing_tables)
        self.existing_columns = {k: set(v) for k, v in existing_columns.items()}
        self.data = data or {}
        self.executed_queries: List[str] = []
        self._rows: List[Dict[str, Any]] = []

    def _require_table(self, table: str) -> None:
        if table not in self.existing_tables:
            raise RuntimeError(f'UndefinedTable: relation "{table}" does not exist')

    def _require_col(self, table: str, col: str) -> None:
        self._require_table(table)
        if col not in self.existing_columns.get(table, set()):
            raise RuntimeError(f'UndefinedColumn: column "{table}.{col}" does not exist')

    def execute(self, sql: str, params=None) -> None:
        q = " ".join(sql.split()).strip()
        params = tuple(params or ())
        self.executed_queries.append(q)
        self._rows = []

        if q.startswith("SELECT to_regclass(%s)"):
            raw_name = str(params[0])
            tbl = raw_name.split(".", 1)[-1]
            self._rows = [{"exists": tbl in self.existing_tables}]
            return

        if "FROM information_schema.columns" in q:
            tbl, col = str(params[0]), str(params[1])
            exists = tbl in self.existing_tables and col in self.existing_columns.get(tbl, set())
            self._rows = [{"exists": exists}]
            return

        # Users aggregate
        if "FROM users" in q and "GROUP BY" not in q and "JOIN users" not in q:
            self._require_table("users")
            users = self.data.get("users", [])
            if "is_verified" in q:
                self._require_col("users", "is_verified")
            if "glimmer_balance" in q:
                self._require_col("users", "glimmer_balance")
            self._rows = [
                {
                    "total_users": len(users),
                    "verified_users": sum(1 for u in users if u.get("is_verified")),
                    "circulating_balance": sum(int(u.get("glimmer_balance") or 0) for u in users),
                }
            ]
            return

        # Referral sources from users.referral_source
        if "referral_source" in q and "FROM users" in q:
            self._require_col("users", "referral_source")
            users = self.data.get("users", [])
            counts: Dict[str, int] = {}
            for u in users:
                src = (u.get("referral_source") or "").strip() or "Direct / Organic"
                counts[src] = counts.get(src, 0) + 1
            self._rows = [
                {"source": src, "count": cnt}
                for src, cnt in sorted(counts.items(), key=lambda x: (-x[1], x[0]))
            ]
            return

        # Faction distribution from users.faction
        if "AS faction" in q and "FROM users" in q:
            self._require_col("users", "faction")
            users = self.data.get("users", [])
            counts: Dict[str, int] = {}
            for u in users:
                fac = (u.get("faction") or "").strip() or "Unassigned"
                counts[fac] = counts.get(fac, 0) + 1
            self._rows = [
                {"faction": fac, "count": cnt}
                for fac, cnt in sorted(counts.items(), key=lambda x: (-x[1], x[0]))
            ]
            return

        # Top referrers
        if "FROM referrals r" in q:
            self._require_table("referrals")
            self._require_table("users")
            users_by_id = {u["id"]: u["nickname"] for u in self.data.get("users", [])}
            counts: Dict[str, int] = {}
            for ref in self.data.get("referrals", []):
                nick = users_by_id.get(ref.get("referrer_id"))
                if nick:
                    counts[nick] = counts.get(nick, 0) + 1
            self._rows = [
                {"referrer": nick, "count": cnt}
                for nick, cnt in sorted(counts.items(), key=lambda x: (-x[1], x[0]))
            ]
            return

        # Decks & deck_likes
        if "FROM decks" in q:
            self._require_table("decks")
            decks = self.data.get("decks", [])
            self._rows = [
                {
                    "total_decks": len(decks),
                    "public_decks": sum(1 for d in decks if d.get("is_public", True)),
                    "preconstructed_decks": sum(1 for d in decks if d.get("is_preconstructed", False)),
                }
            ]
            return

        if "FROM deck_likes" in q:
            self._require_table("deck_likes")
            self._rows = [{"c": len(self.data.get("deck_likes", []))}]
            return

        if "FROM page_views" in q:
            self._require_table("page_views")
            self._rows = [{"c": len(self.data.get("page_views", []))}]
            return

        # Matches queries
        if "FROM matches" in q:
            self._require_table("matches")
            matches = self.data.get("matches", [])

            def _derive_mode(m: Dict[str, Any]) -> str:
                if "mode" in self.existing_columns.get("matches", set()) and m.get("mode"):
                    return str(m["mode"])
                st = m.get("state") or {}
                if m.get("is_ranked"):
                    return "ranked"
                if st.get("isTutorial") is True or str(st.get("isTutorial", "")).lower() == "true":
                    return "tutorial"
                if st.get("isAI") is True or str(st.get("isAI", "")).lower() == "true":
                    return "bot"
                return "casual"

            def _parse_winner(m: Dict[str, Any]) -> Optional[int]:
                raw = (m.get("state") or {}).get("winner")
                if raw is None:
                    return None
                s = str(raw).strip()
                return int(s) if s.isdigit() else None

            if "AS active_matches" in q:
                self._rows = [
                    {
                        "active_matches": sum(1 for m in matches if m.get("status") in ("PLAYING", "DICE_ROLL")),
                        "completed_matches": sum(1 for m in matches if m.get("status") == "ENDED"),
                    }
                ]
                return

            if "AS mode_name" in q:
                by_m: Dict[str, Dict[str, int]] = {}
                for m in matches:
                    mn = _derive_mode(m)
                    bucket = by_m.setdefault(mn, {"mode_name": mn, "total": 0, "completed": 0})
                    bucket["total"] += 1
                    if m.get("status") == "ENDED":
                        bucket["completed"] += 1
                self._rows = sorted(by_m.values(), key=lambda x: (-x["total"], x["mode_name"]))
                return

            if "AS first_mover_slot" in q:
                p1 = p2 = draws = fm_wins = sm_wins = 0
                for m in matches:
                    if m.get("status") != "ENDED" or _derive_mode(m) == "tutorial":
                        continue
                    w = _parse_winner(m)
                    if w == 1:
                        p1 += 1
                    elif w == 2:
                        p2 += 1
                    elif w == 0:
                        draws += 1
                    dr = (m.get("state") or {}).get("diceRolls") or {}
                    d1, d2 = dr.get("1"), dr.get("2")
                    if str(d1).isdigit() and str(d2).isdigit() and int(d1) != int(d2) and w in (1, 2):
                        first_slot = 1 if int(d1) > int(d2) else 2
                        if w == first_slot:
                            fm_wins += 1
                        else:
                            sm_wins += 1
                self._rows = [
                    {
                        "p1_wins": p1,
                        "p2_wins": p2,
                        "draws": draws,
                        "first_mover_wins": fm_wins,
                        "second_mover_wins": sm_wins,
                    }
                ]
                return

            if "AS deck" in q and "FROM slots" in q:
                self._require_col("matches", "player1_deck")
                self._require_col("matches", "player2_deck")
                agg: Dict[str, Dict[str, int]] = {}
                for m in matches:
                    if m.get("status") != "ENDED" or _derive_mode(m) == "tutorial":
                        continue
                    w = _parse_winner(m)
                    for slot, col in ((1, "player1_deck"), (2, "player2_deck")):
                        dname = (m.get(col) or "").strip()
                        if not dname:
                            continue
                        b = agg.setdefault(dname, {"deck": dname, "wins": 0, "total_games": 0})
                        b["total_games"] += 1
                        if w == slot:
                            b["wins"] += 1
                self._rows = sorted(agg.values(), key=lambda x: (-x["total_games"], -x["wins"], x["deck"]))
                return

            if "AS day" in q:
                by_day: Dict[str, Dict[str, Any]] = {}
                for m in matches:
                    day = str(m.get("created_at", "2026-12-01"))[:10]
                    b = by_day.setdefault(day, {"day": day, "matches": 0, "completed": 0})
                    b["matches"] += 1
                    if m.get("status") == "ENDED":
                        b["completed"] += 1
                self._rows = sorted(by_day.values(), key=lambda x: x["day"])
                return

        # Waitlist
        if "FROM collector_waitlist" in q:
            self._require_table("collector_waitlist")
            wl = self.data.get("collector_waitlist", [])
            if "GROUP BY interest_tier" in q:
                by_t: Dict[str, Dict[str, Any]] = {}
                for w in wl:
                    t = w.get("interest_tier", "founder_box")
                    b = by_t.setdefault(t, {"interest_tier": t, "signups": 0, "units": 0})
                    b["signups"] += 1
                    b["units"] += int(w.get("quantity") or 1) if t == "founder_box" else 1
                self._rows = sorted(by_t.values(), key=lambda x: (-x["units"], x["interest_tier"]))
                return
            if "GROUP BY 1" in q:
                by_s: Dict[str, int] = {}
                for w in wl:
                    s = (w.get("source") or "").strip() or "shop"
                    by_s[s] = by_s.get(s, 0) + 1
                self._rows = [{"source": k, "count": v} for k, v in sorted(by_s.items(), key=lambda x: (-x[1], x[0]))]
                return
            self._rows = [
                {
                    "signups": len(wl),
                    "reserved_boxes": sum(
                        int(w.get("quantity") or 1) if w.get("interest_tier") == "founder_box" else 1
                        for w in wl
                    ),
                }
            ]
            return

        # Redemption
        if "FROM redemption_batches" in q:
            self._require_table("redemption_batches")
            self._rows = [{"c": len(self.data.get("redemption_batches", []))}]
            return

        if "FROM redemption_codes" in q:
            self._require_table("redemption_codes")
            codes = self.data.get("redemption_codes", [])
            by_p: Dict[str, Dict[str, Any]] = {}
            for c in codes:
                pt = c["product_type"]
                b = by_p.setdefault(pt, {"product_type": pt, "issued": 0, "redeemed": 0})
                b["issued"] += 1
                if c.get("redeemed_at") is not None:
                    b["redeemed"] += 1
            self._rows = sorted(by_p.values(), key=lambda x: (-x["issued"], x["product_type"]))
            return

        # Glimmer transactions
        if "FROM glimmer_transactions" in q:
            self._require_table("glimmer_transactions")
            txs = self.data.get("glimmer_transactions", [])
            if "GROUP BY 1" in q:
                by_s: Dict[str, Dict[str, Any]] = {}
                for t in txs:
                    src = (t.get("source") or "").strip() or "other"
                    b = by_s.setdefault(src, {"source": src, "net_amount": 0, "tx_count": 0})
                    b["net_amount"] += int(t.get("amount") or 0)
                    b["tx_count"] += 1
                self._rows = sorted(by_s.values(), key=lambda x: (-x["tx_count"], x["source"]))
                return
            self._rows = [
                {
                    "earned": sum(int(t["amount"]) for t in txs if int(t["amount"]) > 0),
                    "spent": sum(abs(int(t["amount"])) for t in txs if int(t["amount"]) < 0),
                }
            ]
            return

        # Shop orders
        if "FROM shop_orders" in q:
            self._require_table("shop_orders")
            orders = self.data.get("shop_orders", [])
            if "AS status_norm" in q:
                by_st: Dict[str, Dict[str, Any]] = {}
                for o in orders:
                    st = (o.get("status") or "").strip().upper() or "PENDING"
                    b = by_st.setdefault(st, {"status_norm": st, "count": 0, "amount": 0.0, "cogs": 0.0, "shipping": 0.0})
                    b["count"] += 1
                    b["amount"] += float(o.get("total_amount") or 0.0)
                    b["cogs"] += float(o.get("total_cogs") or 0.0)
                    b["shipping"] += float(o.get("shipping_cost") or 0.0)
                self._rows = sorted(by_st.values(), key=lambda x: (-x["count"], x["status_norm"]))
                return
            if "AS country" in q:
                self._require_col("shop_orders", "country")
                by_c: Dict[str, Dict[str, Any]] = {}
                for o in orders:
                    if (o.get("status") or "").strip().upper() not in ("PAID", "SHIPPED", "DELIVERED"):
                        continue
                    ctry = (o.get("country") or "").strip() or "Unknown"
                    b = by_c.setdefault(ctry, {"country": ctry, "count": 0, "amount": 0.0})
                    b["count"] += 1
                    b["amount"] += float(o.get("total_amount") or 0.0)
                self._rows = sorted(by_c.values(), key=lambda x: (-x["count"], x["country"]))
                return

        # Tournaments
        if "FROM tournaments" in q:
            self._require_table("tournaments")
            ts = self.data.get("tournaments", [])
            by_st: Dict[str, int] = {}
            for t in ts:
                st = (t.get("status") or "open").strip().lower()
                by_st[st] = by_st.get(st, 0) + 1
            self._rows = [{"status_norm": k, "count": v} for k, v in by_st.items()]
            return

        if "FROM tournament_participants" in q:
            self._require_table("tournament_participants")
            parts = self.data.get("tournament_participants", [])
            if "GROUP BY 1" in q:
                by_d: Dict[str, Dict[str, Any]] = {}
                for p in parts:
                    dn = (p.get("deck_name") or "").strip() or "Unnamed Deck"
                    b = by_d.setdefault(dn, {"deck_name": dn, "deck_code": p.get("deck_code"), "entries": 0, "wins": 0})
                    b["entries"] += 1
                    b["wins"] += int(p.get("wins") or 0)
                self._rows = sorted(by_d.values(), key=lambda x: (-x["entries"], -x["wins"], x["deck_name"]))
                return
            self._rows = [{"c": len(parts)}]
            return

        if "FROM tournament_matches" in q:
            self._require_table("tournament_matches")
            tmatches = self.data.get("tournament_matches", [])
            self._rows = [
                {
                    "total_matches": len(tmatches),
                    "completed_matches": sum(
                        1 for m in tmatches if str(m.get("status", "")).lower() == "completed"
                    ),
                }
            ]
            return

        raise AssertionError(f"Unhandled SQL query in fake cursor: {q}")

    def fetchone(self) -> Optional[Dict[str, Any]]:
        return self._rows[0] if self._rows else None

    def fetchall(self) -> List[Dict[str, Any]]:
        return list(self._rows)


def _build_test_client(cursor: _SchemaAwareFakeCursor, secret: str = "test_secret", sim_summary_path: Optional[Path] = None) -> TestClient:
    app = FastAPI()
    api = APIRouter(prefix="/api")

    @contextmanager
    def fake_db():
        yield cursor

    def get_user(req):
        auth = req.headers.get("Authorization")
        if not auth or not auth.startswith("Bearer "):
            return None
        try:
            return jwt.decode(auth.split(" ", 1)[1], secret, algorithms=["HS256"])
        except Exception:
            return None

    tm.register(
        api,
        {
            "DB": fake_db,
            "get_user_from_request": get_user,
            "sim_summary_path": sim_summary_path,
        },
    )
    app.include_router(api)
    return TestClient(app)


def test_unified_telemetry_enforces_admin_auth(tmp_path):
    cur = _SchemaAwareFakeCursor(existing_tables=set(), existing_columns={})
    client = _build_test_client(cur, sim_summary_path=tmp_path / "missing.json")

    # 1. Missing token -> 401
    r_unauth = client.get("/api/admin/telemetry/unified")
    assert r_unauth.status_code == 401
    assert r_unauth.json()["detail"] == "Authentication required"

    # 2. Non-admin token -> 403
    player_tok = _make_token("test_secret", is_admin=False)
    r_player = client.get(
        "/api/admin/telemetry/unified",
        headers={"Authorization": f"Bearer {player_tok}"},
    )
    assert r_player.status_code == 403
    assert r_player.json()["detail"] == "Admin access required"

    # 3. Admin token -> 200
    admin_tok = _make_token("test_secret", is_admin=True)
    r_admin = client.get(
        "/api/admin/telemetry/unified",
        headers={"Authorization": f"Bearer {admin_tok}"},
    )
    assert r_admin.status_code == 200


def test_minimal_db_schema_resilience_without_optional_tables_or_columns(tmp_path):
    """
    Mimic a minimal test DB (like _bootstrap_schema) where optional tables
    (shop_orders, glimmer_transactions, referrals, collector_waitlist, redemption_*,
    decks, deck_likes, page_views, tournaments*) and optional columns
    (users.referral_source, matches.mode) do NOT exist.
    Must never crash with UndefinedTable or UndefinedColumn.
    """
    cur = _SchemaAwareFakeCursor(
        existing_tables={"users", "matches"},
        existing_columns={
            "users": {"id", "nickname", "faction", "is_verified", "glimmer_balance"},
            "matches": {"id", "status", "state", "player1_deck", "player2_deck", "is_ranked", "created_at"},
        },
        data={
            "users": [
                {"id": 1, "nickname": "Sol", "faction": "Solari", "is_verified": True, "glimmer_balance": 200},
                {"id": 2, "nickname": "Umb", "faction": "Umbri", "is_verified": False, "glimmer_balance": 50},
            ],
            "matches": [
                {
                    "id": 10,
                    "status": "ENDED",
                    "is_ranked": True,
                    "player1_deck": "Solar Singularity",
                    "player2_deck": "The Graveglass Veil",
                    "state": {"winner": "1", "diceRolls": {"1": 6, "2": 2}},
                    "created_at": "2026-12-01T12:00:00Z",
                },
                {
                    "id": 11,
                    "status": "ENDED",
                    "is_ranked": False,
                    "player1_deck": "Starter",
                    "player2_deck": "Construct Deck",
                    "state": {"winner": "bad_value", "isTutorial": True},
                    "created_at": "2026-12-01T13:00:00Z",
                },
            ],
        },
    )

    client = _build_test_client(cur, sim_summary_path=tmp_path / "missing_summary.json")
    admin_tok = _make_token("test_secret", is_admin=True)
    res = client.get(
        "/api/admin/telemetry/unified",
        headers={"Authorization": f"Bearer {admin_tok}"},
    )
    assert res.status_code == 200
    body = res.json()

    assert set(body.keys()) == {
        "overview",
        "game_balance",
        "acquisition_and_community",
        "waitlist_and_redemption",
        "economy_and_store",
        "tournaments",
        "meta_simulator_snapshot",
    }
    assert body["overview"]["total_users"] == 2
    assert body["overview"]["verified_users"] == 1
    assert body["overview"]["waitlist_goal_boxes"] == 300
    assert body["overview"]["paid_orders"] == 0
    assert body["overview"]["total_tournaments"] == 0

    # Tutorial excluded from competitive win rates; bad_value winner ignored cleanly
    assert body["game_balance"]["tutorial_matches"] == 1
    assert body["game_balance"]["competitive_ended_matches"] == 1
    assert len(body["game_balance"]["deck_win_rates"]) == 2
    assert body["acquisition_and_community"]["referral_sources"] == [
        {"source": "Direct / Organic", "count": 2}
    ]
    assert body["meta_simulator_snapshot"] == {"available": False}


def test_full_unified_telemetry_aggregation_across_all_7_sections(tmp_path):
    sim_file = tmp_path / "latest_summary.json"
    sim_file.write_text(
        json.dumps(
            {
                "meta": {
                    "generated_at": "2026-12-02T17:00:00+00:00",
                    "total_matches": 6000,
                    "decided_matches": 5999,
                    "draws": 1,
                    "cards_loaded": 322,
                    "cards_exercised": 322,
                    "avg_turns": 13.68,
                },
                "first_vs_second": {
                    "first_player_win_rate": 54.2,
                    "second_player_win_rate": 45.8,
                },
                "starter_decks": [
                    {"name": "Solar Singularity", "faction": "Solari", "matches": 1200, "win_rate": 57.75}
                ],
                "archetypes": [
                    {"name": "Solar Singularity", "category": "starter", "matches": 1640, "win_rate": 59.27}
                ],
            }
        ),
        encoding="utf-8",
    )

    all_tables = {
        "users",
        "matches",
        "collector_waitlist",
        "redemption_batches",
        "redemption_codes",
        "shop_orders",
        "glimmer_transactions",
        "referrals",
        "decks",
        "deck_likes",
        "page_views",
        "tournaments",
        "tournament_participants",
        "tournament_matches",
    }
    all_cols = {
        "users": {"id", "nickname", "faction", "is_verified", "glimmer_balance", "referral_source"},
        "matches": {"id", "status", "mode", "is_ranked", "state", "player1_deck", "player2_deck", "created_at"},
        "shop_orders": {"id", "status", "total_amount", "total_cogs", "shipping_cost", "country"},
        "decks": {"id", "is_public", "is_preconstructed"},
    }
    data = {
        "users": [
            {"id": 1, "nickname": "AetherKing", "faction": "Aether", "is_verified": True, "glimmer_balance": 1500, "referral_source": "Discord"},
            {"id": 2, "nickname": "SolariAce", "faction": "Solari", "is_verified": True, "glimmer_balance": 300, "referral_source": "TikTok"},
            {"id": 3, "nickname": "UmbriMage", "faction": "Umbri", "is_verified": False, "glimmer_balance": 100, "referral_source": ""},
        ],
        "referrals": [
            {"id": 1, "referrer_id": 1, "referee_id": 2},
            {"id": 2, "referrer_id": 1, "referee_id": 3},
        ],
        "decks": [
            {"id": 1, "is_public": True, "is_preconstructed": True},
            {"id": 2, "is_public": True, "is_preconstructed": False},
            {"id": 3, "is_public": False, "is_preconstructed": False},
        ],
        "deck_likes": [{"deck_id": 1}, {"deck_id": 2}],
        "page_views": [{"id": 1}, {"id": 2}, {"id": 3}],
        "matches": [
            # Match 1: Ranked, slot 1 wins, slot 1 rolled higher (moved first)
            {
                "id": 1,
                "status": "ENDED",
                "mode": "ranked",
                "is_ranked": True,
                "player1_deck": "Solar Singularity",
                "player2_deck": "The Graveglass Veil",
                "state": {"winner": "1", "diceRolls": {"1": 6, "2": 2}},
                "created_at": "2026-12-01T10:00:00Z",
            },
            # Match 2: Ranked, slot 2 wins, slot 1 rolled higher (so second mover won!)
            {
                "id": 2,
                "status": "ENDED",
                "mode": "ranked",
                "is_ranked": True,
                "player1_deck": "The Graveglass Veil",
                "player2_deck": "Gaia's Loop",
                "state": {"winner": "2", "diceRolls": {"1": 5, "2": 3}},
                "created_at": "2026-12-01T11:00:00Z",
            },
            # Match 3: Casual draw (winner = 0)
            {
                "id": 3,
                "status": "ENDED",
                "mode": "casual",
                "is_ranked": False,
                "player1_deck": "Solar Singularity",
                "player2_deck": "Gaia's Loop",
                "state": {"winner": "0"},
                "created_at": "2026-12-02T09:00:00Z",
            },
            # Match 4: Tutorial (must be excluded from competitive deck_win_rates and first_vs_second)
            {
                "id": 4,
                "status": "ENDED",
                "mode": "tutorial",
                "is_ranked": False,
                "player1_deck": "Solar Singularity",
                "player2_deck": "Construct Deck",
                "state": {"winner": "1", "isTutorial": True},
                "created_at": "2026-12-02T10:00:00Z",
            },
            # Match 5: Active match
            {
                "id": 5,
                "status": "PLAYING",
                "mode": "ranked",
                "is_ranked": True,
                "player1_deck": "Solar Singularity",
                "player2_deck": "Fractured Continuum",
                "state": {},
                "created_at": "2026-12-02T12:00:00Z",
            },
        ],
        "collector_waitlist": [
            {"email": "a@glimmerfalltcg.com", "interest_tier": "founder_box", "quantity": 3, "source": "shop"},
            {"email": "b@glimmerfalltcg.com", "interest_tier": "starter_bundle", "quantity": 1, "source": "redeem"},
        ],
        "redemption_batches": [{"batch_id": "B1"}],
        "redemption_codes": [
            {"code_hash": "h1", "product_type": "founder_box", "redeemed_at": "2026-12-02T11:00:00Z"},
            {"code_hash": "h2", "product_type": "founder_box", "redeemed_at": None},
            {"code_hash": "h3", "product_type": "awakening_booster", "redeemed_at": "2026-12-02T11:30:00Z"},
        ],
        "glimmer_transactions": [
            {"amount": 1500, "source": "redemption"},
            {"amount": 100, "source": "referral_bonus"},
            {"amount": -200, "source": "tournament_entry"},
        ],
        "shop_orders": [
            {"id": 1, "status": "PAID", "total_amount": 120.0, "total_cogs": 42.0, "shipping_cost": 10.0, "country": "Sweden"},
            {"id": 2, "status": "SHIPPED", "total_amount": 80.0, "total_cogs": 28.0, "shipping_cost": 8.0, "country": "USA"},
            {"id": 3, "status": "PENDING", "total_amount": 50.0, "total_cogs": 15.0, "shipping_cost": 5.0, "country": "Germany"},
        ],
        "tournaments": [
            {"id": 1, "status": "active"},
            {"id": 2, "status": "open"},
        ],
        "tournament_participants": [
            {"id": 1, "deck_name": "Solar Singularity", "deck_code": "GF1:abc", "wins": 2},
            {"id": 2, "deck_name": "Solar Singularity", "deck_code": "GF1:abc", "wins": 1},
            {"id": 3, "deck_name": "The Graveglass Veil", "deck_code": "GF1:def", "wins": 0},
        ],
        "tournament_matches": [
            {"id": 1, "status": "completed"},
            {"id": 2, "status": "pending"},
        ],
    }

    cur = _SchemaAwareFakeCursor(existing_tables=all_tables, existing_columns=all_cols, data=data)
    client = _build_test_client(cur, sim_summary_path=sim_file)
    admin_tok = _make_token("test_secret", is_admin=True)
    res = client.get(
        "/api/admin/telemetry/unified",
        headers={"Authorization": f"Bearer {admin_tok}"},
    )
    assert res.status_code == 200
    body = res.json()

    # 1. Overview
    ov = body["overview"]
    assert ov["total_users"] == 3
    assert ov["verified_users"] == 2
    assert ov["active_matches"] == 1
    assert ov["completed_matches"] == 4
    assert ov["waitlist_signups"] == 2
    assert ov["waitlist_reserved_boxes"] == 4
    assert ov["waitlist_goal_boxes"] == 300
    assert ov["codes_issued"] == 3
    assert ov["codes_redeemed"] == 2
    assert ov["paid_orders"] == 2
    assert ov["total_tournaments"] == 2

    # 2. Game Balance (tutorial excluded from deck win rates and first-vs-second)
    gb = body["game_balance"]
    assert gb["total_ended_matches"] == 4
    assert gb["competitive_ended_matches"] == 3
    assert gb["tutorial_matches"] == 1
    assert gb["draws"] == 1
    assert gb["first_vs_second"]["p1_wins"] == 1
    assert gb["first_vs_second"]["p2_wins"] == 1
    assert gb["first_vs_second"]["first"] == 50.0
    assert gb["first_vs_second"]["second"] == 50.0
    assert gb["first_vs_second"]["sample_size"] == 2
    assert gb["first_vs_second"]["first_mover_wr"] == 50.0
    assert gb["first_vs_second"]["second_mover_wr"] == 50.0

    decks_map = {d["deck"]: d for d in gb["deck_win_rates"]}
    assert "Construct Deck" not in decks_map
    assert decks_map["Solar Singularity"]["totalGames"] == 2  # tutorial excluded
    assert decks_map["Solar Singularity"]["wins"] == 1
    assert decks_map["Solar Singularity"]["winRate"] == 50.0

    # 3. Acquisition & Community
    acq = body["acquisition_and_community"]
    assert acq["top_referrers"] == [{"referrer": "AetherKing", "count": 2}]
    assert acq["decks_summary"] == {
        "total_decks": 3,
        "public_decks": 2,
        "preconstructed_decks": 1,
        "total_likes": 2,
    }
    assert acq["page_views_total"] == 3

    # 4. Waitlist & Redemption
    wr = body["waitlist_and_redemption"]
    assert wr["waitlist"]["reserved_boxes"] == 4
    assert wr["waitlist"]["fill_pct"] == 1.3
    assert wr["redemption"]["total_batches"] == 1
    assert wr["redemption"]["total_codes_issued"] == 3
    assert wr["redemption"]["total_codes_redeemed"] == 2
    assert wr["redemption"]["redemption_rate_pct"] == 66.7

    # 5. Economy & Store
    eco = body["economy_and_store"]
    assert eco["glimmer"]["circulating_balance"] == 1900
    assert eco["glimmer"]["total_earned"] == 1600
    assert eco["glimmer"]["total_spent"] == 200
    assert eco["orders"]["paid_orders"] == 2
    assert eco["orders"]["pending_orders"] == 1
    assert eco["orders"]["total_checkout_amount"] == 200.0
    assert eco["orders"]["total_cogs"] == 70.0
    assert eco["orders"]["total_shipping"] == 18.0
    assert "Mixed Checkout Currency" in eco["orders"]["currency_note"]

    # 6. Tournaments
    tour = body["tournaments"]
    assert tour["total_tournaments"] == 2
    assert tour["by_status"]["active"] == 1
    assert tour["by_status"]["open"] == 1
    assert tour["total_participants"] == 3
    assert tour["total_matches"] == 2
    assert tour["completed_matches"] == 1
    assert tour["top_decks"][0]["deck_name"] == "Solar Singularity"
    assert tour["top_decks"][0]["entries"] == 2
    assert tour["top_decks"][0]["wins"] == 3

    # 7. Meta Simulator Snapshot
    sim = body["meta_simulator_snapshot"]
    assert sim["available"] is True
    assert sim["total_matches"] == 6000
    assert sim["cards_exercised"] == 322


def test_server_mounts_unified_telemetry_and_preserves_legacy_and_tournaments():
    import server

    paths = {getattr(route, "path", None) for route in server.app.routes}
    assert "/api/admin/telemetry/unified" in paths
    assert "/api/admin/stats/game" in paths
    assert "/api/tournaments" in paths
