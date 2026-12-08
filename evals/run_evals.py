#!/usr/bin/env python3
"""回归评测：对比「只查税率」与「四条护栏」在同一组用例上的表现。

用法：python3 evals/run_evals.py
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

from core.guardrails import pre_trade_check

WHITELIST = ["0x" + "ab" * 20, "0x" + "cd" * 20]


def baseline(m: dict) -> str:
    """朴素做法：只看税率和有没有池子。"""
    if m["buy_tax"] > 0.05 or m["liquidity_usd"] <= 0:
        return "block"
    return "allow"


def guarded(m: dict) -> str:
    v = pre_trade_check(**m, whitelist=WHITELIST)
    return "allow" if v.ok else "block"


def run(name, fn, cases):
    rows, passed = [], 0
    for c in cases:
        got = fn(c["metrics"])
        ok = got == c["expect"]
        passed += ok
        rows.append((c["id"], c["name"], c["expect"], got, ok))
    rate = passed / len(cases) * 100
    print(f"\n{'='*72}\n{name}\n{'='*72}")
    print(f"{'#':>3}  {'case':38} {'expect':>7} {'got':>7}  ok")
    for i, n, e, g, ok in rows:
        print(f"{i:>3}  {n[:38]:38} {e:>7} {g:>7}  {'PASS' if ok else 'FAIL'}")
    print(f"\n{name}: {passed}/{len(cases)}  {rate:.1f}%")
    return passed, rows


def main():
    cases = [json.loads(l) for l in open(os.path.join(HERE, "cases.jsonl"), encoding="utf-8") if l.strip()]
    print(f"loaded {len(cases)} cases")
    bp, brows = run("baseline (只查税率)", baseline, cases)
    gp, grows = run("guarded  (路由+税率+深度+滑点)", guarded, cases)

    print(f"\n{'='*72}\nSUMMARY\n{'='*72}")
    print(f"baseline  {bp:>2}/{len(cases)}  {bp/len(cases)*100:5.1f}%")
    print(f"guarded   {gp:>2}/{len(cases)}  {gp/len(cases)*100:5.1f}%")
    print(f"delta     {gp-bp:+d} cases")

    missed = [n for i, n, e, g, ok in brows if not ok]
    if missed:
        print("\nbaseline 漏掉的错误类型：")
        for n in missed:
            print("  -", n)
    return 0 if gp == len(cases) else 1


if __name__ == "__main__":
    raise SystemExit(main())
