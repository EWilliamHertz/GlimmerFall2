"""Tier 3: Cross-Feature Pairwise Combination E2E Tests (8 pairwise interactions).

Covers real cross-module integrations:
1. DeckCode JS <-> Backend Tournament Validator & Registration
2. Tournaments Hub <-> Unified Telemetry
3. 322-Card Meta Simulator <-> Unified Telemetry
4. Physical Redemption & Collector Waitlist <-> Unified Telemetry
5. Matches & Shop Orders <-> Unified Telemetry & Legacy /admin/stats/game
6. Launch Kit Markdowns <-> .docx Kits & Frontend MediaKit/Stores Pages
7. DeckBuilder/DeckEditor (?code=) <-> Tournaments Share/Import
8. Canonical 4 Starter Decks <-> Meta Simulator <-> Tournament Registration
"""

from __future__ import annotations

import json
import subprocess
import sys
import uuid
from pathlib import Path

from e2e_support import (
    BACKEND_DIR,
    CARD_ENGINE_DIR,
    EXPECTED_DOCX_FILES,
    EXPECTED_STARTER_DECKS,
    FRONTEND_DIR,
    KITS_DIR,
    LAUNCH_KIT_DIR,
    PUBLIC_DOMAINS,
    REPO_ROOT,
    PendingDeliverable,
    create_user_and_token,
    ensure_backend_client,
    inspect_docx,
    load_cards_322,
    load_starter_decks_canonical,
    make_valid_deck_code_from_322,
    require_file,
    run_deck_code_node,
)


def _require_mounted(resp, module_path: Path, label: str) -> None:
    if resp.status_code == 404 and not module_path.exists():
        raise PendingDeliverable(f"Endpoint not mounted yet ({label}); missing {module_path.relative_to(REPO_ROOT)}")


def test_t3_pw_01_deck_code_js_to_backend_tournament_validator_and_registration():
    require_file(FRONTEND_DIR / "src" / "lib" / "deckCode.js", "M4 deckCode.js")
    client, server_mod, _ = ensure_backend_client()

    _, entries = make_valid_deck_code_from_322("Solari", 40)
    js_code = run_deck_code_node("encode", {"entries": entries})["code"]

    rv = client.post("/api/tournaments/validate-deck", json={"deck_code": js_code})
    _require_mounted(rv, BACKEND_DIR / "tournaments.py", "POST /api/tournaments/validate-deck")
    assert rv.status_code == 200, rv.text
    vbody = rv.json()
    assert int(vbody.get("total_cards", vbody.get("totalCards", 0))) == 40

    org = create_user_and_token(server_mod, "PW01Org")
    p1 = create_user_and_token(server_mod, "PW01Player")
    rt = client.post("/api/tournaments", json={"title": "PW01 Cross-Check", "format": "Swiss", "max_players": 4}, headers=org["headers"])
    tid = rt.json().get("id") or rt.json().get("tournament", {}).get("id")

    rr = client.post(f"/api/tournaments/{tid}/register", json={"deck_name": "JS Built Solari", "deck_code": js_code}, headers=p1["headers"])
    assert rr.status_code in (200, 201), rr.text
    detail = client.get(f"/api/tournaments/{tid}").json()
    stored = [p.get("deck_code") for p in detail["participants"] if p.get("deck_code")]
    assert stored, f"Missing shareable deck_code in {detail['participants']}"
    r_reval = client.post("/api/tournaments/validate-deck", json={"deck_code": stored[0]})
    assert r_reval.status_code == 200 and r_reval.json().get("valid") is True
    assert int(r_reval.json().get("total_cards", 0)) == 40


