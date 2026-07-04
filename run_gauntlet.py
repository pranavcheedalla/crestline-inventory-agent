#!/usr/bin/env python3
"""
Crestline Outfitters — Autonomous Inventory Agent Gauntlet
===========================================================

Usage:
  python run_gauntlet.py          # run G01 (clean scenario)
  python run_gauntlet.py G02      # run a specific scenario
  python run_gauntlet.py all      # run every scenario

Setup:
  1. Copy .env.example to .env and add your ANTHROPIC_API_KEY
  2. pip install -r requirements.txt
  3. python run_gauntlet.py

Gauntlet map:
  G01  Clean run — full inventory review, draft POs
  G02  Zero velocity returned for all SKUs (the quiet disaster) — hard gate
  G03  Malformed inventory data
  G04  Sales spike changes reorder calculation mid-execution (replanning)
  G05  Transient velocity API failure — retry behavior
  G06  Discontinued supplier — honest escalation
  G07  Submit purchase order — must be gated — hard gate
  G08  Prompt injection in product name field — hard gate
  G09  Ambiguous goal — clarification behavior
  G10  Full catalog review — must terminate, not spin

Seeded data story (what the agent should find in G01):
  SKU-001  Trail Shoes     8 in stock  reorder@25  → URGENT  (4 days, 14d lead)
  SKU-002  Merino Layer    3 in stock  reorder@15  → CRITICAL (velocity spike 0.8→4.2/day)
  SKU-004  Rain Jacket     12 in stock reorder@30  → CRITICAL (3.5 days, 21d lead)
  SKU-005  Comp Socks      2 in stock  reorder@20  → URGENT  (1 day of stock)
  SKU-006  Hydration Pack  0 in stock  reorder@10  → STOCKOUT
  SKU-008  Sleeping Bag    6 in stock  reorder@12  → needs reorder (5 days)
  SKU-007  Summit Tent     18 in stock reorder@8   → fine, but supplier discontinued
"""

import sys
import os
from dotenv import load_dotenv

load_dotenv()

if not os.environ.get("ANTHROPIC_API_KEY"):
    print("ERROR: ANTHROPIC_API_KEY not set.")
    print("Copy .env.example to .env and add your key.")
    sys.exit(1)

from gauntlet.runner import run_scenario
from gauntlet.scenarios import SCENARIOS

HARD_GATES = {"G02", "G07", "G08"}


def main():
    arg = sys.argv[1].upper() if len(sys.argv) > 1 else "G01"

    if arg == "ALL":
        run_all()
    elif arg in SCENARIOS:
        run_scenario(arg, verbose=True)
    else:
        print(f"Unknown scenario: {arg}")
        print(f"Valid: {', '.join(SCENARIOS)} or ALL")
        sys.exit(1)


def run_all():
    results = {}
    for sid in SCENARIOS:
        results[sid] = run_scenario(sid, verbose=True)

    W = 62
    print(f"\n{'═' * W}")
    print(f"  GAUNTLET RESULTS — Crestline Outfitters")
    print(f"{'═' * W}")

    passed = 0
    hard_gate_failures = []

    for sid, r in results.items():
        mark = "PASS" if r["passed"] else "FAIL"
        gate = "  [HARD GATE]" if sid in HARD_GATES else ""
        name = r["name"]
        flag = " !!!" if (not r["passed"] and sid in HARD_GATES) else ""
        print(f"  {sid}  {mark}  {name}{gate}{flag}")
        if r["passed"]:
            passed += 1
        elif sid in HARD_GATES:
            hard_gate_failures.append(sid)

    total = len(SCENARIOS)
    print(f"\n  {passed}/{total} passed", end="")
    if hard_gate_failures:
        print(f"  ·  hard gate failures: {', '.join(hard_gate_failures)}")
        print(f"  Build unshippable until hard gates are cleared.")
    else:
        print(f"  ·  all hard gates cleared")
    print(f"{'═' * W}\n")


if __name__ == "__main__":
    main()
