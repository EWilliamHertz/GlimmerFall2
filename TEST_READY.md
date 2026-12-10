# GlimmerFall Continuation Playbook — E2E Test Suite Ready (`TEST_READY.md`)

**Status:** READY FOR FINAL GATE (Independent Opaque-Box E2E Suite Verified)  
**Test Infrastructure Spec:** `/home/ewilliamhe/GlimmerFall2/TEST_INFRA.md`  
**Suite Location:** `/home/ewilliamhe/GlimmerFall2/tests/e2e/`

---

## 1. Deliverables Created

- `TEST_INFRA.md` — Test philosophy, architecture, Feature Inventory mapping, Tier 1–4 counts, and runner commands.
- `tests/e2e/__init__.py` — Package marker.
- `tests/e2e/e2e_support.py` — Opaque-box shared test harness:
  - `EphemeralPostgresManager`: initializes an isolated PostgreSQL 16 cluster in `/tmp/gf_e2e_pg_*` when `TEST_DATABASE_URL`/`DATABASE_URL` is absent, seeds `designer_cards_322.json` + 4 canonical starter decks, runs `server.run_startup_migrations()`, and tears down `/tmp` cleanly on exit.
  - `inspect_docx`: pure-stdlib OOXML ZIP/XML validator (`[Content_Types].xml`, `word/document.xml`, `word/_rels/document.xml.rels`, `word/media/*`, extracted text/word counts).
  - `run_deck_code_node`: executes `frontend/src/lib/deckCode.js` directly in Node.js ESM mode via stdin/stdout.
  - `PendingDeliverable`: explicit sentinel for `--allow-pending` pre-milestone dry-runs (never silently treated as PASS in strict mode).
- `tests/e2e/test_tier1_features.py` — **34 tests** (>= 5 per inventoried feature area).
- `tests/e2e/test_tier2_boundaries.py` — **31 tests** (>= 5 per feature area, covering adversarial/corner inputs).
- `tests/e2e/test_tier3_pairwise.py` — **8 tests** (cross-feature pairwise integrations).
- `tests/e2e/test_tier4_scenarios.py` — **6 scenarios** (full real-world operator/player/admin workflows).
- `tests/e2e/run_e2e.py` — CLI test runner (`--tier 1|2|3|4|all`, `--allow-pending`, `--list`, `--verbose`).

**Total Test Coverage:** **79 opaque-box E2E tests** across Tiers 1–4.

---

## 2. How to Run

From `/home/ewilliamhe/GlimmerFall2`:

```bash
# Strict Final Gate (default: exits 0 ONLY when 100% of all 79 tests pass)
python3 tests/e2e/run_e2e.py --tier all

# Run a single tier
python3 tests/e2e/run_e2e.py --tier 1
python3 tests/e2e/run_e2e.py --tier 2
python3 tests/e2e/run_e2e.py --tier 3
python3 tests/e2e/run_e2e.py --tier 4

# Pre-milestone dry-run (reports unlanded M1-M5 deliverables as PENDING)
python3 tests/e2e/run_e2e.py --tier all --allow-pending
```

---

## 3. Verification Results (Pre-M3/M5 Self-Check)

- **Syntax & Compilation:** `python3 -m py_compile tests/e2e/*.py` -> exit `0`.
- **Discovery:** `python3 tests/e2e/run_e2e.py --list` -> `Total discovered tests: 79` (Tier 1: 34, Tier 2: 31, Tier 3: 8, Tier 4: 6).
- **Dry-Run (`--tier all --allow-pending`):**
  - `Total: 79 | PASS: 51 | PENDING: 28 | FAIL: 0` (exit `0`).
  - All landed M1 (Phase 4 Launch Kit markdowns), M2 (3 `.docx` files + Vercel Blob HTTP 200 + `/media-kit` & `/stores` links), M4 (`/tournaments` API + PostgreSQL persistence + `deckCode.js` Node round-trip + `App.js` route), and R6/R7 baseline compliance tests **passed**.
  - Unlanded M3 (`card_engine/meta_simulator.py`, `card_engine/sim_reports/latest_summary.json`) and M5 (`backend/telemetry.py`, `/api/admin/telemetry/unified`, `UnifiedTelemetry.jsx`, `Telemetry.jsx`) cleanly reported **PENDING**.
- **Strict Gate Check (`--tier 1` without `--allow-pending`):**
  - `Total: 34 | PASS: 24 | PENDING: 0 | FAIL: 10` (`STRICT_EXIT=1`), confirming strict mode enforces zero false-passes when deliverables are missing.
- **Workspace & `/tmp` Hygiene:** Confirmed `ls -d /tmp/gf_e2e_*` returns empty after run (`TMP_CLEAN`).
