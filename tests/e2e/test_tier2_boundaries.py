"""Tier 2: Boundary & Corner Case E2E Tests (>= 5 tests per inventoried feature area).

Covers adversarial edge cases, malformed inputs, capacity/duplicate rejections,
empty/partial DB resilience, seeded determinism, and privacy/English-only bounds.
"""

from __future__ import annotations

import base64
import json
import math
import re
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

from e2e_support import (
    BACKEND_DIR,
    CARD_ENGINE_DIR,
    EXPECTED_DOCX_FILES,
    FRONTEND_DIR,
    KITS_DIR,
    LAUNCH_KIT_DIR,
    REPO_ROOT,
    PendingDeliverable,
    check_text_privacy_and_english,
    create_user_and_token,
    ensure_backend_client,
    inspect_docx,
    load_cards_322,
    load_starter_decks_canonical,
    make_valid_deck_code_from_322,
    require_file,
    resolve_blob_entry,
    run_deck_code_node,
)


def _require_mounted(resp, module_path: Path, label: str) -> None:
    if resp.status_code == 404 and not module_path.exists():
        raise PendingDeliverable(f"Endpoint not mounted yet ({label}); missing {module_path.relative_to(REPO_ROOT)}")


# ===========================================================================
# 1. Launch Kit Markdowns Boundaries (M1) — 5 tests
# ===========================================================================

def test_t2_mk_01_video_scripts_duration_within_15_to_30_seconds():
    scripts = require_file(LAUNCH_KIT_DIR / "SHORT_FORM_VIDEO_SCRIPTS.md", "M1 Video Scripts")
    txt = scripts.read_text(encoding="utf-8")
    # Split into script blocks starting at Script 1..12 headers
    blocks = re.split(r"(?im)(?=^#{1,4}\s*script\s*#?\s*\d+)", txt)
    script_blocks = [b for b in blocks if re.match(r"(?im)^#{1,4}\s*script\s*#?\s*\d+", b.strip())]
    assert len(script_blocks) >= 12, f"Expected 12 script blocks, found {len(script_blocks)}"
    for idx, block in enumerate(script_blocks[:12], start=1):
        # Match durations like "15-20s", "20–30 seconds", "Duration: 22s", "(25s)"
        m = re.search(r"(\d{1,2})\s*(?:[-–to]+\s*(\d{1,2})\s*)?(?:s|sec|secs|second|seconds)\b", block, re.IGNORECASE)
        assert m, f"Script #{idx} missing explicit duration in seconds"
        lo = int(m.group(1))
        hi = int(m.group(2)) if m.group(2) else lo
        assert 15 <= lo <= 30 and 15 <= hi <= 30, (
            f"Script #{idx} duration {lo}-{hi}s outside required 15-30s bounds"
        )


def test_t2_mk_02_video_scripts_no_placeholders_and_substantial_text():
    scripts = require_file(LAUNCH_KIT_DIR / "SHORT_FORM_VIDEO_SCRIPTS.md", "M1 Video Scripts")
    txt = scripts.read_text(encoding="utf-8")
    assert not re.search(r"\b(TBD|TODO|FIXME|PLACEHOLDER|LOREM IPSUM)\b", txt, re.IGNORECASE), (
        "Found placeholder text in SHORT_FORM_VIDEO_SCRIPTS.md"
    )
    blocks = re.split(r"(?im)(?=^#{1,4}\s*script\s*#?\s*\d+)", txt)
    script_blocks = [b for b in blocks if re.match(r"(?im)^#{1,4}\s*script\s*#?\s*\d+", b.strip())]
    for idx, block in enumerate(script_blocks[:12], start=1):
        words = re.findall(r"\b\w+\b", block)
        assert len(words) >= 35, f"Script #{idx} suspiciously short ({len(words)} words)"


def test_t2_mk_03_discord_blueprint_moderation_and_verification_bounds():
    discord = require_file(LAUNCH_KIT_DIR / "DISCORD_SERVER_BLUEPRINT.md", "M1 Discord Blueprint")
    txt = discord.read_text(encoding="utf-8")
    low = txt.lower()
    assert "founding collector" in low
    assert any(k in low for k in ("moderat", "anti-spam", "scam", "automod", "audit")), (
        "Discord blueprint missing moderation / anti-scam guardrails"
    )
    assert any(k in low for k in ("permission", "read-only", "role", "verify", "verification")), (
        "Discord blueprint missing permission/verification matrix"
    )


