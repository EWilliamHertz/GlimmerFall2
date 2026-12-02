#!/usr/bin/env python3
"""Independent CLI runner for the GlimmerFall 4-Tier Opaque-Box E2E Test Suite.

Usage:
    python3 tests/e2e/run_e2e.py --tier all
    python3 tests/e2e/run_e2e.py --tier 1
    python3 tests/e2e/run_e2e.py --tier all --allow-pending
    python3 tests/e2e/run_e2e.py --list
"""

from __future__ import annotations

import argparse
import importlib
import inspect
import sys
import time
import traceback
from pathlib import Path
from typing import Callable, List, Tuple

THIS_DIR = Path(__file__).resolve().parent
if str(THIS_DIR) not in sys.path:
    sys.path.insert(0, str(THIS_DIR))

from e2e_support import PendingDeliverable  # noqa: E402

TIER_MODULES = {
    "1": ("Tier 1 — Feature Coverage", "test_tier1_features"),
    "2": ("Tier 2 — Boundary & Corner Cases", "test_tier2_boundaries"),
    "3": ("Tier 3 — Cross-Feature Pairwise", "test_tier3_pairwise"),
    "4": ("Tier 4 — Real-World Scenarios", "test_tier4_scenarios"),
}


def discover_tests(tier_arg: str) -> List[Tuple[str, str, Callable[[], None]]]:
    selected_keys = ["1", "2", "3", "4"] if tier_arg == "all" else [tier_arg]
    discovered: List[Tuple[str, str, Callable[[], None]]] = []
    for key in selected_keys:
        tier_label, mod_name = TIER_MODULES[key]
        mod = importlib.import_module(mod_name)
        funcs = [
            (name, fn)
            for name, fn in inspect.getmembers(mod, inspect.isfunction)
            if name.startswith("test_") and fn.__module__ == mod.__name__
        ]
        # Preserve source definition order
        funcs.sort(key=lambda item: item[1].__code__.co_firstlineno)
        for name, fn in funcs:
            discovered.append((tier_label, name, fn))
    return discovered


def main() -> int:
    parser = argparse.ArgumentParser(description="GlimmerFall 4-Tier Opaque-Box E2E Test Runner")
    parser.add_argument(
        "--tier",
        choices=["1", "2", "3", "4", "all"],
        default="all",
        help="Test tier to run (1, 2, 3, 4, or all). Default: all.",
    )
    parser.add_argument(
        "--allow-pending",
        action="store_true",
        help="Treat unlanded M1-M5 deliverables (PendingDeliverable) as PENDING instead of FAIL.",
    )
    parser.add_argument(
        "--list",
        action="store_true",
        help="List discovered tests and exit 0.",
    )
    parser.add_argument(
        "-v",
        "--verbose",
        action="store_true",
        help="Print detailed failure tracebacks and per-test timing.",
    )
    args = parser.parse_args()

    tests = discover_tests(args.tier)
    if args.list:
        current_tier = None
        for tier_label, name, _ in tests:
            if tier_label != current_tier:
                current_tier = tier_label
                print(f"\n[{tier_label}]")
            print(f"  - {name}")
        print(f"\nTotal discovered tests: {len(tests)}")
        return 0

    passed = 0
    pending = 0
    failed = 0
    failures: List[Tuple[str, str, str]] = []
    t_start = time.monotonic()

    current_tier = None
    for tier_label, name, fn in tests:
        if tier_label != current_tier:
            current_tier = tier_label
            print(f"\n=== {tier_label} ===")
        t0 = time.monotonic()
        try:
            fn()
            dt = time.monotonic() - t0
            passed += 1
            suffix = f" ({dt:.2f}s)" if args.verbose else ""
            print(f"  [PASS]    {name}{suffix}")
        except PendingDeliverable as exc:
            dt = time.monotonic() - t0
            if args.allow_pending:
                pending += 1
                print(f"  [PENDING] {name} — {exc}")
            else:
                failed += 1
                msg = f"Pending deliverable in strict mode: {exc}"
                failures.append((tier_label, name, msg))
                print(f"  [FAIL]    {name} ({dt:.2f}s) — {msg}")
        except Exception as exc:
            dt = time.monotonic() - t0
            failed += 1
            tb = traceback.format_exc() if args.verbose else f"{type(exc).__name__}: {exc}"
            failures.append((tier_label, name, tb))
            print(f"  [FAIL]    {name} ({dt:.2f}s) — {type(exc).__name__}: {exc}")

    elapsed = time.monotonic() - t_start
    print("\n============================================================")
    print(f"E2E Summary (tier={args.tier}, allow_pending={args.allow_pending}, elapsed={elapsed:.2f}s)")
    print(f"  Total: {len(tests)} | PASS: {passed} | PENDING: {pending} | FAIL: {failed}")
    print("============================================================")

    if failures:
        print("\nFailure Details:")
        for tier_label, name, msg in failures:
            print(f"- [{tier_label}] {name}: {msg}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
