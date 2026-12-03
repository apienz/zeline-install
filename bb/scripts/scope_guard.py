#!/usr/bin/env python3
"""Refuse to touch anything outside the program's scope.

Reads a scope.txt (one pattern per line, `!` = exclusion) and answers a single
question: is this host in scope?

    scope_guard.py example.com              # exit 0 in scope, 1 out of scope
    scope_guard.py --file hosts.txt         # check many, print a verdict per line
    scope_guard.py --list                   # show the parsed rules
    scope_guard.py --curl https://host/path # run curl ONLY if in scope

Exit codes: 0 in scope, 1 out of scope, 2 usage/parse error.

Pattern forms:
    domain.com      exact host only
    *.domain.com    any subdomain of domain.com (not the apex)
    !pattern        exclusion — always beats an inclusion
"""
from __future__ import annotations

import argparse
import fnmatch
import os
import re
import subprocess
import sys
from pathlib import Path

DEFAULT_SCOPE = Path(os.environ.get("BB_SCOPE", Path.home() / "bounty" / "scope.txt"))


def load_rules(path: Path) -> tuple[list[str], list[str]]:
    include: list[str] = []
    exclude: list[str] = []
    if not path.exists():
        raise SystemExit(f"scope file not found: {path}")
    for raw in path.read_text().splitlines():
        line = raw.split("#", 1)[0].strip().lower()
        if not line:
            continue
        if line.startswith("!"):
            exclude.append(line[1:].strip().lstrip("."))
        else:
            include.append(line.lstrip("."))
    if not include:
        raise SystemExit(f"scope file has no include rules: {path}")
    return include, exclude


def normalise(host: str) -> str:
    host = host.strip().lower()
    host = re.sub(r"^[a-z][a-z0-9+.-]*://", "", host)   # scheme
    host = host.split("/", 1)[0]                        # path
    host = host.split("@")[-1]                          # userinfo
    host = host.split(":", 1)[0]                        # port
    return host.rstrip(".")


def matches(host: str, pattern: str) -> bool:
    if pattern.startswith("*."):
        suffix = pattern[2:]
        return host.endswith("." + suffix) and host != suffix
    if "*" in pattern:
        return fnmatch.fnmatchcase(host, pattern)
    return host == pattern


def in_scope(host: str, include: list[str], exclude: list[str]) -> tuple[bool, str]:
    host = normalise(host)
    for pat in exclude:
        if matches(host, pat):
            return False, f"excluded by !{pat}"
    for pat in include:
        if matches(host, pat):
            return True, f"matched {pat}"
    return False, "no include rule matched"


def main() -> None:
    ap = argparse.ArgumentParser(description="Scope guard for bug bounty work")
    ap.add_argument("host", nargs="?", help="host or URL to check")
    ap.add_argument("--scope", default=str(DEFAULT_SCOPE), help="path to scope.txt")
    ap.add_argument("--file", help="check every line of this file")
    ap.add_argument("--list", action="store_true", help="print parsed rules")
    ap.add_argument("--curl", help="run curl against this URL only if in scope")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args()

    include, exclude = load_rules(Path(args.scope))

    if args.list:
        print(f"scope: {args.scope}")
        for p in include:
            print(f"  + {p}")
        for p in exclude:
            print(f"  - {p}")
        return

    if args.curl:
        ok, why = in_scope(args.curl, include, exclude)
        if not ok:
            print(f"REFUSED {args.curl} ({why})", file=sys.stderr)
            raise SystemExit(1)
        # Emit the URL so it can be piped:  curl "$(scope_guard.py --curl URL)"
        print(args.curl)
        return

    if args.file:
        bad = 0
        for line in Path(args.file).read_text().splitlines():
            if not line.strip():
                continue
            ok, why = in_scope(line, include, exclude)
            print(f"{'IN ' if ok else 'OUT'} {line.strip():45s} {why}")
            bad += 0 if ok else 1
        raise SystemExit(0 if bad == 0 else 1)

    if not args.host:
        ap.error("give a host, or --file / --list / --curl")

    ok, why = in_scope(args.host, include, exclude)
    if not args.quiet:
        print(f"{'IN SCOPE ' if ok else 'OUT OF SCOPE'} {normalise(args.host)} — {why}")
    raise SystemExit(0 if ok else 1)


if __name__ == "__main__":
    main()