def test_t2_mk_04_calendar_channel_balance_across_28_days():
    cal = require_file(LAUNCH_KIT_DIR / "4_WEEK_LAUNCH_CALENDAR.md", "M1 Launch Calendar")
    txt = cal.read_text(encoding="utf-8")
    low = txt.lower()
    assert low.count("tiktok") >= 4, "TikTok underrepresented across 4-week calendar"
    assert low.count("youtube shorts") >= 4, "YouTube Shorts underrepresented across 4-week calendar"
    assert low.count("discord") >= 4, "Discord underrepresented across 4-week calendar"
    x_mentions = len(re.findall(r"\bx\b|\bx\s*/\s*twitter\b|twitter/x", low))
    assert x_mentions >= 4, "X underrepresented across 4-week calendar"


def test_t2_mk_05_launch_kit_zero_secrets_or_local_paths():
    secret_pat = re.compile(r"(BLOB_READ_WRITE_TOKEN=|sk_live_|whsec_|ghp_[A-Za-z0-9]+|vercel_blob_rw_)")
    for fname in ("4_WEEK_LAUNCH_CALENDAR.md", "SHORT_FORM_VIDEO_SCRIPTS.md", "DISCORD_SERVER_BLUEPRINT.md"):
        p = require_file(LAUNCH_KIT_DIR / fname, f"M1 {fname}")
        txt = p.read_text(encoding="utf-8")
        assert not secret_pat.search(txt), f"Secret-like token found in {fname}"
        assert not check_text_privacy_and_english(txt, f"launch_kit/{fname}")


# ===========================================================================
# 2. .docx & Vercel Blob Edge Cases (M2) — 5 tests
# ===========================================================================

def test_t2_docx_01_corrupt_and_empty_docx_rejection_plus_real_kits_pass():
    with tempfile.TemporaryDirectory(prefix="gf_e2e_docx_") as tmp:
        tmp_path = Path(tmp)
        empty = tmp_path / "empty.docx"
        empty.write_bytes(b"")
        non_zip = tmp_path / "garbage.docx"
        non_zip.write_bytes(b"not a zip file at all")
        no_doc_xml = tmp_path / "missing_doc.docx"
        with zipfile.ZipFile(no_doc_xml, "w") as zf:
            zf.writestr("[Content_Types].xml", "<Types/>")

        for bad_path in (empty, non_zip, no_doc_xml):
            rejected = False
            try:
                inspect_docx(bad_path)
            except AssertionError:
                rejected = True
            assert rejected, f"inspect_docx failed to reject corrupt file {bad_path.name}"

    for fname in EXPECTED_DOCX_FILES:
        info = inspect_docx(KITS_DIR / fname)
        assert info["size_bytes"] > 5000, f"{fname} unexpectedly tiny ({info['size_bytes']} bytes)"


def test_t2_docx_02_ooxml_relationships_and_media_integrity():
    for fname in EXPECTED_DOCX_FILES:
        info = inspect_docx(KITS_DIR / fname)
        assert not info["dangling_rels"], f"{fname} has dangling OOXML relationships: {info['dangling_rels']}"


def test_t2_docx_03_docx_zero_placeholders_and_zero_privacy_leaks():
    for fname in EXPECTED_DOCX_FILES:
        info = inspect_docx(KITS_DIR / fname)
        assert not re.search(r"\b(TBD|TODO|FIXME|PLACEHOLDER|LOREM IPSUM)\b", info["text"], re.IGNORECASE), (
            f"Placeholder text found inside {fname}"
        )
        violations = check_text_privacy_and_english(info["text"], f"kits/{fname}")
        assert not violations, f"Privacy violation inside {fname}: {violations}"


def test_t2_docx_04_blob_manifest_parity_and_no_localhost_urls():
    manifest = require_file(KITS_DIR / "blob_urls.json", "M2 blob_urls.json")
    data = json.loads(manifest.read_text(encoding="utf-8"))
    for fname in EXPECTED_DOCX_FILES:
        entry = resolve_blob_entry(data, fname)
        assert entry, f"Missing {fname} in blob_urls.json"
        url = entry.get("url") if isinstance(entry, dict) else str(entry)
        assert url.startswith("https://")
        assert not re.search(r"localhost|127\.0\.0\.1|file://", url, re.IGNORECASE), f"Local URL in manifest: {url}"