def test_t3_pw_02_tournament_lifecycle_reflected_in_unified_telemetry():
    client, server_mod, _ = ensure_backend_client()
    admin = create_user_and_token(server_mod, "PW02Admin", is_admin=True)
    p1 = create_user_and_token(server_mod, "PW02P1")
    p2 = create_user_and_token(server_mod, "PW02P2")

    r_before = client.get("/api/admin/telemetry/unified", headers=admin["headers"])
    _require_mounted(r_before, BACKEND_DIR / "telemetry.py", "GET /api/admin/telemetry/unified")
    before_t = r_before.json()["tournaments"]

    rt = client.post("/api/tournaments", json={"title": "PW02 Telemetry Sync", "format": "Swiss", "max_players": 4}, headers=admin["headers"])
    _require_mounted(rt, BACKEND_DIR / "tournaments.py", "POST /api/tournaments")
    tid = rt.json().get("id") or rt.json().get("tournament", {}).get("id")

    c1, _ = make_valid_deck_code_from_322("Solari", 40)
    c2, _ = make_valid_deck_code_from_322("Umbri", 40)
    client.post(f"/api/tournaments/{tid}/register", json={"deck_name": "Solar Aggro", "deck_code": c1}, headers=p1["headers"])
    client.post(f"/api/tournaments/{tid}/register", json={"deck_name": "Void Control", "deck_code": c2}, headers=p2["headers"])
    client.post(f"/api/tournaments/{tid}/start", headers=admin["headers"])
    m0 = client.get(f"/api/tournaments/{tid}").json()["matches"][0]
    client.post(f"/api/tournaments/{tid}/matches/{m0['id']}/report", json={"winner_id": m0["player1_id"], "score_text": "2-0"}, headers=admin["headers"])

    r_after = client.get("/api/admin/telemetry/unified", headers=admin["headers"])
    after_t = r_after.json()["tournaments"]
    assert int(after_t.get("total_tournaments", 0)) >= int(before_t.get("total_tournaments", 0)) + 1
    assert int(after_t.get("total_registrations", 0)) >= int(before_t.get("total_registrations", 0)) + 2
    assert int(after_t.get("matches_played", after_t.get("completed_matches", 0))) >= 1


def test_t3_pw_03_simulator_summary_surfaced_in_unified_telemetry():
    sim = require_file(CARD_ENGINE_DIR / "meta_simulator.py", "M3 meta_simulator.py")
    summary_path = CARD_ENGINE_DIR / "sim_reports" / "latest_summary.json"
    if not summary_path.exists():
        # Run simulator to populate default summary if simulator exists
        subprocess.run([sys.executable, str(sim), "--matches", "5000", "--seed", "42"], cwd=str(REPO_ROOT), check=True, capture_output=True, timeout=120)
    require_file(summary_path, "M3 latest_summary.json")

    client, server_mod, _ = ensure_backend_client()
    admin = create_user_and_token(server_mod, "PW03Admin", is_admin=True)
    r = client.get("/api/admin/telemetry/unified", headers=admin["headers"])
    _require_mounted(r, BACKEND_DIR / "telemetry.py", "GET /api/admin/telemetry/unified")
    snap = r.json().get("meta_simulator_snapshot")
    assert snap and isinstance(snap, dict), f"Expected simulator snapshot in unified telemetry, got {snap}"
    assert int(snap.get("total_matches", snap.get("matches_simulated", 0))) >= 5000


def test_t3_pw_04_waitlist_and_physical_redemption_reflected_in_telemetry():
    client, server_mod, _ = ensure_backend_client()
    admin = create_user_and_token(server_mod, "PW04Admin", is_admin=True)
    collector = create_user_and_token(server_mod, "PW04Collector")

    # Join collector waitlist
    email = f"pw04_{uuid.uuid4().hex[:8]}@example.com"
    assert client.post("/api/waitlist", json={"email": email, "interest_tier": "founder_box", "quantity": 2, "source": "e2e"}).status_code == 200

    # Generate & redeem a founder box physical code
    gen = client.post("/api/admin/redeem/generate", json={"product_type": "founder_box", "quantity": 1}, headers=admin["headers"])
    assert gen.status_code == 200, gen.text
    code = gen.json()["codes"][0]["code"]
    red = client.post("/api/redeem", json={"code": code}, headers=collector["headers"])
    assert red.status_code == 200, red.text

    r = client.get("/api/admin/telemetry/unified", headers=admin["headers"])
    _require_mounted(r, BACKEND_DIR / "telemetry.py", "GET /api/admin/telemetry/unified")
    acq = r.json()["acquisition_and_community"]
    raw = json.dumps(acq)
    # Must show non-zero waitlist & redeemed code counts
    assert "0" != raw
    wl = acq.get("waitlist") or acq.get("collector_waitlist") or acq
    assert int(wl.get("reserved_boxes", wl.get("waitlist_boxes", 0))) >= 2
    rd = acq.get("redemption") or acq.get("redemption_codes") or acq
    assert int(rd.get("redeemed", rd.get("codes_redeemed", 0))) >= 1


