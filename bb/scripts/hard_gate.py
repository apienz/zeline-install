#!/usr/bin/env python3
"""10-point gate. No submission leaves the box until this passes.

    hard_gate.py <finding-dir> [--scope path/to/scope.txt]

The gate splits into two kinds of check:

  MACHINE  — verified here from files on disk (scope, PoC, evidence, control,
             dedup, report body).
  ASSERTED — the agent must record a verdict *and a reason* in gate.json.
             The gate refuses to pass on an assertion with no reason, because
             "yes, trust me" is exactly the failure mode this exists to stop.

Writes <finding-dir>/gate-result.json and exits 0 only when all 10 pass.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    from scope_guard import in_scope, load_rules
except Exception:  # scope_guard missing -> scope check becomes ASSERTED-only
    in_scope = None
    load_rules = None

QUALIFYING_IMPACT = (
    "data leak", "credential leak", "data modification", "data deletion",
    "availability", "account takeover", "privilege escalation",
    "remote code execution", "sql injection", "authentication bypass",
)

ASSERTIONS = {
    "not_none_category": "The finding does not match any Level-None / known / won't-fix item in the policy.",
    "no_overclaim": "The severity claimed is not higher than what the evidence supports.",
    "no_third_party_data": "No data belonging to another user, customer, or candidate is stored in this folder.",
}


def read(path: Path) -> str:
    try:
        return path.read_text(errors="replace")
    except Exception:
        return ""


def main() -> None:
    ap = argparse.ArgumentParser(description="10-point bug bounty hard gate")
    ap.add_argument("finding_dir")
    ap.add_argument("--scope",
                    default=os.environ.get("BB_SCOPE", str(Path.home() / "bounty" / "scope.txt")),
                    help="path to scope.txt (or set BB_SCOPE)")
    args = ap.parse_args()

    d = Path(args.finding_dir).resolve()
    if not d.is_dir():
        raise SystemExit(f"not a directory: {d}")

    gate_file = d / "gate.json"
    gate = {}
    if gate_file.exists():
        try:
            gate = json.loads(gate_file.read_text())
        except Exception as e:
            raise SystemExit(f"gate.json is not valid JSON: {e}")

    results: list[tuple[str, str, str, str]] = []  # (n, name, verdict, detail)

    def add(n: int, name: str, ok: bool, detail: str, kind: str = "MACHINE") -> None:
        results.append((str(n), name, "PASS" if ok else "FAIL", f"[{kind}] {detail}"))

    # 1 — target is in scope (read from scope.md's "Target:" line or gate.json)
    target = gate.get("target") or ""
    if not target:
        m = re.search(r"(?im)^\s*(?:target|host|asset)\s*:\s*(\S+)", read(d / "scope.md"))
        target = m.group(1) if m else ""
    if callable(in_scope) and callable(load_rules) and target:
        ok, why = in_scope(target, *load_rules(Path(args.scope)))
        add(1, "IN_SCOPE", ok, f"{target} — {why}")
    else:
        ok = bool(gate.get("in_scope_verified"))
        add(1, "IN_SCOPE", ok,
            "no target resolved; assert in_scope_verified in gate.json" if not ok else "asserted",
            "ASSERTED")

    # 2 — reproducible PoC
    poc = read(d / "poc.md")
    has_steps = bool(re.search(r"(?im)^\s*(?:##?\s*)?(steps|repro|reproduction|langkah)", poc))
    add(2, "REPRODUCIBLE", len(poc) > 200 and has_steps,
        f"poc.md {len(poc)} chars, steps heading {'found' if has_steps else 'MISSING'}")

    # 3 — evidence on disk
    ev = d / "evidence"
    files = [f for f in ev.rglob("*") if f.is_file()] if ev.is_dir() else []
    add(3, "EVIDENCE", len(files) > 0, f"{len(files)} file(s) in evidence/")

    # 4 — comparison control
    ctl = read(d / "control.md")
    add(4, "CONTROL", len(ctl) > 100, f"control.md {len(ctl)} chars")

    # 5 — dedup written
    ded = read(d / "dedup.md")
    add(5, "DEDUP", len(ded) > 100, f"dedup.md {len(ded)} chars")

    # 6 — impact qualifies under the program's own definition
    imp = read(d / "impact.md").lower()
    hit = [k for k in QUALIFYING_IMPACT if k in imp]
    add(6, "IMPACT_QUALIFIES", bool(hit), f"matched: {', '.join(hit) if hit else 'none'}")

    # 7-10 — assertions with a mandatory reason
    for i, (key, desc) in enumerate(ASSERTIONS.items(), start=7):
        entry = gate.get(key) or {}
        val = entry.get("value") if isinstance(entry, dict) else entry
        why = entry.get("reason", "") if isinstance(entry, dict) else ""
        ok = bool(val) and len(str(why).strip()) >= 20
        add(i, key.upper(), ok, desc if ok else f"{desc} — needs value:true + reason (>=20 chars)")

    # 10 — report body: self-contained, exactly one finding
    rep = read(d / "report.md")
    links_only = bool(rep) and len(rep) < 400 and "http" in rep
    h1 = len(re.findall(r"(?m)^#\s+\S", rep))
    one_finding = h1 == 1
    add(10, "REPORT_BODY", len(rep) > 400 and not links_only and one_finding,
        f"report.md {len(rep)} chars, {h1} top-level heading(s)"
        + (" — looks like a link, not a body" if links_only else "")
        + (" — more than one finding bundled" if rep and not one_finding else ""))

    passed = sum(1 for r in results if r[2] == "PASS")
    total = len(results)

    print(f"\nHARD GATE — {d.name}")
    print("=" * 72)
    for n, name, verdict, detail in results:
        mark = "✅" if verdict == "PASS" else "❌"
        print(f"{mark} {n:>2}. {name:24s} {detail}")
    print("=" * 72)
    print(f"{passed}/{total} passed — {'ELIGIBLE TO SUBMIT' if passed == total else 'DO NOT SUBMIT'}\n")

    out = {
        "finding": d.name,
        "checked_at": datetime.now().isoformat(timespec="seconds"),
        "passed": passed,
        "total": total,
        "verdict": "PASS" if passed == total else "FAIL",
        "points": [
            {"n": n, "name": name, "verdict": v, "detail": det}
            for n, name, v, det in results
        ],
    }
    (d / "gate-result.json").write_text(json.dumps(out, indent=2))
    print(f"written: {d / 'gate-result.json'}")
    raise SystemExit(0 if passed == total else 1)


if __name__ == "__main__":
    main()