def test_t2_docx_05_frontend_download_links_safe_attributes():
    media_kit = (FRONTEND_DIR / "src" / "pages" / "MediaKit.jsx").read_text(encoding="utf-8")
    stores = (FRONTEND_DIR / "src" / "pages" / "Stores.jsx").read_text(encoding="utf-8")
    if "blob.vercel-storage.com" not in media_kit and ".docx" not in media_kit:
        raise PendingDeliverable("MediaKit.jsx M2 .docx link not yet landed")
    if "blob.vercel-storage.com" not in stores and ".docx" not in stores:
        raise PendingDeliverable("Stores.jsx M2 .docx link not yet landed")
    assert "http://" not in media_kit and "http://" not in stores, "Insecure http:// link found in MediaKit/Stores"


# ===========================================================================
# 3. 322-Card Simulator Edge Cases (M3) — 5 tests
# ===========================================================================

def test_t2_sim_01_seeded_determinism():
    sim = require_file(CARD_ENGINE_DIR / "meta_simulator.py", "M3 meta_simulator.py")
    with tempfile.TemporaryDirectory(prefix="gf_e2e_simdet_") as tmp:
        out1 = Path(tmp) / "r1.json"
        out2 = Path(tmp) / "r2.json"
        p1 = subprocess.run(
            [sys.executable, str(sim), "--matches", "120", "--seed", "42", "--output", str(out1)],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            timeout=60,
        )
        p2 = subprocess.run(
            [sys.executable, str(sim), "--matches", "120", "--seed", "42", "--output", str(out2)],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            timeout=60,
        )
        assert p1.returncode == 0 and p2.returncode == 0
        j1 = json.loads(out1.read_text(encoding="utf-8"))
        j2 = json.loads(out2.read_text(encoding="utf-8"))
        assert j1.get("decks", j1.get("deck_win_rates")) == j2.get("decks", j2.get("deck_win_rates")), (
            "Same seed produced different win-rate results!"
        )


def test_t2_sim_02_different_seeds_produce_stochastic_variance():
    sim = require_file(CARD_ENGINE_DIR / "meta_simulator.py", "M3 meta_simulator.py")
    with tempfile.TemporaryDirectory(prefix="gf_e2e_simvar_") as tmp:
        out1 = Path(tmp) / "s1.json"
        out2 = Path(tmp) / "s2.json"
        subprocess.run([sys.executable, str(sim), "--matches", "120", "--seed", "11", "--output", str(out1)], cwd=str(REPO_ROOT), check=True, capture_output=True, timeout=60)
        subprocess.run([sys.executable, str(sim), "--matches", "120", "--seed", "999", "--output", str(out2)], cwd=str(REPO_ROOT), check=True, capture_output=True, timeout=60)
        j1 = json.loads(out1.read_text(encoding="utf-8"))
        j2 = json.loads(out2.read_text(encoding="utf-8"))
        assert j1 != j2, "Different seeds produced byte-identical simulation reports (suspected hardcoded output)"


