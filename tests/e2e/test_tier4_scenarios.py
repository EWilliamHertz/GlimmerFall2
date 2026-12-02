"""Tier 4: Real-World End-to-End Application Scenarios (6 comprehensive user/operator flows).

1. Launch Day Content & Press Kit Operator Flow
2. LGS Wholesale Store Buyer Flow
3. Full 4-Player Tournament Lifecycle with 1-Click Deck-Code Sharing
4. Pre-Print 5,000+ Match Meta & Balance Audit Flow
5. Admin Unified Telemetry & Physical-to-Digital Funnel Audit Flow
6. Release Candidate English-Only, Privacy & Build Readiness Flow
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
import tempfile
import urllib.request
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
    check_text_privacy_and_english,
    create_user_and_token,
    ensure_backend_client,
    inspect_docx,
    load_cards_322,
    make_valid_deck_code_from_322,
    require_file,
    resolve_blob_entry,
    run_deck_code_node,
)


def _require_mounted(resp, module_path: Path, label: str) -> None:
    if resp.status_code == 404 and not module_path.exists():
        raise PendingDeliverable(f"Endpoint not mounted yet ({label}); missing {module_path.relative_to(REPO_ROOT)}")


def test_t4_sc_01_launch_day_content_and_press_kit_operator_flow():
    """Verify full Phase 4 launch kit + Press Kit .docx + Blob HTTP 200 + MediaKit link."""
    cal = require_file(LAUNCH_KIT_DIR / "4_WEEK_LAUNCH_CALENDAR.md", "M1 Calendar").read_text(encoding="utf-8")
    scripts = require_file(LAUNCH_KIT_DIR / "SHORT_FORM_VIDEO_SCRIPTS.md", "M1 Scripts").read_text(encoding="utf-8")
    discord = require_file(LAUNCH_KIT_DIR / "DISCORD_SERVER_BLUEPRINT.md", "M1 Discord").read_text(encoding="utf-8")

    # Calendar covers 4 weeks and 4 platforms
    for wk in ("week 1", "week 2", "week 3", "week 4"):
        assert wk in cal.lower()
    for ch in ("tiktok", "youtube shorts", "discord"):
        assert ch in cal.lower()

    # 12 scripts in 15-30s range
    blocks = [
        b for b in re.split(r"(?im)(?=^#{1,4}\s*script\s*#?\s*\d+)", scripts)
        if re.match(r"(?im)^#{1,4}\s*script\s*#?\s*\d+", b.strip())
    ]
    assert len(blocks) >= 12

    # Founding Collector roles in Discord
    assert "founding collector" in discord.lower()

    # Press Kit .docx valid + Blob URL HTTP 200 + MediaKit.jsx wired
    press_info = inspect_docx(KITS_DIR / "GlimmerFall_Press_Kit_OnePager.docx")
    assert press_info["word_count"] >= 150
    manifest = json.loads(require_file(KITS_DIR / "blob_urls.json", "M2 blob_urls.json").read_text(encoding="utf-8"))
    press_entry = resolve_blob_entry(manifest, "GlimmerFall_Press_Kit_OnePager.docx")
    assert press_entry
    press_url = press_entry["url"] if isinstance(press_entry, dict) else str(press_entry)
    with urllib.request.urlopen(urllib.request.Request(press_url, method="GET"), timeout=20) as resp:
        assert resp.status == 200
        assert resp.read(4).startswith(b"PK")

    media_kit = (FRONTEND_DIR / "src" / "pages" / "MediaKit.jsx").read_text(encoding="utf-8")
    if "Press_Kit" not in media_kit and "blob.vercel-storage.com" not in media_kit:
        raise PendingDeliverable("MediaKit.jsx Press Kit download link not yet landed")


def test_t4_sc_02_lgs_wholesale_and_kickstarter_buyer_flow():
    """Simulate LGS partner reviewing /stores and downloading Pitch Kit + Kickstarter Blueprint."""
    lgs_info = inspect_docx(KITS_DIR / "GlimmerFall_LGS_Wholesale_Pitch_Kit.docx")
    ks_info = inspect_docx(KITS_DIR / "GlimmerFall_Kickstarter_Campaign_Blueprint.docx")
    assert lgs_info["word_count"] >= 150 and ks_info["word_count"] >= 150
    assert any(k in lgs_info["text"].lower() for k in ("wholesale", "margin", "case", "booster"))
    assert any(k in ks_info["text"].lower() for k in ("kickstarter", "pledge", "reward", "campaign"))

    manifest = json.loads(require_file(KITS_DIR / "blob_urls.json", "M2 blob_urls.json").read_text(encoding="utf-8"))
    for fname in ("GlimmerFall_LGS_Wholesale_Pitch_Kit.docx", "GlimmerFall_Kickstarter_Campaign_Blueprint.docx"):
        entry = resolve_blob_entry(manifest, fname)
        assert entry
        url = entry["url"] if isinstance(entry, dict) else str(entry)
        with urllib.request.urlopen(urllib.request.Request(url, method="GET"), timeout=20) as resp:
            assert resp.status == 200
            assert resp.read(4).startswith(b"PK")

    stores = (FRONTEND_DIR / "src" / "pages" / "Stores.jsx").read_text(encoding="utf-8")
    if "Wholesale" not in stores and "Pitch_Kit" not in stores and "blob.vercel-storage.com" not in stores:
        raise PendingDeliverable("Stores.jsx LGS Wholesale Pitch Kit download link not yet landed")


def test_t4_sc_03_full_4_player_tournament_lifecycle_with_deck_sharing():
    """End-to-end 4-player Swiss/Bracket tournament from JS deck encoding through final standings."""
    require_file(FRONTEND_DIR / "src" / "lib" / "deckCode.js", "M4 deckCode.js")
    client, server_mod, _ = ensure_backend_client()

    organizer = create_user_and_token(server_mod, "SC03Org")
    rt = client.post(
        "/api/tournaments",
        json={
            "title": "Awakening Launch Grand Prix",
            "format": "Swiss",
            "max_players": 4,
            "prize_pool_glimmer": 1000,
        },
        headers=organizer["headers"],
    )
    _require_mounted(rt, BACKEND_DIR / "tournaments.py", "POST /api/tournaments")
    assert rt.status_code in (200, 201), rt.text
    tid = rt.json().get("id") or rt.json().get("tournament", {}).get("id")

    factions = ["Solari", "Umbri", "Terra", "Aether"]
    players = []
    for idx, fac in enumerate(factions):
        pl = create_user_and_token(server_mod, f"SC03_{fac}")
        _, entries = make_valid_deck_code_from_322(fac, 40)
        code = run_deck_code_node("encode", {"entries": entries})["code"]
        rv = client.post("/api/tournaments/validate-deck", json={"deck_code": code})
        assert rv.status_code == 200
        rr = client.post(
            f"/api/tournaments/{tid}/register",
            json={"deck_name": f"{fac} Constructed", "deck_code": code},
            headers=pl["headers"],
        )
        assert rr.status_code in (200, 201), rr.text
        players.append((pl, code))

    rs = client.post(f"/api/tournaments/{tid}/start", headers=organizer["headers"])
    assert rs.status_code == 200, rs.text

    # Play out all generated rounds until tournament has completed matches & standings
    for _round_guard in range(4):
        detail = client.get(f"/api/tournaments/{tid}").json()
        pending = [m for m in detail.get("matches", []) if m.get("status") == "pending"]
        if not pending:
            break
        for m in pending:
            rep = client.post(
                f"/api/tournaments/{tid}/matches/{m['id']}/report",
                json={"winner_id": m["player1_id"], "score_text": "2-0"},
                headers=organizer["headers"],
            )
            assert rep.status_code == 200, rep.text

    final_detail = client.get(f"/api/tournaments/{tid}").json()
    participants = final_detail["participants"]
    assert len(participants) == 4
    # Every participant has a valid shareable 40-card deck_code
    for p in participants:
        dcode = p.get("deck_code")
        assert dcode
        rval = client.post("/api/tournaments/validate-deck", json={"deck_code": dcode})
        assert rval.status_code == 200 and int(rval.json().get("total_cards", 0)) == 40
    # At least one player accumulated wins & points
    assert max(int(p.get("points", 0)) for p in participants) >= 1


def test_t4_sc_04_pre_print_5000_match_balance_audit_flow():
    """Run headless 5,000+ match simulator and verify balance summary surfaces in telemetry."""
    sim = require_file(CARD_ENGINE_DIR / "meta_simulator.py", "M3 meta_simulator.py")
    with tempfile.TemporaryDirectory(prefix="gf_e2e_sc04_") as tmp:
        out_json = Path(tmp) / "audit_5000.json"
        proc = subprocess.run(
            [sys.executable, str(sim), "--matches", "5000", "--seed", "202612", "--output", str(out_json)],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            timeout=120,
        )
        assert proc.returncode == 0, proc.stderr
        report = json.loads(out_json.read_text(encoding="utf-8"))
        assert int(report.get("total_matches", report.get("matches_simulated", 0))) >= 5000
        decks = report.get("decks") or report.get("deck_win_rates") or []
        names = " ".join(str(d) for d in decks)
        for sname in EXPECTED_STARTER_DECKS:
            assert sname in names, f"Pre-print audit missing {sname}"

    client, server_mod, _ = ensure_backend_client()
    admin = create_user_and_token(server_mod, "SC04Admin", is_admin=True)
    rt = client.get("/api/admin/telemetry/unified", headers=admin["headers"])
    _require_mounted(rt, BACKEND_DIR / "telemetry.py", "GET /api/admin/telemetry/unified")
    assert rt.status_code == 200
    assert rt.json().get("meta_simulator_snapshot") is not None


def test_t4_sc_05_admin_telemetry_and_physical_to_digital_funnel_flow():
    """Simulate full funnel: user + waitlist + physical code redeem + shop order + match + tournament -> telemetry."""
    client, server_mod, _ = ensure_backend_client()
    admin = create_user_and_token(server_mod, "SC05Admin", is_admin=True)
    buyer = create_user_and_token(server_mod, "SC05Buyer", referral_source="YouTube Shorts")

    # 1. Waitlist reservation
    rw = client.post(
        "/api/waitlist",
        json={"email": f"sc05_{uuid.uuid4().hex[:8]}@example.com", "interest_tier": "founder_box", "quantity": 3, "source": "launch_kit"},
    )
    assert rw.status_code == 200

    # 2. Physical code batch generate + redeem
    rg = client.post("/api/admin/redeem/generate", json={"product_type": "starter_deck", "quantity": 2}, headers=admin["headers"])
    assert rg.status_code == 200
    code = rg.json()["codes"][0]["code"]
    rr = client.post("/api/redeem", json={"code": code}, headers=buyer["headers"])
    assert rr.status_code == 200

    # 3. Paid shop order + ended match
    with server_mod.DBTx() as cur:
        cur.execute(
            "INSERT INTO shop_orders (user_id, user_email, stripe_session_id, status, country, total_amount) VALUES (%s, %s, %s, 'PAID', 'US', 80.00)",
            (buyer["id"], buyer["email"], f"cs_sc05_{uuid.uuid4().hex[:8]}"),
        )
        cur.execute(
            "INSERT INTO matches (room_code, player1, player2, status, state, player1_deck, player2_deck) VALUES ('SC05', %s, 'GlimmerBot', 'ENDED', '{\"winner\": 1}'::jsonb, 'Solar Singularity', 'Gaia''s Loop')",
            (buyer["nickname"],),
        )

    # 4. Tournament creation
    rt_create = client.post("/api/tournaments", json={"title": "SC05 Funnel Cup", "format": "Swiss", "max_players": 4}, headers=admin["headers"])
    _require_mounted(rt_create, BACKEND_DIR / "tournaments.py", "POST /api/tournaments")

    # 5. Admin audits unified telemetry
    r_tel = client.get("/api/admin/telemetry/unified", headers=admin["headers"])
    _require_mounted(r_tel, BACKEND_DIR / "telemetry.py", "GET /api/admin/telemetry/unified")
    assert r_tel.status_code == 200
    payload = r_tel.json()
    assert payload["game_balance"]["total_matches"] >= 1
    assert float(payload["economy_and_store"].get("total_revenue", payload["economy_and_store"].get("gross_revenue", 0))) >= 80.0
    assert int(payload["tournaments"].get("total_tournaments", 0)) >= 1
    # Verify strictly English-only telemetry keys & values
    assert not re.search(r"i18n|svenska|español|français", json.dumps(payload), re.IGNORECASE)


def test_t4_sc_06_release_candidate_privacy_english_and_workspace_hygiene():
    """Verify full release candidate compliance across deliverables, routes, and /home cleanliness."""
    # Check backend FastAPI app health & card catalog
    client, _, _ = ensure_backend_client()
    r_cards = client.get("/api/cards")
    assert r_cards.status_code == 200 and len(r_cards.json()) == 322

    # Check frontend App.js routes include /tournaments and /telemetry (once M4/M5 land)
    app_js = (FRONTEND_DIR / "src" / "App.js").read_text(encoding="utf-8")
    if "/tournaments" not in app_js:
        raise PendingDeliverable("App.js missing /tournaments route (M4)")
    if "/telemetry" not in app_js:
        raise PendingDeliverable("App.js missing /telemetry route (M5)")

    # Privacy & English-only sweep across all deliverables
    violations = []
    for root in (LAUNCH_KIT_DIR, KITS_DIR, FRONTEND_DIR / "src"):
        if not root.exists():
            continue
        for f in root.rglob("*"):
            if f.is_file() and f.suffix in (".md", ".json", ".js", ".jsx", ".txt"):
                violations.extend(check_text_privacy_and_english(f.read_text(encoding="utf-8", errors="ignore"), str(f.relative_to(REPO_ROOT))))
    for fname in EXPECTED_DOCX_FILES:
        p = KITS_DIR / fname
        if p.exists():
            info = inspect_docx(p)
            violations.extend(check_text_privacy_and_english(info["text"], f"kits/{fname}"))
    assert not violations, "Release compliance violations:\n" + "\n".join(violations)
    assert not (FRONTEND_DIR / "build").exists(), "frontend/build must be cleaned up (builds run in /tmp)"
