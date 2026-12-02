import base64
import json
import os
import sys
from pathlib import Path

import jwt
from fastapi.testclient import TestClient

os.environ.setdefault("DATABASE_URL", "")

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import tournaments as tm


def _sample_40_entries(catalog, offset=0):
    """Build a valid 40-card list (13 x 3 + 1 x 1 = 40) from the 322-card catalog."""
    subset = catalog[offset : offset + 14]
    entries = [{"card": c, "count": 3} for c in subset[:13]]
    entries.append({"card": subset[13], "count": 1})
    return entries


def test_encode_decode_legacy_and_gf1_round_trip():
    catalog = tm.load_fallback_cards()
    assert len(catalog) >= 322

    entries = _sample_40_entries(catalog, offset=0)

    # 1. Portable GF1 format
    gf1 = tm.encode_deck_code(entries, portable=True)
    assert gf1.startswith("GF1:")
    res_gf1 = tm.decode_deck_code(gf1, catalog, strict_size=True)
    assert res_gf1["valid"] is True
    assert res_gf1["total_cards"] == 40
    assert res_gf1["errors"] == []
    assert res_gf1["deck_code"] == gf1

    # 2. Legacy DeckEditor raw Base64 format: btoa("id:count,...")
    raw_payload = ",".join(f"{e['card']['id']}:{e['count']}" for e in entries)
    legacy = base64.b64encode(raw_payload.encode("utf-8")).decode("ascii")
    res_legacy = tm.decode_deck_code(legacy, catalog, strict_size=True)
    assert res_legacy["valid"] is True
    assert res_legacy["total_cards"] == 40
    assert res_legacy["deck_code"] == gf1

    # 3. Share URL & case-insensitive name resolution
    name_payload = ",".join(f"{e['card']['name'].lower()}:{e['count']}" for e in entries)
    name_code = "GF1:" + base64.b64encode(name_payload.encode("utf-8")).decode("ascii")
    url = f"https://www.glimmerfalltcg.com/decks?code={name_code}"
    res_url = tm.decode_deck_code(url, catalog)
    assert res_url["valid"] is True
    assert res_url["total_cards"] == 40


def test_deck_validation_rules_and_errors():
    catalog = tm.load_fallback_cards()
    c0, c1 = catalog[0], catalog[1]

    # Too many copies (> 3)
    over_copy = base64.b64encode(f"{c0['collector_number']}:4,{c1['collector_number']}:3".encode()).decode()
    res = tm.decode_deck_code(f"GF1:{over_copy}", catalog)
    assert res["valid"] is False
    assert any("exceeds maximum 3 copies" in err for err in res["errors"])

    # Undersized (< 30)
    small_code = tm.encode_deck_code([{"card": c0, "count": 3}, {"card": c1, "count": 2}])
    res_small = tm.decode_deck_code(small_code, catalog)
    assert res_small["valid"] is False
    assert any("at least 30 cards" in err for err in res_small["errors"])

    # Oversized (> 40)
    too_many = [{"card": c, "count": 3} for c in catalog[:14]]  # 42 cards
    res_big = tm.validate_deck_submission(catalog, deck_cards=too_many)
    assert res_big["valid"] is False
    assert any("cannot exceed 40 cards" in err for err in res_big["errors"])

    # 35-card deck: valid in default 30..40 mode, invalid in strict 40 mode
    mid_entries = [{"card": c, "count": 3} for c in catalog[:11]] + [{"card": catalog[11], "count": 2}]
    mid_code = tm.encode_deck_code(mid_entries)
    assert tm.decode_deck_code(mid_code, catalog, strict_size=False)["valid"] is True
    assert tm.decode_deck_code(mid_code, catalog, strict_size=True)["valid"] is False

    # Unknown card & malformed base64
    assert tm.decode_deck_code("not-valid-base64!!!", catalog)["valid"] is False
    bad_ref = "GF1:" + base64.b64encode(b"NON_EXISTENT_CARD_999:3").decode()
    assert tm.decode_deck_code(bad_ref, catalog)["valid"] is False