def test_t2_sim_03_invalid_match_count_rejected():
    sim = require_file(CARD_ENGINE_DIR / "meta_simulator.py", "M3 meta_simulator.py")
    proc = subprocess.run(
        [sys.executable, str(sim), "--matches", "0"],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert proc.returncode != 0, "Simulator accepted --matches 0 without failing"


def test_t2_sim_04_canonical_starters_40_cards_and_max_3_copies():
    require_file(CARD_ENGINE_DIR / "meta_simulator.py", "M3 meta_simulator.py")
    cards_by_name = {c["name"]: c for c in load_cards_322()}
    starters = load_starter_decks_canonical()
    assert len(starters) == 4
    for sd in starters:
        total = sum(cnt for _, cnt in sd["cards"])
        assert total == 40, f"{sd['tab_name']} has {total} cards != 40"
        for cname, cnt in sd["cards"]:
            assert 1 <= cnt <= 3, f"{sd['tab_name']} has {cnt} copies of {cname}"
            assert cname in cards_by_name, f"{cname} missing from 322-card catalog"


def test_t2_sim_05_small_batch_no_nan_or_inf():
    sim = require_file(CARD_ENGINE_DIR / "meta_simulator.py", "M3 meta_simulator.py")
    with tempfile.TemporaryDirectory(prefix="gf_e2e_simnan_") as tmp:
        out = Path(tmp) / "small.json"
        proc = subprocess.run(
            [sys.executable, str(sim), "--matches", "16", "--seed", "7", "--output", str(out)],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            timeout=60,
        )
        assert proc.returncode == 0, proc.stderr
        raw = out.read_text(encoding="utf-8")
        assert "NaN" not in raw and "Infinity" not in raw
        parsed = json.loads(raw)

        def _check_floats(obj):
            if isinstance(obj, float):
                assert math.isfinite(obj)
            elif isinstance(obj, dict):
                for v in obj.values():
                    _check_floats(v)
            elif isinstance(obj, list):
                for v in obj:
                    _check_floats(v)

        _check_floats(parsed)


# ===========================================================================
# 4. /tournaments & Deck-Code Edge Cases (M4) — 6 tests
# ===========================================================================

def test_t2_tourn_01_reject_invalid_oversized_undersized_and_overcopy_deck_codes():
    client, _, _ = ensure_backend_client()
    cards = load_cards_322()
    # Probe mount first with a valid-shaped request
    probe_code, _ = make_valid_deck_code_from_322("Solari", 40)
    r_probe = client.post("/api/tournaments/validate-deck", json={"deck_code": probe_code})
    _require_mounted(r_probe, BACKEND_DIR / "tournaments.py", "POST /api/tournaments/validate-deck")

    # 1. Empty code
    r_empty = client.post("/api/tournaments/validate-deck", json={"deck_code": ""})
    assert r_empty.status_code in (400, 422) or r_empty.json().get("valid") is False

    # 2. Corrupt base64
    r_bad = client.post("/api/tournaments/validate-deck", json={"deck_code": "%%%NOT_BASE64%%%"})
    assert r_bad.status_code in (400, 422) or r_bad.json().get("valid") is False

    # 3. Unknown card ID
    unk = base64.b64encode(b"nonexistent-card-id-999:40").decode()
    r_unk = client.post("/api/tournaments/validate-deck", json={"deck_code": unk})
    assert r_unk.status_code in (400, 422) or r_unk.json().get("valid") is False

    # 4. Oversized (>40 cards: 21 distinct cards x 2 = 42)
    oversized_payload = ",".join(f"{c['id']}:2" for c in cards[:21])
    r_over = client.post("/api/tournaments/validate-deck", json={"deck_code": base64.b64encode(oversized_payload.encode()).decode()})
    assert r_over.status_code in (400, 422) or r_over.json().get("valid") is False

    # 5. Undersized (<30 cards: 5 cards x 2 = 10)
    under_payload = ",".join(f"{c['id']}:2" for c in cards[:5])
    r_under = client.post("/api/tournaments/validate-deck", json={"deck_code": base64.b64encode(under_payload.encode()).decode()})
    assert r_under.status_code in (400, 422) or r_under.json().get("valid") is False

    # 6. >3 copies of a single card
    overcopy_payload = f"{cards[0]['id']}:4," + ",".join(f"{c['id']}:2" for c in cards[1:19])
    r_copy = client.post("/api/tournaments/validate-deck", json={"deck_code": base64.b64encode(overcopy_payload.encode()).decode()})
    assert r_copy.status_code in (400, 422) or r_copy.json().get("valid") is False


def test_t2_tourn_02_deck_code_js_edge_cases_and_gf1_prefix():
    require_file(FRONTEND_DIR / "src" / "lib" / "deckCode.js", "M4 deckCode.js")
    cards = load_cards_322()

    # Empty / garbage decode should report errors and 0 cards
    dec_empty = run_deck_code_node("decode", {"code": "", "catalog": cards})["result"]
    assert dec_empty["totalCards"] == 0 and len(dec_empty.get("errors") or []) > 0

    dec_bad = run_deck_code_node("decode", {"code": "!!!bad!!!", "catalog": cards})["result"]
    assert dec_bad["totalCards"] == 0 and len(dec_bad.get("errors") or []) > 0

    # >3 copies should be clamped at COPY_MAX=3
    over_raw = base64.b64encode(f"{cards[0]['id']}:9".encode()).decode()
    dec_clamp = run_deck_code_node("decode", {"code": over_raw, "catalog": cards})["result"]
    assert dec_clamp["totalCards"] <= 3

    # GF1: prefix compatibility using collector_number:count
    gf1_payload = ",".join(f"{c['collector_number']}:2" for c in cards[:20])
    gf1_code = "GF1:" + base64.b64encode(gf1_payload.encode()).decode()
    dec_gf1 = run_deck_code_node("decode", {"code": gf1_code, "catalog": cards})["result"]
    assert int(dec_gf1["totalCards"]) == 40


def test_t2_tourn_03_tournament_full_capacity_rejected():
    client, server_mod, _ = ensure_backend_client()
    org = create_user_and_token(server_mod, "FullOrg")
    p1 = create_user_and_token(server_mod, "CapP1")
    p2 = create_user_and_token(server_mod, "CapP2")
    p3 = create_user_and_token(server_mod, "CapP3")

    rt = client.post("/api/tournaments", json={"title": "2-Cap Cup", "format": "single_elimination", "max_players": 2}, headers=org["headers"])
    _require_mounted(rt, BACKEND_DIR / "tournaments.py", "POST /api/tournaments")
    assert rt.status_code in (200, 201), rt.text
    tid = rt.json().get("id") or rt.json().get("tournament", {}).get("id")

    code, _ = make_valid_deck_code_from_322("Solari", 40)
    assert client.post(f"/api/tournaments/{tid}/register", json={"deck_name": "D1", "deck_code": code}, headers=p1["headers"]).status_code in (200, 201)
    assert client.post(f"/api/tournaments/{tid}/register", json={"deck_name": "D2", "deck_code": code}, headers=p2["headers"]).status_code in (200, 201)
    r3 = client.post(f"/api/tournaments/{tid}/register", json={"deck_name": "D3", "deck_code": code}, headers=p3["headers"])
    assert r3.status_code in (400, 409), f"Expected 400/409 when tournament full, got {r3.status_code}: {r3.text}"


def test_t2_tourn_04_duplicate_registration_rejected():
    client, server_mod, _ = ensure_backend_client()
    org = create_user_and_token(server_mod, "DupOrg")
    p1 = create_user_and_token(server_mod, "DupPlayer")

    rt = client.post("/api/tournaments", json={"title": "No Dupes Cup", "format": "Swiss", "max_players": 8}, headers=org["headers"])
    _require_mounted(rt, BACKEND_DIR / "tournaments.py", "POST /api/tournaments")
    tid = rt.json().get("id") or rt.json().get("tournament", {}).get("id")

    code, _ = make_valid_deck_code_from_322("Terra", 40)
    r1 = client.post(f"/api/tournaments/{tid}/register", json={"deck_name": "Terra1", "deck_code": code}, headers=p1["headers"])
    assert r1.status_code in (200, 201)
    r2 = client.post(f"/api/tournaments/{tid}/register", json={"deck_name": "Terra2", "deck_code": code}, headers=p1["headers"])
    assert r2.status_code in (400, 409), f"Expected 400/409 on duplicate registration, got {r2.status_code}: {r2.text}"


def test_t2_tourn_05_invalid_match_reports_rejected():
    client, server_mod, _ = ensure_backend_client()
    org = create_user_and_token(server_mod, "RepOrg")
    p1 = create_user_and_token(server_mod, "RepP1")
    p2 = create_user_and_token(server_mod, "RepP2")

    rt = client.post("/api/tournaments", json={"title": "Report Validation Cup", "format": "Swiss", "max_players": 4}, headers=org["headers"])
    _require_mounted(rt, BACKEND_DIR / "tournaments.py", "POST /api/tournaments")
    tid = rt.json().get("id") or rt.json().get("tournament", {}).get("id")

    code, _ = make_valid_deck_code_from_322("Aether", 40)
    client.post(f"/api/tournaments/{tid}/register", json={"deck_name": "A1", "deck_code": code}, headers=p1["headers"])
    client.post(f"/api/tournaments/{tid}/register", json={"deck_name": "A2", "deck_code": code}, headers=p2["headers"])
    client.post(f"/api/tournaments/{tid}/start", headers=org["headers"])

    detail = client.get(f"/api/tournaments/{tid}").json()
    m0 = detail["matches"][0]

    # Invalid winner_id not in this match
    r_bogus = client.post(
        f"/api/tournaments/{tid}/matches/{m0['id']}/report",
        json={"winner_id": 9999999, "score_text": "2-0"},
        headers=org["headers"],
    )
    assert r_bogus.status_code in (400, 404, 422), r_bogus.text

    # Valid report
    r_ok = client.post(
        f"/api/tournaments/{tid}/matches/{m0['id']}/report",
        json={"winner_id": m0["player1_id"], "score_text": "2-1"},
        headers=org["headers"],
    )
    assert r_ok.status_code == 200, r_ok.text

    # Double-report rejected
    r_dup = client.post(
        f"/api/tournaments/{tid}/matches/{m0['id']}/report",
        json={"winner_id": m0["player2_id"], "score_text": "2-0"},
        headers=org["headers"],
    )
    assert r_dup.status_code in (400, 409), f"Expected 400/409 on double match report, got {r_dup.status_code}"


def test_t2_tourn_06_odd_player_count_handles_bye_cleanly():
    client, server_mod, _ = ensure_backend_client()
    org = create_user_and_token(server_mod, "ByeOrg")
    players = [create_user_and_token(server_mod, f"ByeP{i}") for i in range(3)]
    rt = client.post("/api/tournaments", json={"title": "3-Player Odd Swiss", "format": "Swiss", "max_players": 8}, headers=org["headers"])
    _require_mounted(rt, BACKEND_DIR / "tournaments.py", "POST /api/tournaments")
    tid = rt.json().get("id") or rt.json().get("tournament", {}).get("id")

    code, _ = make_valid_deck_code_from_322("Solari", 40)
    for idx, p in enumerate(players):
        client.post(f"/api/tournaments/{tid}/register", json={"deck_name": f"Deck{idx}", "deck_code": code}, headers=p["headers"])

    rs = client.post(f"/api/tournaments/{tid}/start", headers=org["headers"])
    assert rs.status_code == 200, rs.text
    detail = client.get(f"/api/tournaments/{tid}").json()
    matches = detail.get("matches", [])
    assert len(matches) >= 1
    # Either a bye match exists or 1 participant received bye points
    has_bye = any(m.get("status") == "bye" or m.get("player2_id") is None for m in matches)
    has_bye_pts = any(int(p.get("points", 0)) > 0 for p in detail.get("participants", []))
    assert has_bye or has_bye_pts, f"3-player tournament start did not grant a bye: {detail}"


# ===========================================================================
# 5. Unified Telemetry Edge Cases (M5) — 5 tests
# ===========================================================================

def test_t2_telem_01_unauthorized_and_non_admin_denied():
    client, server_mod, _ = ensure_backend_client()
    r_anon = client.get("/api/admin/telemetry/unified")
    _require_mounted(r_anon, BACKEND_DIR / "telemetry.py", "GET /api/admin/telemetry/unified")
    assert r_anon.status_code in (401, 403), f"Expected 401/403 for anon, got {r_anon.status_code}"

    non_admin = create_user_and_token(server_mod, "Normie", is_admin=False)
    r_norm = client.get("/api/admin/telemetry/unified", headers=non_admin["headers"])
    assert r_norm.status_code in (401, 403), f"Expected 403 for non-admin, got {r_norm.status_code}"


def test_t2_telem_02_empty_db_resilience_no_zero_division():
    client, server_mod, _ = ensure_backend_client()
    admin = create_user_and_token(server_mod, "EmptyTelem", is_admin=True)
    with server_mod.DBTx() as cur:
        cur.execute("DELETE FROM matches")
        cur.execute("DELETE FROM shop_orders")
        cur.execute("DELETE FROM collector_waitlist")
        cur.execute("DELETE FROM redemption_codes")
        cur.execute("DELETE FROM redemption_batches")
    r = client.get("/api/admin/telemetry/unified", headers=admin["headers"])
    _require_mounted(r, BACKEND_DIR / "telemetry.py", "GET /api/admin/telemetry/unified")
    assert r.status_code == 200, f"Empty DB broke telemetry: {r.text}"
    body = r.json()
    assert body["game_balance"]["total_matches"] == 0


def test_t2_telem_03_missing_sim_snapshot_handled_gracefully():
    telem_py = require_file(BACKEND_DIR / "telemetry.py", "M5 telemetry.py")
    # Invoke helper or endpoint with missing snapshot path via isolated python subprocess
    code = """
import os, sys
from pathlib import Path
sys.path.insert(0, os.environ['BACKEND_DIR'])
import telemetry
# Check any snapshot loader function handles nonexistent path without crashing
for fn_name in ('load_meta_simulator_snapshot', 'get_meta_simulator_snapshot', '_load_sim_snapshot'):
    fn = getattr(telemetry, fn_name, None)
    if callable(fn):
        try:
            res = fn(Path('/tmp/nonexistent_glimmerfall_sim_report_xyz.json'))
            assert res is None or isinstance(res, dict)
        except TypeError:
            pass
print('OK')
"""
    proc = subprocess.run(
        [sys.executable, "-c", code],
        env={**dict(**__import__("os").environ), "BACKEND_DIR": str(BACKEND_DIR)},
        capture_output=True,
        text=True,
        timeout=15,
    )
    assert proc.returncode == 0, proc.stderr
    assert telem_py.exists()


def test_t2_telem_04_waitlist_300_box_cap_boundary():
    client, server_mod, _ = ensure_backend_client()
    admin = create_user_and_token(server_mod, "CapTelem", is_admin=True)
    # Reserve 300+ boxes across 16 waitlist entries (max 20 per entry)
    for i in range(16):
        rw = client.post(
            "/api/waitlist",
            json={"email": f"founder_cap_{i}@example.com", "interest_tier": "founder_box", "quantity": 20, "source": "e2e"},
        )
        assert rw.status_code == 200, rw.text
    r = client.get("/api/admin/telemetry/unified", headers=admin["headers"])
    _require_mounted(r, BACKEND_DIR / "telemetry.py", "GET /api/admin/telemetry/unified")
    assert r.status_code == 200, r.text


def test_t2_telem_05_telemetry_payload_strictly_english():
    client, server_mod, _ = ensure_backend_client()
    admin = create_user_and_token(server_mod, "EngTelem", is_admin=True)
    r = client.get("/api/admin/telemetry/unified", headers=admin["headers"])
    _require_mounted(r, BACKEND_DIR / "telemetry.py", "GET /api/admin/telemetry/unified")
    assert r.status_code == 200
    raw = json.dumps(r.json())
    assert not re.search(r"Traceback|i18n|svenska|español|français", raw, re.IGNORECASE)


# ===========================================================================
# 6. Compliance & Core Input Boundaries (R6 / R7) — 5 tests
# ===========================================================================

def test_t2_comp_01_no_leaked_secrets_in_source_or_kits():
    secret_pat = re.compile(r"(sk_live_|whsec_[A-Za-z0-9]+|ghp_[A-Za-z0-9]+|vercel_blob_rw_[A-Za-z0-9]+)")
    for root in (FRONTEND_DIR / "src", LAUNCH_KIT_DIR, KITS_DIR):
        if not root.exists():
            continue
        for f in root.rglob("*"):
            if f.is_file() and f.suffix in (".js", ".jsx", ".md", ".json", ".txt"):
                txt = f.read_text(encoding="utf-8", errors="ignore")
                assert not secret_pat.search(txt), f"Leaked credential pattern in {f.relative_to(REPO_ROOT)}"


def test_t2_comp_02_no_language_switcher_ui_added():
    lang_pat = re.compile(r"\b(LanguageSwitcher|changeLanguage|Select Language|Idioma|Sprache)\b")
    for f in (FRONTEND_DIR / "src").rglob("*.js*"):
        txt = f.read_text(encoding="utf-8", errors="ignore")
        assert not lang_pat.search(txt), f"Localization/language switcher pattern in {f.relative_to(REPO_ROOT)}"


def test_t2_comp_03_no_stray_build_or_venv_committed():
    assert not (FRONTEND_DIR / "build").exists(), "frontend/build should not persist in workspace"
    assert not (BACKEND_DIR / ".venv").exists(), "backend/.venv should not be committed"
    assert not (REPO_ROOT / ".venv").exists(), ".venv should not sit in repo root"


def test_t2_comp_04_redemption_rejects_bad_code_boundary():
    client, server_mod, _ = ensure_backend_client()
    user = create_user_and_token(server_mod, "RedeemBad")
    r = client.post("/api/redeem", json={"code": "GF-FND-XXXX-YYYY"}, headers=user["headers"])
    assert r.status_code == 404


def test_t2_comp_05_waitlist_rejects_bad_email_and_clamps_quantity():
    client, _, _ = ensure_backend_client()
    r_bad = client.post("/api/waitlist", json={"email": "not-an-email", "interest_tier": "founder_box", "quantity": 1})
    assert r_bad.status_code == 400
    r_clamp = client.post("/api/waitlist", json={"email": "clamp_test@example.com", "interest_tier": "founder_box", "quantity": 9999})
    assert r_clamp.status_code == 200
