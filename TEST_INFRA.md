# GlimmerFall Continuation Playbook — E2E Test Infrastructure (`TEST_INFRA.md`)

## 1. Test Philosophy & Design Principles

- **Requirement-Driven & Opaque-Box**: Every test in `tests/e2e/` derives its assertions directly from `ORIGINAL_REQUEST.md` (R1–R7), `PROJECT.md § Feature Inventory`, and `PROJECT.md § Interface Contracts`. Tests exercise real artifacts, real CLI runs, real OOXML `.docx` ZIP structures, real HTTP endpoints via FastAPI `TestClient`, real Node.js execution of frontend ES modules, and real PostgreSQL 16 queries — never trivial mocks or tautologies.
- **Zero Cheating / Self-Contained Isolation**:
  - Each test sets up its own state (unique tournament IDs, unique users, fresh `/tmp` outputs) and cleans up all temporary resources on exit.
  - When `TEST_DATABASE_URL` or `DATABASE_URL` is not configured in the environment, `EphemeralPostgresManager` initializes an isolated PostgreSQL 16 cluster in `/tmp/gf_e2e_pg_<pid>` on an ephemeral localhost port, loads base tables + `designer_cards_322.json`, runs `server.run_startup_migrations()` (and `ensure_tournament_tables()` when present), and stops + removes `/tmp/gf_e2e_pg_<pid>` at teardown.
- **Strict Pass/Fail Default + Explicit Pending Support**:
  - `python3 tests/e2e/run_e2e.py --tier all` defaults to **strict mode** (exit `0` only if 100% of executed tests pass; exit `1` on any missing deliverable or failure).
  - `--allow-pending` is provided exclusively for pre-milestone infrastructure verification before M1–M5 land: tests whose target M1–M5 deliverable does not yet exist report `PENDING` rather than failing, while any defect in already-implemented code still causes exit `1`.

---

## 2. Exact Test Runner Commands

Run from `/home/ewilliamhe/GlimmerFall2`:

```bash
# Run full 4-tier E2E suite (strict pass/fail — exits 0 only when all tiers pass)
python3 tests/e2e/run_e2e.py --tier all

# Run individual tiers
python3 tests/e2e/run_e2e.py --tier 1
python3 tests/e2e/run_e2e.py --tier 2
python3 tests/e2e/run_e2e.py --tier 3
python3 tests/e2e/run_e2e.py --tier 4

# Pre-milestone dry-run check (reports unlanded M1–M5 deliverables as PENDING)
python3 tests/e2e/run_e2e.py --tier all --allow-pending
```

Optional flags:
- `--verbose` / `-v`: Print per-test durations and detailed diagnostics.
- `--list`: List all discovered tests by tier without executing them.

---

## 3. Architecture

```
tests/e2e/
├── __init__.py
├── e2e_support.py          # Shared opaque-box helpers: EphemeralPostgresManager, OOXML inspector,
│                           # Node ESM deckCode harness, JWT/user helpers, PendingDeliverable sentinel
├── run_e2e.py              # CLI runner (--tier 1|2|3|4|all, --allow-pending, --list, --verbose)
├── test_tier1_features.py  # Tier 1: Feature Coverage (>= 5 tests per inventoried feature area)
├── test_tier2_boundaries.py# Tier 2: Boundary & Corner Cases (>= 5 tests per feature area)
├── test_tier3_pairwise.py  # Tier 3: Cross-Feature Pairwise Combinations
└── test_tier4_scenarios.py # Tier 4: Real-World End-to-End Application Scenarios
```

### Shared Harness Components (`tests/e2e/e2e_support.py`)
1. **Ephemeral PostgreSQL 16 Bootstrap**: Uses `/usr/lib/postgresql/16/bin/initdb` and `pg_ctl` inside `/tmp` (or existing `TEST_DATABASE_URL`/`DATABASE_URL`) to provide real `psycopg2` + `JSONB` + `RealDictCursor` SQL execution for FastAPI `TestClient(server.app)`.
2. **OOXML `.docx` Inspector**: Pure-stdlib `zipfile` + `xml.etree.ElementTree` validator verifying ZIP integrity, `[Content_Types].xml`, `word/document.xml`, `word/_rels/document.xml.rels`, `word/media/*` assets, extracted text/word counts, and zero placeholder leaks.
3. **Node.js ESM Runner (`deckCode.js`)**: Executes `frontend/src/lib/deckCode.js` in Node.js (with `btoa`/`atob` and ESM import support) to verify frontend-to-backend deck-code parity without browser overhead.
4. **English-Only & Public-Domain Auditor**: Scans deliverables, UI pages, and API payloads for prohibited private repository names, GitHub/GitLab URLs, local `/home/` paths, and unauthorized i18n/localization bundles or non-English language switchers.

---

## 4. Feature Inventory & Tier 1–4 Test Matrix

| Feature Area (PROJECT.md § Feature Inventory) | Milestone | Tier 1 (Features) | Tier 2 (Boundaries) | Tier 3 (Pairwise) | Tier 4 (Scenarios) |
|---|---|---|---|---|---|
| Launch Kit Markdowns (#2, #3, #4) | M1 | 6 tests | 5 tests | T3_PW_06 | T4_SC_01 |
| `.docx` Kits & Vercel Blob (#5, #6, #7) | M2 | 6 tests | 5 tests | T3_PW_06 | T4_SC_01, T4_SC_02 |
| 322-Card Balance & Meta Simulator (#8) | M3 | 5 tests | 5 tests | T3_PW_03, T3_PW_08 | T4_SC_04 |
| `/tournaments` Hub & Deck-Code Sharing (#9, #10) | M4 | 7 tests | 6 tests | T3_PW_01, T3_PW_02, T3_PW_07, T3_PW_08 | T4_SC_03 |
| Unified Telemetry Dashboard (#11) | M5 | 5 tests | 5 tests | T3_PW_02, T3_PW_03, T3_PW_04, T3_PW_05 | T4_SC_04, T4_SC_05 |
| English-Only, Privacy & Release (#13) | Final | 5 tests | 5 tests | Cross-cutting | T4_SC_01, T4_SC_05, T4_SC_06 |
| **Total** | — | **34 tests** | **31 tests** | **8 pairwise tests** | **6 E2E scenarios** |

Grand total across Tiers 1–4: **79 opaque-box E2E test cases**.