def test_swiss_pairings_bye_and_standings():
    participants = [
        {"id": 1, "player_name": "Alice", "deck_name": "Solari", "deck_code": "GF1:a", "seed": 1},
        {"id": 2, "player_name": "Bob", "deck_name": "Umbri", "deck_code": "GF1:b", "seed": 2},
        {"id": 3, "player_name": "Cara", "deck_name": "Aether", "deck_code": "GF1:c", "seed": 3},
    ]
    r1 = tm.generate_pairings(participants, [], format_type="swiss", round_number=1)
    assert len(r1) == 2
    assert r1[0]["status"] == "pending"
    assert r1[1]["status"] == "bye"
    bye_p = r1[1]["player1_id"]
    assert bye_p == 3  # lowest seed gets Round 1 bye

    # Complete Round 1 match (1 beats 2)
    r1[0]["status"] = "completed"
    r1[0]["winner_id"] = 1

    standings = tm.calculate_standings(participants, r1)
    assert standings[0]["points"] == 3
    assert standings[2]["participant_id"] == 2
    assert standings[2]["losses"] == 1

    # Round 2: player 3 already had a bye, so lowest-ranked non-bye player (2) gets bye
    r2 = tm.generate_pairings(participants, r1, format_type="swiss", round_number=2)
    bye_matches = [m for m in r2 if m["status"] == "bye"]
    assert len(bye_matches) == 1
    assert bye_matches[0]["player1_id"] != bye_p


def test_single_elimination_bracket_advancement():
    participants = [
        {"id": i, "player_name": f"P{i}", "deck_name": f"D{i}", "deck_code": "GF1:x", "seed": i}
        for i in range(1, 5)
    ]
    r1 = tm.generate_pairings(participants, [], format_type="single_elimination", round_number=1)
    assert len(r1) == 2
    assert (r1[0]["player1_id"], r1[0]["player2_id"]) == (1, 2)
    assert (r1[1]["player1_id"], r1[1]["player2_id"]) == (3, 4)

    r1[0]["status"] = "completed"
    r1[0]["winner_id"] = 1
    r1[1]["status"] = "completed"
    r1[1]["winner_id"] = 4

    r2 = tm.generate_pairings(participants, r1, format_type="single_elimination", round_number=2)
    assert len(r2) == 1
    assert (r2[0]["player1_id"], r2[0]["player2_id"]) == (1, 4)


# ---------------- Fake In-Memory DB for FastAPI TestClient ----------------

class _FakeTournamentDB:
    def __init__(self):
        self.tournaments = []
        self.participants = []
        self.matches = []
        self._seq = {"t": 0, "p": 0, "m": 0}

    def cursor(self):
        return _FakeCursor(self)


