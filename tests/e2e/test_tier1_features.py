"""Tier 1: Feature Coverage E2E Tests (>= 5 tests per inventoried feature area).

Covers:
1. Phase 4 Launch Kit Markdowns (M1: 6 tests)
2. Business Plan & Press .docx Kits + Vercel Blob (M2: 6 tests)
3. 322-Card Balance & Meta Simulator (M3: 5 tests)
4. /tournaments Hub & 1-Click Deck-Code Sharing (M4: 7 tests)
5. Unified Telemetry Dashboard (M5: 5 tests)
6. English-Only, Privacy & Build Readiness Compliance (R6/R7: 5 tests)
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path
from typing import Dict, List

from e2e_support import (
    BACKEND_DIR,
    CARD_ENGINE_DIR,
    CARDS_322_PATH,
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


# ===========================================================================
# 1. Phase 4 Launch Kit Markdowns (M1) — 6 tests
# ===========================================================================

def test_t1_mk_01_launch_kit_files_present_and_nonempty():
    cal = require_file(LAUNCH_KIT_DIR / "4_WEEK_LAUNCH_CALENDAR.md", "M1 Launch Calendar")
    scripts = require_file(LAUNCH_KIT_DIR / "SHORT_FORM_VIDEO_SCRIPTS.md", "M1 Video Scripts")
    discord = require_file(LAUNCH_KIT_DIR / "DISCORD_SERVER_BLUEPRINT.md", "M1 Discord Blueprint")
    for p in (cal, scripts, discord):
        txt = p.read_text(encoding="utf-8").strip()
        assert len(txt) >= 500, f"{p.name} unexpectedly short ({len(txt)} chars)"


def test_t1_mk_02_calendar_covers_4_weeks_and_4_channels():
    cal = require_file(LAUNCH_KIT_DIR / "4_WEEK_LAUNCH_CALENDAR.md", "M1 Launch Calendar")
    txt = cal.read_text(encoding="utf-8")
    low = txt.lower()
    for wk in ("week 1", "week 2", "week 3", "week 4"):
        assert wk in low, f"Calendar missing {wk!r}"
    for channel in ("tiktok", "youtube shorts", "discord"):
        assert channel in low, f"Calendar missing channel {channel!r}"
    # Check X / Twitter-X presence as a standalone channel label
    assert re.search(r"\bx\b|\bx\s*/\s*twitter\b|twitter/x", low), "Calendar missing X channel"


def test_t1_mk_03_twelve_short_form_video_scripts():
    scripts = require_file(LAUNCH_KIT_DIR / "SHORT_FORM_VIDEO_SCRIPTS.md", "M1 Video Scripts")
    txt = scripts.read_text(encoding="utf-8")
    # Accept headings like "## Script 1", "### Script 01", "Script #1:", etc.
    script_headers = re.findall(r"(?im)^#{1,4}\s*(?:script\s*#?\s*0?(\d+)|(\d+)\.\s+)", txt)
    nums = sorted({int(a or b) for a, b in script_headers if (a or b).isdigit()})
    assert len(nums) >= 12 and all(i in nums for i in range(1, 13)), (
        f"Expected 12 numbered scripts (1..12), found {nums}"
    )
    low = txt.lower()
    for element in ("hook", "visual", "cta"):
        assert element in low, f"Scripts missing structured {element!r} sections"


def test_t1_mk_04_discord_blueprint_and_founding_collector_roles():
    discord = require_file(LAUNCH_KIT_DIR / "DISCORD_SERVER_BLUEPRINT.md", "M1 Discord Blueprint")
    txt = discord.read_text(encoding="utf-8")
    low = txt.lower()
    assert "founding collector" in low, "Discord blueprint must define Founding Collector roles"
    assert "channel" in low and ("onboarding" in low or "welcome" in low or "rules" in low), (
        "Discord blueprint must include channel & onboarding architecture"
    )
    assert "/redeem" in low or "redeem" in low or "waitlist" in low, (
        "Discord blueprint should reference collector/redeem verification flow"
    )


def test_t1_mk_05_launch_kit_public_domains_only():
    for fname in ("4_WEEK_LAUNCH_CALENDAR.md", "SHORT_FORM_VIDEO_SCRIPTS.md", "DISCORD_SERVER_BLUEPRINT.md"):
        p = require_file(LAUNCH_KIT_DIR / fname, f"M1 {fname}")
        txt = p.read_text(encoding="utf-8")
        violations = check_text_privacy_and_english(txt, f"launch_kit/{fname}")
        assert not violations, f"Privacy violations: {violations}"
        assert any(dom in txt for dom in PUBLIC_DOMAINS), (
            f"launch_kit/{fname} should reference at least one official GlimmerFall public domain"
        )


def test_t1_mk_06_launch_kit_strictly_english_only():
    non_ascii_marker = re.compile(r"\b(i18n|locale|svenska|español|français|deutsch|日本語)\b", re.IGNORECASE)
    for fname in ("4_WEEK_LAUNCH_CALENDAR.md", "SHORT_FORM_VIDEO_SCRIPTS.md", "DISCORD_SERVER_BLUEPRINT.md"):
        p = require_file(LAUNCH_KIT_DIR / fname, f"M1 {fname}")
        txt = p.read_text(encoding="utf-8")
        m = non_ascii_marker.search(txt)
        assert not m, f"Unexpected localization/non-English marker {m.group(0)!r} in {fname}"


# ===========================================================================
# 2. .docx Deliverables & Vercel Blob Links (M2) — 6 tests
# ===========================================================================

def test_t1_docx_01_generator_and_three_docx_files_exist():
    require_file(CARD_ENGINE_DIR / "generate_launch_kits_docx.py", "M2 docx generator")
    for fname in EXPECTED_DOCX_FILES:
        require_file(KITS_DIR / fname, f"M2 {fname}")


def test_t1_docx_02_press_kit_valid_ooxml_and_content():
    info = inspect_docx(KITS_DIR / "GlimmerFall_Press_Kit_OnePager.docx")
    assert info["word_count"] >= 150, f"Press Kit too short: {info['word_count']} words"
    low = info["text"].lower()
    assert "glimmerfall" in low
    assert "322" in low or "awakening" in low
    assert "www.glimmerfalltcg.com" in low


def test_t1_docx_03_lgs_wholesale_pitch_kit_valid_ooxml_and_content():
    info = inspect_docx(KITS_DIR / "GlimmerFall_LGS_Wholesale_Pitch_Kit.docx")
    assert info["word_count"] >= 150, f"LGS Pitch Kit too short: {info['word_count']} words"
    low = info["text"].lower()
    assert "glimmerfall" in low
    assert any(k in low for k in ("wholesale", "retail", "store", "lgs", "booster"))


def test_t1_docx_04_kickstarter_blueprint_valid_ooxml_and_content():
    info = inspect_docx(KITS_DIR / "GlimmerFall_Kickstarter_Campaign_Blueprint.docx")
    assert info["word_count"] >= 150, f"Kickstarter Blueprint too short: {info['word_count']} words"
    low = info["text"].lower()
    assert "glimmerfall" in low
    assert "kickstarter" in low or "campaign" in low
    assert any(k in low for k in ("tier", "pledge", "reward", "stretch", "founder"))


def test_t1_docx_05_blob_urls_manifest_and_http_200():
    blob_manifest = require_file(KITS_DIR / "blob_urls.json", "M2 Vercel Blob URLs manifest")
    data = json.loads(blob_manifest.read_text(encoding="utf-8"))
    for fname in EXPECTED_DOCX_FILES:
        entry = resolve_blob_entry(data, fname)
        assert entry, f"blob_urls.json missing entry for {fname}"
        url = entry.get("url") if isinstance(entry, dict) else str(entry)
        assert url.startswith("https://") and "blob.vercel-storage.com" in url, (
            f"Expected Vercel Blob HTTPS URL for {fname}, got {url!r}"
        )
        req = urllib.request.Request(url, method="GET", headers={"User-Agent": "GlimmerFall-E2E/1.0"})
        with urllib.request.urlopen(req, timeout=20) as resp:
            assert resp.status == 200, f"Expected HTTP 200 for {url}, got {resp.status}"
            body = resp.read(64)
            assert body.startswith(b"PK"), f"Downloaded Blob payload for {fname} is not a valid ZIP/.docx"


def test_t1_docx_06_frontend_media_kit_and_stores_download_links():
    media_kit = (FRONTEND_DIR / "src" / "pages" / "MediaKit.jsx").read_text(encoding="utf-8")
    stores = (FRONTEND_DIR / "src" / "pages" / "Stores.jsx").read_text(encoding="utf-8")
    if "Press_Kit" not in media_kit and "blob.vercel-storage.com" not in media_kit and "kits" not in media_kit.lower():
        raise PendingDeliverable("MediaKit.jsx does not yet include M2 Press Kit .docx download link")
    if "Wholesale" not in stores and "Pitch_Kit" not in stores and "blob.vercel-storage.com" not in stores:
        raise PendingDeliverable("Stores.jsx does not yet include M2 LGS Wholesale Pitch Kit .docx download link")
    assert ".docx" in media_kit or "blob.vercel-storage.com" in media_kit
    assert ".docx" in stores or "blob.vercel-storage.com" in stores


# ===========================================================================
# 3. 322-Card Balance & Meta Simulator (M3) — 5 tests
# ===========================================================================

def test_t1_sim_01_card_pool_322_and_simulator_present():
    require_file(CARD_ENGINE_DIR / "meta_simulator.py", "M3 meta_simulator.py")
    cards = load_cards_322()
    assert len(cards) == 322, f"Expected 322 cards, got {len(cards)}"
    assert {c["faction"] for c in cards} == {"Solari", "Umbri", "Terra", "Aether"}
    assert {c["card_type"] for c in cards} == {"Entity", "Rite", "Flash", "Relic"}


def test_t1_sim_02_runs_5000_plus_matches_exit_zero():
    sim = require_file(CARD_ENGINE_DIR / "meta_simulator.py", "M3 meta_simulator.py")
    with tempfile.TemporaryDirectory(prefix="gf_e2e_sim_") as tmp:
        out_json = Path(tmp) / "sim_report.json"
        proc = subprocess.run(
            [sys.executable, str(sim), "--matches", "5000", "--seed", "2026", "--output", str(out_json)],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            timeout=120,
        )
        assert proc.returncode == 0, f"Simulator exited {proc.returncode}:\n{proc.stderr}\n{proc.stdout}"
        assert len(proc.stdout.strip()) > 50, "Simulator produced empty stdout"
        assert "5000" in proc.stdout or "5,000" in proc.stdout or out_json.exists(), (
            "Simulator output did not report 5,000 matches"
        )


def test_t1_sim_03_covers_4_starter_decks_and_archetypes():
    sim = require_file(CARD_ENGINE_DIR / "meta_simulator.py", "M3 meta_simulator.py")
    with tempfile.TemporaryDirectory(prefix="gf_e2e_sim_") as tmp:
        out_json = Path(tmp) / "sim_report.json"
        proc = subprocess.run(
            [sys.executable, str(sim), "--matches", "5000", "--seed", "77", "--output", str(out_json)],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            timeout=120,
        )
        assert proc.returncode == 0, proc.stderr
        combined = proc.stdout + (out_json.read_text(encoding="utf-8") if out_json.exists() else "")
        for deck_name in EXPECTED_STARTER_DECKS:
            assert deck_name in combined, f"Simulator report missing canonical starter deck {deck_name!r}"


def test_t1_sim_04_win_rate_and_first_second_stats_math():
    sim = require_file(CARD_ENGINE_DIR / "meta_simulator.py", "M3 meta_simulator.py")
    with tempfile.TemporaryDirectory(prefix="gf_e2e_sim_") as tmp:
        out_json = Path(tmp) / "sim_report.json"
        proc = subprocess.run(
            [sys.executable, str(sim), "--matches", "5000", "--seed", "101", "--output", str(out_json)],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            timeout=120,
        )
        assert proc.returncode == 0, proc.stderr
        assert out_json.exists(), "Expected simulator JSON report via --output"
        report = json.loads(out_json.read_text(encoding="utf-8"))
        total_matches = report.get("total_matches") or report.get("matches_simulated") or 0
        assert int(total_matches) >= 5000, f"Expected >=5000 simulated matches, got {total_matches}"
        decks = report.get("decks") or report.get("deck_win_rates") or []
        assert len(decks) >= 4, f"Expected >=4 deck stats, got {len(decks)}"
        for d in decks:
            wr = float(d.get("win_rate", d.get("winRate", -1)))
            assert 0.0 <= wr <= 100.0, f"Out-of-range win rate {wr} in {d}"
        fvs = report.get("first_vs_second") or {}
        if fvs:
            p1 = float(fvs.get("first", fvs.get("p1_win_rate", 0)))
            p2 = float(fvs.get("second", fvs.get("p2_win_rate", 0)))
            assert 95.0 <= (p1 + p2) <= 105.0, f"Invalid first+second total: {p1} + {p2}"


def test_t1_sim_05_latest_summary_json_generated():
    require_file(CARD_ENGINE_DIR / "meta_simulator.py", "M3 meta_simulator.py")
    summary = require_file(CARD_ENGINE_DIR / "sim_reports" / "latest_summary.json", "M3 latest_summary.json")
    data = json.loads(summary.read_text(encoding="utf-8"))
    total = data.get("total_matches") or data.get("matches_simulated") or 0
    assert int(total) >= 5000, f"latest_summary.json must reflect >=5000 matches, got {total}"


# ===========================================================================
# 4. /tournaments Hub & 1-Click Deck-Code Sharing (M4) — 7 tests
# ===========================================================================

def test_t1_tourn_01_tables_and_list_endpoint():
    client, server_mod, _ = ensure_backend_client()
    r = client.get("/api/tournaments")
    _require_mounted(r, BACKEND_DIR / "tournaments.py", "/api/tournaments")
    assert r.status_code == 200, r.text
    assert isinstance(r.json(), (list, dict))


def test_t1_tourn_02_create_and_fetch_tournament():
    client, server_mod, _ = ensure_backend_client()
    organizer = create_user_and_token(server_mod, "TournOrg")
    r_create = client.post(
        "/api/tournaments",
        json={
            "title": "Awakening Open Qualifier",
            "format": "Swiss",
            "max_players": 8,
            "entry_fee_glimmer": 0,
            "prize_pool_glimmer": 500,
            "description": "40-card Awakening constructed Swiss event.",
        },
        headers=organizer["headers"],
    )
    _require_mounted(r_create, BACKEND_DIR / "tournaments.py", "POST /api/tournaments")
    assert r_create.status_code in (200, 201), r_create.text
    created = r_create.json()
    tid = created.get("id") or created.get("tournament", {}).get("id")
    assert tid, f"Missing tournament id in response: {created}"

    r_get = client.get(f"/api/tournaments/{tid}")
    assert r_get.status_code == 200, r_get.text
    detail = r_get.json()
    t_obj = detail.get("tournament", detail)
    assert t_obj["title"] == "Awakening Open Qualifier"


def test_t1_tourn_03_validate_deck_code_endpoint():
    client, _, _ = ensure_backend_client()
    code, _ = make_valid_deck_code_from_322("Solari", 40)
    r = client.post("/api/tournaments/validate-deck", json={"deck_code": code})
    _require_mounted(r, BACKEND_DIR / "tournaments.py", "POST /api/tournaments/validate-deck")
    assert r.status_code == 200, r.text
    body = r.json()
    assert body.get("valid") is True or body.get("ok") is True, body
    assert int(body.get("total_cards", body.get("totalCards", 0))) == 40


def test_t1_tourn_04_register_with_deck_code_and_expose_shareable_code():
    client, server_mod, _ = ensure_backend_client()
    org = create_user_and_token(server_mod, "OrgShare")
    p1 = create_user_and_token(server_mod, "PlayerOne")
    rt = client.post(
        "/api/tournaments",
        json={"title": "Deck Share Cup", "format": "Swiss", "max_players": 4},
        headers=org["headers"],
    )
    _require_mounted(rt, BACKEND_DIR / "tournaments.py", "POST /api/tournaments")
    assert rt.status_code in (200, 201), rt.text
    tid = rt.json().get("id") or rt.json().get("tournament", {}).get("id")

    code, _ = make_valid_deck_code_from_322("Umbri", 40)
    rr = client.post(
        f"/api/tournaments/{tid}/register",
        json={"deck_name": "Veil Control", "deck_code": code},
        headers=p1["headers"],
    )
    assert rr.status_code in (200, 201), rr.text

    detail = client.get(f"/api/tournaments/{tid}").json()
    participants = detail.get("participants", [])
    returned_codes = [p.get("deck_code") for p in participants if p.get("deck_code")]
    assert returned_codes, f"Shareable deck_code missing from tournament participants: {participants}"
    rv = client.post("/api/tournaments/validate-deck", json={"deck_code": returned_codes[0]})
    assert rv.status_code == 200 and rv.json().get("valid") is True
    assert int(rv.json().get("total_cards", 0)) == 40


def test_t1_tourn_05_start_and_report_match_updates_standings():
    client, server_mod, _ = ensure_backend_client()
    org = create_user_and_token(server_mod, "OrgBracket")
    p1 = create_user_and_token(server_mod, "DuellistA")
    p2 = create_user_and_token(server_mod, "DuellistB")

    rt = client.post(
        "/api/tournaments",
        json={"title": "Two-Player Showdown", "format": "Swiss", "max_players": 4},
        headers=org["headers"],
    )
    _require_mounted(rt, BACKEND_DIR / "tournaments.py", "POST /api/tournaments")
    tid = rt.json().get("id") or rt.json().get("tournament", {}).get("id")

    c1, _ = make_valid_deck_code_from_322("Solari", 40)
    c2, _ = make_valid_deck_code_from_322("Aether", 40)
    assert client.post(f"/api/tournaments/{tid}/register", json={"deck_name": "Sun", "deck_code": c1}, headers=p1["headers"]).status_code in (200, 201)
    assert client.post(f"/api/tournaments/{tid}/register", json={"deck_name": "Sky", "deck_code": c2}, headers=p2["headers"]).status_code in (200, 201)

    rs = client.post(f"/api/tournaments/{tid}/start", headers=org["headers"])
    assert rs.status_code == 200, rs.text

    detail = client.get(f"/api/tournaments/{tid}").json()
    matches = detail.get("matches", [])
    assert len(matches) >= 1, f"Expected pairings after start, got {detail}"
    m0 = matches[0]
    winner_id = m0["player1_id"]
    rep = client.post(
        f"/api/tournaments/{tid}/matches/{m0['id']}/report",
        json={"winner_id": winner_id, "score_text": "2-0"},
        headers=org["headers"],
    )
    assert rep.status_code == 200, rep.text

    after = client.get(f"/api/tournaments/{tid}").json()
    winner_row = next(p for p in after["participants"] if p["id"] == winner_id)
    assert int(winner_row["wins"]) >= 1 and int(winner_row["points"]) > 0


def test_t1_tourn_06_frontend_deck_code_js_roundtrip():
    require_file(FRONTEND_DIR / "src" / "lib" / "deckCode.js", "M4 deckCode.js")
    cards = load_cards_322()
    _, entries = make_valid_deck_code_from_322("Terra", 40)
    enc = run_deck_code_node("encode", {"entries": entries})
    code = enc["code"]
    assert isinstance(code, str) and len(code) > 10
    dec = run_deck_code_node("decode", {"code": code, "catalog": cards})
    result = dec["result"]
    assert int(result["totalCards"]) == 40, result
    assert len(result.get("errors") or []) == 0, result


def test_t1_tourn_07_frontend_tournaments_route_and_deck_sharing_ui():
    tourn_page = require_file(FRONTEND_DIR / "src" / "pages" / "Tournaments.jsx", "M4 Tournaments.jsx")
    app_js = (FRONTEND_DIR / "src" / "App.js").read_text(encoding="utf-8")
    assert "/tournaments" in app_js and "Tournaments" in app_js, "App.js missing /tournaments route"
    t_txt = tourn_page.read_text(encoding="utf-8")
    assert "deckCode" in t_txt or "code" in t_txt
    deck_editor = (FRONTEND_DIR / "src" / "pages" / "DeckEditor.jsx").read_text(encoding="utf-8")
    assert "Share" in deck_editor or "share" in deck_editor


# ===========================================================================
# 5. Unified Telemetry Dashboard (M5) — 5 tests
# ===========================================================================

def test_t1_telem_01_unified_endpoint_mounted_and_returns_5_sections():
    client, server_mod, _ = ensure_backend_client()
    admin = create_user_and_token(server_mod, "TelemAdmin", is_admin=True)
    r = client.get("/api/admin/telemetry/unified", headers=admin["headers"])
    _require_mounted(r, BACKEND_DIR / "telemetry.py", "GET /api/admin/telemetry/unified")
    assert r.status_code == 200, r.text
    data = r.json()
    for sec in ("game_balance", "acquisition_and_community", "economy_and_store", "tournaments"):
        assert sec in data, f"Unified telemetry missing section {sec!r}: {list(data.keys())}"
    assert "meta_simulator_snapshot" in data


def test_t1_telem_02_game_balance_and_legacy_stats_compatibility():
    client, server_mod, _ = ensure_backend_client()
    admin = create_user_and_token(server_mod, "TelemBal", is_admin=True)
    with server_mod.DBTx() as cur:
        cur.execute(
            """
            INSERT INTO matches (room_code, player1, player2, status, state, player1_deck, player2_deck)
            VALUES
              ('E2E1', 'Alice', 'Bob', 'ENDED', '{"winner": 1}'::jsonb, 'Solar Singularity', 'The Graveglass Veil'),
              ('E2E2', 'Cara', 'Dan', 'ENDED', '{"winner": 2}'::jsonb, 'Fractured Continuum', 'Gaia''s Loop')
            """
        )
    r_uni = client.get("/api/admin/telemetry/unified", headers=admin["headers"])
    _require_mounted(r_uni, BACKEND_DIR / "telemetry.py", "GET /api/admin/telemetry/unified")
    assert r_uni.status_code == 200, r_uni.text
    gb = r_uni.json()["game_balance"]
    assert int(gb.get("total_matches", 0)) >= 2
    r_leg = client.get("/api/admin/stats/game", headers=admin["headers"])
    assert r_leg.status_code == 200
    assert "deck_win_rates" in r_leg.json() and "first_vs_second" in r_leg.json()


def test_t1_telem_03_acquisition_waitlist_and_redemption_metrics():
    client, server_mod, _ = ensure_backend_client()
    admin = create_user_and_token(server_mod, "TelemAcq", is_admin=True)
    r = client.get("/api/admin/telemetry/unified", headers=admin["headers"])
    _require_mounted(r, BACKEND_DIR / "telemetry.py", "GET /api/admin/telemetry/unified")
    assert r.status_code == 200, r.text
    acq = r.json()["acquisition_and_community"]
    assert "total_users" in acq
    assert "waitlist" in acq or "collector_waitlist" in acq or "waitlist_signups" in acq
    assert "redemption" in acq or "redemption_codes" in acq or "codes_issued" in acq


def test_t1_telem_04_economy_and_tournaments_metrics():
    client, server_mod, _ = ensure_backend_client()
    admin = create_user_and_token(server_mod, "TelemEco", is_admin=True)
    r = client.get("/api/admin/telemetry/unified", headers=admin["headers"])
    _require_mounted(r, BACKEND_DIR / "telemetry.py", "GET /api/admin/telemetry/unified")
    assert r.status_code == 200, r.text
    body = r.json()
    assert isinstance(body["economy_and_store"], dict)
    assert isinstance(body["tournaments"], dict)


def test_t1_telem_05_frontend_unified_telemetry_pages_and_routes():
    comp = require_file(FRONTEND_DIR / "src" / "components" / "UnifiedTelemetry.jsx", "M5 UnifiedTelemetry.jsx")
    page = require_file(FRONTEND_DIR / "src" / "pages" / "Telemetry.jsx", "M5 Telemetry.jsx")
    app_js = (FRONTEND_DIR / "src" / "App.js").read_text(encoding="utf-8")
    assert "/telemetry" in app_js and "Telemetry" in app_js, "App.js missing /telemetry route"
    dash = (FRONTEND_DIR / "src" / "pages" / "Dashboard.jsx").read_text(encoding="utf-8")
    assert "UnifiedTelemetry" in dash or "telemetry/unified" in dash
    assert len(comp.read_text(encoding="utf-8")) > 200 and len(page.read_text(encoding="utf-8")) > 100


# ===========================================================================
# 6. English-Only, Privacy & Build Compliance (R6 / R7) — 5 tests
# ===========================================================================

def test_t1_comp_01_zero_i18n_bundles_or_locales_directories():
    forbidden_dirs = [
        FRONTEND_DIR / "src" / "locales",
        FRONTEND_DIR / "src" / "i18n",
        FRONTEND_DIR / "public" / "locales",
        BACKEND_DIR / "locales",
    ]
    for d in forbidden_dirs:
        assert not d.exists(), f"Prohibited localization directory found (R6 English-only): {d}"
    pkg = json.loads((FRONTEND_DIR / "package.json").read_text(encoding="utf-8"))
    deps = {**pkg.get("dependencies", {}), **pkg.get("devDependencies", {})}
    for bad_dep in ("i18next", "react-i18next", "react-intl", "@lingui/core", "lingui"):
        assert bad_dep not in deps, f"Prohibited i18n dependency {bad_dep!r} in frontend/package.json"


def test_t1_comp_02_core_pages_strictly_english_only():
    targets = [
        FRONTEND_DIR / "src" / "pages" / "Cards.jsx",
        FRONTEND_DIR / "src" / "pages" / "Dashboard.jsx",
    ]
    for opt in (
        FRONTEND_DIR / "src" / "pages" / "Tournaments.jsx",
        FRONTEND_DIR / "src" / "pages" / "Telemetry.jsx",
        FRONTEND_DIR / "src" / "components" / "UnifiedTelemetry.jsx",
    ):
        if opt.exists():
            targets.append(opt)
    for p in targets:
        txt = p.read_text(encoding="utf-8")
        assert not re.search(r"\buseTranslation\b|\bi18next\b|\bFormattedMessage\b", txt), (
            f"i18n hook found in {p.name} (violates R6 English-only)"
        )


def test_t1_comp_03_zero_private_repo_or_github_urls_in_source():
    from e2e_support import PRIVACY_FORBIDDEN_PATTERNS
    scan_roots = [FRONTEND_DIR / "src", LAUNCH_KIT_DIR, KITS_DIR]
    violations: List[str] = []
    for root in scan_roots:
        if not root.exists():
            continue
        for f in root.rglob("*"):
            if f.is_file() and f.suffix in (".js", ".jsx", ".ts", ".tsx", ".md", ".json", ".txt"):
                violations.extend(check_text_privacy_and_english(f.read_text(encoding="utf-8", errors="ignore"), str(f.relative_to(REPO_ROOT))))
    for pyf in list(BACKEND_DIR.glob("*.py")) + [
        CARD_ENGINE_DIR / p for p in ("meta_simulator.py", "generate_launch_kits_docx.py")
        if (CARD_ENGINE_DIR / p).exists()
    ]:
        violations.extend(check_text_privacy_and_english(pyf.read_text(encoding="utf-8", errors="ignore"), str(pyf.relative_to(REPO_ROOT))))
    blob_uploader = CARD_ENGINE_DIR / "upload_kits_blob.py"
    if blob_uploader.exists():
        txt = blob_uploader.read_text(encoding="utf-8", errors="ignore")
        for pat in PRIVACY_FORBIDDEN_PATTERNS:
            m = pat.search(txt)
            if m:
                violations.append(f"card_engine/upload_kits_blob.py: prohibited privacy pattern {m.group(0)!r}")
    assert not violations, "Privacy/path violations:\n" + "\n".join(violations)


def test_t1_comp_04_public_domains_whitelist_enforced():
    for fname in ("4_WEEK_LAUNCH_CALENDAR.md", "SHORT_FORM_VIDEO_SCRIPTS.md", "DISCORD_SERVER_BLUEPRINT.md"):
        p = LAUNCH_KIT_DIR / fname
        if not p.exists():
            continue
        txt = p.read_text(encoding="utf-8")
        urls = re.findall(r"https?://([A-Za-z0-9.-]+)", txt)
        for host in urls:
            if "glimmerfall" in host.lower():
                assert host in PUBLIC_DOMAINS, f"Non-standard glimmerfall host {host!r} in {fname}"


def test_t1_comp_05_app_js_imports_resolve_cleanly():
    app_js = (FRONTEND_DIR / "src" / "App.js").read_text(encoding="utf-8")
    imports = re.findall(r'from\s+["\']@/([^"\']+)["\']', app_js)
    assert len(imports) >= 10
    for imp in imports:
        base = FRONTEND_DIR / "src" / imp
        resolved = any(
            cand.exists()
            for cand in (base, base.with_suffix(".js"), base.with_suffix(".jsx"), base / "index.js", base / "index.jsx")
        )
        assert resolved, f"Unresolved @/{imp} import in frontend/src/App.js"
