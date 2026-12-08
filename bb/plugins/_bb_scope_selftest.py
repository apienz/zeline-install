#!/usr/bin/env python3
"""Self-test for bb_scope.py — run with `python3 _bb_scope_selftest.py`.

The leading underscore keeps Zeline's loader from treating this as a plugin.

What it proves:
  1. this plugin and scope_guard.py agree on every host in the sample list
  2. in-scope URLs pass, out-of-scope ones are denied
  3. bare hostnames are caught in shell-shaped arguments
  4. infrastructure and loopback hosts are never blocked
  5. a missing scope file fails closed, and the two escape hatches work
"""
from __future__ import annotations

import importlib.util
import os
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPTS = HERE.parent / "scripts"


def load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


plugin = load("bb_scope_under_test", HERE / "bb_scope.py")
guard = load("scope_guard_under_test", SCRIPTS / "scope_guard.py")

SCOPE = """\
# sample program
*.example.com
api.target.test
!admin.example.com
"""

HOSTS = [
    "example.com", "www.example.com", "a.b.example.com", "admin.example.com",
    "api.target.test", "target.test", "evil.com", "example.com.evil.com",
    "sub.evil.com", "notexample.com",
]

failures: list[str] = []


def check(label: str, got, want) -> None:
    if got != want:
        failures.append(f"{label}: got {got!r}, want {want!r}")


def main() -> int:
    tmp = Path(tempfile.mkdtemp()) / "scope.txt"
    tmp.write_text(SCOPE)
    os.environ["BB_SCOPE"] = str(tmp)
    os.environ.pop("BB_SCOPE_MODE", None)

    # 1. parser parity with the CLI
    include, exclude = plugin._load(tmp)
    for host in HOSTS:
        got = plugin._in_scope(host, include, exclude)[0]
        want = guard.in_scope(host, guard.load_rules(tmp)[0], guard.load_rules(tmp)[1])[0]
        check(f"parity {host}", got, want)

    # 2. URL arguments
    check("in-scope url", plugin.on_tool_before(
        "browser_navigate", {"url": "https://www.example.com/login"}), None)
    check("out-of-scope url", isinstance(plugin.on_tool_before(
        "web_extract", {"urls": ["https://evil.com/x"]}), plugin.Deny), True)
    check("excluded subdomain", isinstance(plugin.on_tool_before(
        "http_probe", {"url": "https://admin.example.com/"}), plugin.Deny), True)

    # 3. bare host in a shell command
    check("shell bare in-scope", plugin.on_tool_before(
        "run_shell", {"command": "curl https://api.target.test/v1"}), None)
    check("shell bare out-of-scope", isinstance(plugin.on_tool_before(
        "terminal", {"command": "nmap -sV evil.com"}), plugin.Deny), True)

    # 4. infrastructure and loopback
    check("infra github", plugin.on_tool_before(
        "run_shell", {"command": "curl -sSL https://github.com/x/y.tar.gz"}), None)
    check("loopback", plugin.on_tool_before(
        "browser_navigate", {"url": "http://localhost:8080/"}), None)

    # 5. non-network tools are never touched
    check("file read", plugin.on_tool_before(
        "read_file", {"path": "/tmp/evil.com.txt"}), None)

    # 6. fail-closed on a missing scope file
    os.environ["BB_SCOPE"] = str(tmp.parent / "nope.txt")
    plugin._cache = None
    check("missing scope denies", isinstance(plugin.on_tool_before(
        "run_shell", {"command": "curl https://api.target.test"}), plugin.Deny), True)

    os.environ["BB_SCOPE_MODE"] = "warn"
    check("warn mode passes", plugin.on_tool_before(
        "run_shell", {"command": "curl https://api.target.test"}), None)
    os.environ["BB_SCOPE_MODE"] = "off"
    check("off mode passes", plugin.on_tool_before(
        "run_shell", {"command": "curl https://evil.com"}), None)
    os.environ.pop("BB_SCOPE_MODE")

    if failures:
        print(f"FAILED ({len(failures)})")
        for line in failures:
            print(f"  {line}")
        return 1
    print(f"ok — {len(HOSTS)} parity cases + 12 behaviour cases")
    return 0


if __name__ == "__main__":
    sys.exit(main())