class _FakeCursor:
    def __init__(self, db: _FakeTournamentDB):
        self.db = db
        self._rows = []
        self.rowcount = 0

    def execute(self, sql: str, params=None):
        q = " ".join(sql.split()).strip()
        params = tuple(params or ())
        self._rows = []
        self.rowcount = 0

        if q.startswith("CREATE TABLE") or q.startswith("ALTER TABLE"):
            return

        if q.startswith("INSERT INTO tournaments"):
            self.db._seq["t"] += 1
            tid = self.db._seq["t"]
            row = {
                "id": tid,
                "title": params[0],
                "format": params[1],
                "status": "open",
                "max_players": params[2],
                "entry_fee_glimmer": params[3],
                "prize_pool_glimmer": params[4],
                "organizer_id": params[5],
                "organizer_name": params[6],
                "description": params[7],
                "rules_summary": params[8],
                "current_round": 0,
                "total_rounds": params[9],
                "starts_at": params[10],
                "created_at": "2026-12-02T17:00:00Z",
            }
            self.db.tournaments.append(row)
            self._rows = [{"id": tid}]
            self.rowcount = 1
            return

        if "FROM tournaments t" in q:
            rows = []
            status_filter = params[0] if params else None
            for t in reversed(self.db.tournaments):
                if status_filter and t["status"] != status_filter:
                    continue
                item = dict(t)
                item["participant_count"] = sum(1 for p in self.db.participants if p["tournament_id"] == t["id"])
                item["match_count"] = sum(1 for m in self.db.matches if m["tournament_id"] == t["id"])
                rows.append(item)
            self._rows = rows
            return

        if q == "SELECT * FROM tournaments WHERE id=%s":
            tid = int(params[0])
            self._rows = [dict(t) for t in self.db.tournaments if t["id"] == tid]
            return

        if q.startswith("UPDATE tournaments SET status='active'"):
            total_rounds, tid = int(params[0]), int(params[1])
            for t in self.db.tournaments:
                if t["id"] == tid:
                    t["status"] = "active"
                    t["current_round"] = 1
                    t["total_rounds"] = total_rounds
            return

        if q.startswith("UPDATE tournaments SET status='completed'"):
            tid = int(params[0])
            for t in self.db.tournaments:
                if t["id"] == tid:
                    t["status"] = "completed"
            return

        if q.startswith("UPDATE tournaments SET current_round=%s"):
            cur_round, tid = int(params[0]), int(params[1])
            for t in self.db.tournaments:
                if t["id"] == tid:
                    t["current_round"] = cur_round
            return

        if q == "SELECT id, user_id, player_name FROM tournament_participants WHERE tournament_id=%s":
            tid = int(params[0])
            self._rows = [
                {"id": p["id"], "user_id": p["user_id"], "player_name": p["player_name"]}
                for p in self.db.participants
                if p["tournament_id"] == tid
            ]
            return

        if "FROM tournament_participants WHERE tournament_id=%s" in q:
            tid = int(params[0])
            only_active = "dropped=FALSE" in q
            rows = [
                dict(p)
                for p in self.db.participants
                if p["tournament_id"] == tid and (not only_active or not p["dropped"])
            ]
            rows.sort(key=lambda r: (r["seed"], r["id"]))
            self._rows = rows
            return

        if q.startswith("INSERT INTO tournament_participants"):
            self.db._seq["p"] += 1
            pid = self.db._seq["p"]
            row = {
                "id": pid,
                "tournament_id": int(params[0]),
                "user_id": params[1],
                "player_name": params[2],
                "deck_name": params[3],
                "deck_code": params[4],
                "deck_cards_json": json.loads(params[5]),
                "primary_faction": params[6],
                "seed": int(params[7]),
                "wins": 0,
                "losses": 0,
                "draws": 0,
                "points": 0,
                "dropped": False,
                "joined_at": "2026-12-02T17:01:00Z",
            }
            self.db.participants.append(row)
            self._rows = [{"id": pid}]
            return

        if q.startswith("UPDATE tournament_participants SET wins=%s"):
            wins, losses, draws, points, pid, tid = [int(x) for x in params]
            for p in self.db.participants:
                if p["id"] == pid and p["tournament_id"] == tid:
                    p.update({"wins": wins, "losses": losses, "draws": draws, "points": points})
            return

        if q == "SELECT * FROM tournament_matches WHERE tournament_id=%s ORDER BY round_number ASC, match_index ASC, id ASC":
            tid = int(params[0])
            rows = [dict(m) for m in self.db.matches if m["tournament_id"] == tid]
            rows.sort(key=lambda r: (r["round_number"], r["match_index"], r["id"]))
            self._rows = rows
            return

        if q == "SELECT * FROM tournament_matches WHERE id=%s AND tournament_id=%s":
            mid, tid = int(params[0]), int(params[1])
            self._rows = [dict(m) for m in self.db.matches if m["id"] == mid and m["tournament_id"] == tid]
            return

        if q.startswith("INSERT INTO tournament_matches"):
            self.db._seq["m"] += 1
            mid = self.db._seq["m"]
            row = {
                "id": mid,
                "tournament_id": int(params[0]),
                "round_number": int(params[1]),
                "match_index": int(params[2]),
                "player1_id": params[3],
                "player2_id": params[4],
                "winner_id": params[5],
                "score_text": params[6],
                "status": params[7],
                "reported_at": None,
            }
            self.db.matches.append(row)
            return

        if q.startswith("UPDATE tournament_matches SET winner_id=%s"):
            winner_id, score_text, mid, tid = params[0], params[1], int(params[2]), int(params[3])
            for m in self.db.matches:
                if m["id"] == mid and m["tournament_id"] == tid:
                    m["winner_id"] = winner_id
                    m["score_text"] = score_text
                    m["status"] = "completed"
                    m["reported_at"] = "2026-12-02T17:05:00Z"
            return

        if q.startswith("SELECT COUNT(*) AS cnt FROM tournament_matches"):
            tid, rnd = int(params[0]), int(params[1])
            cnt = sum(
                1 for m in self.db.matches
                if m["tournament_id"] == tid and m["round_number"] == rnd and m["status"] == "pending"
            )
            self._rows = [{"cnt": cnt}]
            return

        raise AssertionError(f"Unhandled SQL in test fake cursor: {q}")

    def fetchone(self):
        return self._rows[0] if self._rows else None

    def fetchall(self):
        return list(self._rows)