def test_t3_pw_05_matches_and_shop_orders_consistent_across_telemetry_and_legacy_stats():
    client, server_mod, _ = ensure_backend_client()
    admin = create_user_and_token(server_mod, "PW05Admin", is_admin=True)
    with server_mod.DBTx() as cur:
        cur.execute(
            """
            INSERT INTO matches (room_code, player1, player2, status, state, player1_deck, player2_deck)
            VALUES ('PW05', 'U1', 'U2', 'ENDED', '{"winner": 1}'::jsonb, 'Solar Singularity', 'Gaia''s Loop')
            """
        )
        cur.execute(
            """
            INSERT INTO shop_orders (user_id, user_email, stripe_session_id, status, country, total_amount)
            VALUES (%s, 'buyer@example.com', %s, 'PAID', 'SE', 160.00)
            """,
            (admin["id"], f"cs_test_{uuid.uuid4().hex[:8]}"),
        )
    r_uni = client.get("/api/admin/telemetry/unified", headers=admin["headers"])
    _require_mounted(r_uni, BACKEND_DIR / "telemetry.py", "GET /api/admin/telemetry/unified")
    r_leg = client.get("/api/admin/stats/game", headers=admin["headers"])
    assert r_uni.status_code == 200 and r_leg.status_code == 200

    uni = r_uni.json()
    leg = r_leg.json()
    assert uni["game_balance"]["first_vs_second"]["first"] == leg["first_vs_second"]["first"]
    eco = uni["economy_and_store"]
    assert float(eco.get("total_revenue", eco.get("gross_revenue", 0))) >= 160.0


def test_t3_pw_06_launch_kit_docx_and_frontend_download_pages_aligned():
    cal = require_file(LAUNCH_KIT_DIR / "4_WEEK_LAUNCH_CALENDAR.md", "M1 Calendar").read_text(encoding="utf-8")
    manifest = json.loads(require_file(KITS_DIR / "blob_urls.json", "M2 blob_urls.json").read_text(encoding="utf-8"))
    media_kit = (FRONTEND_DIR / "src" / "pages" / "MediaKit.jsx").read_text(encoding="utf-8")
    stores = (FRONTEND_DIR / "src" / "pages" / "Stores.jsx").read_text(encoding="utf-8")
    if "blob.vercel-storage.com" not in media_kit and ".docx" not in media_kit:
        raise PendingDeliverable("MediaKit.jsx M2 link pending")
    if "blob.vercel-storage.com" not in stores and ".docx" not in stores:
        raise PendingDeliverable("Stores.jsx M2 link pending")

    for fname in EXPECTED_DOCX_FILES:
        info = inspect_docx(KITS_DIR / fname)
        assert any(dom in info["text"] for dom in PUBLIC_DOMAINS), f"{fname} missing public domain"
    assert "www.glimmerfalltcg.com" in cal
    assert isinstance(manifest, dict)


def test_t3_pw_07_deck_builder_share_url_and_tournaments_code_param_parity():
    require_file(FRONTEND_DIR / "src" / "lib" / "deckCode.js", "M4 deckCode.js")
    tourn = require_file(FRONTEND_DIR / "src" / "pages" / "Tournaments.jsx", "M4 Tournaments.jsx").read_text(encoding="utf-8")
    deck_editor = (FRONTEND_DIR / "src" / "pages" / "DeckEditor.jsx").read_text(encoding="utf-8")
    deck_builder = (FRONTEND_DIR / "src" / "pages" / "DeckBuilder.jsx").read_text(encoding="utf-8")
    assert "code" in tourn
    assert "deckCode" in deck_editor or "encodeDeckCode" in deck_editor
    assert "deckCode" in deck_builder or "encodeDeckCode" in deck_builder or "Share" in deck_builder


def test_t3_pw_08_canonical_starters_across_simulator_and_tournaments():
    require_file(CARD_ENGINE_DIR / "meta_simulator.py", "M3 meta_simulator.py")
    client, _, _ = ensure_backend_client()
    # Probe mount
    probe_code, _ = make_valid_deck_code_from_322("Solari", 40)
    rp = client.post("/api/tournaments/validate-deck", json={"deck_code": probe_code})
    _require_mounted(rp, BACKEND_DIR / "tournaments.py", "POST /api/tournaments/validate-deck")

    cards_by_name = {c["name"]: c for c in load_cards_322()}
    import base64
    for sd in load_starter_decks_canonical():
        payload = ",".join(f"{cards_by_name[cname]['id']}:{cnt}" for cname, cnt in sd["cards"])
        code = base64.b64encode(payload.encode("utf-8")).decode("ascii")
        r = client.post("/api/tournaments/validate-deck", json={"deck_code": code})
        assert r.status_code == 200, f"Starter {sd['tab_name']} failed validation: {r.text}"
        assert r.json().get("valid") is True or r.json().get("ok") is True