class _FakeCtx:
    def __init__(self, db: _FakeTournamentDB):
        self.db = db

    def __enter__(self):
        return self.db.cursor()

    def __exit__(self, exc_type, *args):
        return False


def _make_client():
    import server

    fake_db = _FakeTournamentDB()
    catalog = tm.load_fallback_cards()

    # Re-bind tournament endpoints against fake DB & offline catalog
    from fastapi import FastAPI, APIRouter

    test_app = FastAPI()
    test_api = APIRouter(prefix="/api")
    tm.register(
        test_api,
        {
            "DB": lambda: _FakeCtx(fake_db),
            "DBTx": lambda: _FakeCtx(fake_db),
            "load_cards": lambda: catalog,
            "get_user_from_request": server.get_user_from_request,
        },
    )
    test_app.include_router(test_api)
    return TestClient(test_app), server, catalog


def test_api_tournament_full_lifecycle_offline():
    client, server, catalog = _make_client()

    reg_token = jwt.encode(
        {"id": 77, "email": "alice@example.com", "nickname": "Alice", "is_admin": False},
        server.JWT_SECRET,
        algorithm="HS256",
    )
    guest_token = jwt.encode(
        {"typ": "guest", "guest": "Guest #4210"},
        server.JWT_SECRET,
        algorithm="HS256",
    )

    # 1. Guest token creates tournament without KeyError on user['id']
    r_guest = client.post(
        "/api/tournaments",
        headers={"Authorization": f"Bearer {guest_token}"},
        json={"title": "Guest Invitational", "format": "swiss", "max_players": 4},
    )
    assert r_guest.status_code == 200
    assert r_guest.json()["organizer_name"] == "Guest #4210"
    assert r_guest.json()["organizer_id"] is None

    # 2. Registered user creates tournament
    r_reg = client.post(
        "/api/tournaments",
        headers={"Authorization": f"Bearer {reg_token}"},
        json={"title": "Founders Swiss Cup", "format": "swiss", "max_players": 3, "prize_pool_glimmer": 500},
    )
    assert r_reg.status_code == 200
    tid = r_reg.json()["id"]
    assert r_reg.json()["organizer_name"] == "Alice"
    assert r_reg.json()["organizer_id"] == 77

    # 3. Validate deck endpoint
    deck_a = tm.encode_deck_code(_sample_40_entries(catalog, 0), portable=True)
    deck_b = tm.encode_deck_code(_sample_40_entries(catalog, 20), portable=False)  # legacy format
    deck_c = tm.encode_deck_code(_sample_40_entries(catalog, 40), portable=True)

    val_res = client.post("/api/tournaments/validate-deck", json={"deck_code": deck_b, "strict_size": True})
    assert val_res.status_code == 200
    assert val_res.json()["valid"] is True
    assert val_res.json()["total_cards"] == 40

    # 4. Register 3 players + test duplicate & capacity & bad deck protections
    assert client.post(
        f"/api/tournaments/{tid}/register",
        headers={"Authorization": f"Bearer {reg_token}"},
        json={"deck_name": "Solari Alpha", "deck_code": deck_a},
    ).status_code == 200

    # Duplicate registered user rejected with 409
    assert client.post(
        f"/api/tournaments/{tid}/register",
        headers={"Authorization": f"Bearer {reg_token}"},
        json={"deck_name": "Solari Beta", "deck_code": deck_a},
    ).status_code == 409

    # Invalid short deck rejected with 400
    assert client.post(
        f"/api/tournaments/{tid}/register",
        json={"player_name": "Bob", "deck_name": "Tiny", "deck_code": "GF1:MQ=="},
    ).status_code == 400

    assert client.post(
        f"/api/tournaments/{tid}/register",
        json={"player_name": "Bob", "deck_name": "Umbri Legacy", "deck_code": deck_b},
    ).status_code == 200

    assert client.post(
        f"/api/tournaments/{tid}/register",
        headers={"Authorization": f"Bearer {guest_token}"},
        json={"deck_name": "Aether Tempo", "deck_code": deck_c},
    ).status_code == 200

    # 4th player hits max_players=3 capacity
    assert client.post(
        f"/api/tournaments/{tid}/register",
        json={"player_name": "Dave", "deck_name": "Overflow", "deck_code": deck_a},
    ).status_code == 400

    # 5. Start tournament -> Round 1 with 1 match + 1 bye
    start_res = client.post(f"/api/tournaments/{tid}/start")
    assert start_res.status_code == 200
    started = start_res.json()
    assert started["status"] == "active"
    assert started["current_round"] == 1
    assert len(started["matches"]) == 2
    r1_pending = [m for m in started["matches"] if m["status"] == "pending"][0]

    # 6. Report Round 1 -> advances to Round 2
    rep1 = client.post(
        f"/api/tournaments/{tid}/matches/{r1_pending['id']}/report",
        json={"winner_id": r1_pending["player1_id"], "score_text": "2-1"},
    )
    assert rep1.status_code == 200
    after_r1 = rep1.json()
    assert after_r1["current_round"] == 2
    assert after_r1["status"] == "active"

    # 7. Report Round 2 -> completes tournament
    r2_pending = [m for m in after_r1["matches"] if m["round_number"] == 2 and m["status"] == "pending"][0]
    rep2 = client.post(
        f"/api/tournaments/{tid}/matches/{r2_pending['id']}/report",
        json={"winner_id": r2_pending["player1_id"], "score_text": "2-0"},
    )
    assert rep2.status_code == 200
    final_data = rep2.json()
    assert final_data["status"] == "completed"
    assert final_data["standings"][0]["rank"] == 1
    assert final_data["standings"][0]["points"] >= 3

    # 8. Filter list by status=completed
    list_res = client.get("/api/tournaments?status=completed")
    assert list_res.status_code == 200
    assert any(item["id"] == tid for item in list_res.json())


def test_server_mounts_tournament_routes():
    import server

    paths = {route.path for route in server.app.routes}
    assert "/api/tournaments" in paths
    assert "/api/tournaments/{tournament_id}" in paths
    assert "/api/tournaments/{tournament_id}/register" in paths
    assert "/api/tournaments/{tournament_id}/start" in paths
    assert "/api/tournaments/{tournament_id}/matches/{match_id}/report" in paths
    assert "/api/tournaments/validate-deck" in paths
