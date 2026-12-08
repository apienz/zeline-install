"""Scope enforcement for every tool call that reaches the network.

Zeline loads this as a plugin from ``~/.zeline/plugins/``. Returning ``deny(...)``
stops the call before it leaves the process, so "in scope" becomes a property of
the runtime instead of something the model is asked to remember.

    BB_SCOPE        path to scope.txt   (default: ~/bounty/scope.txt)
    BB_SCOPE_MODE   enforce | warn | off (default: enforce)

Fail-closed by design: a missing scope file blocks network tools with a message
that says how to fix it. Use ``BB_SCOPE_MODE=warn`` while a new program is being
set up, then put it back to ``enforce``.

The rule parser mirrors ``bb/scripts/scope_guard.py`` on purpose: the CLI and this
plugin must never disagree about what is in scope. ``bb/plugins/test_bb_scope.py``
holds them to the same host list.
"""
from __future__ import annotations

import os
import re
from pathlib import Path

from zeline.plugins import Deny, deny

_DEFAULT_SCOPE = Path.home() / "bounty" / "scope.txt"

# Hosts used to install, fetch, or query tooling. Never a target, so never worth
# blocking: a using tool that cannot reach its own dependency is broken, not safe.
# RPC endpoints belong here — they are the wire, not the thing under test.
_INFRA = frozenset({
    "github.com", "api.github.com", "codeload.github.com",
    "raw.githubusercontent.com", "objects.githubusercontent.com",
    "pypi.org", "files.pythonhosted.org", "pythonhosted.org",
    "deb.debian.org", "security.debian.org", "archive.ubuntu.com",
    "security.ubuntu.com", "ports.ubuntu.com", "dl.google.com",
    "registry.npmjs.org", "nodejs.org", "sh.rustup.rs", "static.rust-lang.org",
    # public RPC and chain infrastructure
    "binance.org", "llamarpc.com", "ankr.com", "infura.io", "alchemy.com",
    "quicknode.com", "drpc.org", "publicnode.com", "chainstack.com",
    "blockpi.network", "1rpc.io", "blastapi.io", "nodereal.io",
    "onfinality.io", "moralis.io", "gnosischain.com", "arbitrum.io",
    "optimism.io", "base.org", "polygon.technology", "solana.com",
})


def _infra() -> frozenset:
    """Built-in infrastructure hosts, plus anything the operator adds."""
    extra = os.environ.get("BB_SCOPE_INFRA", "")
    if not extra.strip():
        return _INFRA
    added = {item.strip().lower().lstrip(".") for item in extra.split(",") if item.strip()}
    return _INFRA | added

# Tool names that can reach the network. Substring match: Zeline and Hermes spell
# these differently (`terminal`, `run_shell`, `browser_navigate`, ...).
_NETWORK_TOOLS = (
    "shell", "bash", "terminal", "exec", "command", "process", "subprocess",
    "ssh", "scp", "rsync", "curl", "wget", "http", "fetch", "url", "request",
    "browser", "navigate", "web_extract", "download", "socket", "nmap", "probe",
    "python", "script", "recon", "scan", "fuzz", "inject", "exploit", "evm",
    "cast", "forge", "sqlmap", "nuclei", "httpx", "subfinder",
)

# Bare hostnames are only pulled out of shell-like arguments. Doing it everywhere
# would flag search queries and file paths.
_SHELLISH = ("shell", "bash", "terminal", "exec", "command", "process", "subprocess",
             "ssh", "scp", "curl", "wget", "python", "script", "nmap", "sqlmap")

_URL_RE = re.compile(r"https?://[^\s\"'<>)\]}]+", re.I)
_HOST_RE = re.compile(r"\b(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}\b", re.I)
_IPV4_RE = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")

_LOOPBACK = frozenset({"localhost", "127.0.0.1", "0.0.0.0", "::1", "host.docker.internal"})

# (path, mtime_ns, include, exclude) — re-read on change, not on every tool call.
_cache: tuple[str, int, list[str], list[str]] | None = None


def _mode() -> str:
    return os.environ.get("BB_SCOPE_MODE", "enforce").strip().lower() or "enforce"


def _scope_path() -> Path:
    return Path(os.environ.get("BB_SCOPE") or _DEFAULT_SCOPE).expanduser()


def _load(path: Path) -> tuple[list[str], list[str]]:
    """Parse scope rules. Raises ValueError on a file that states no inclusions."""
    global _cache
    stamp = path.stat().st_mtime_ns
    if _cache and _cache[0] == str(path) and _cache[1] == stamp:
        return _cache[2], _cache[3]

    include: list[str] = []
    exclude: list[str] = []
    for raw in path.read_text().splitlines():
        line = raw.split("#", 1)[0].strip().lower()
        if not line:
            continue
        if line.startswith("!"):
            exclude.append(line[1:].strip().lstrip("."))
        else:
            include.append(line.lstrip("."))
    if not include:
        raise ValueError(f"scope file has no include rules: {path}")
    _cache = (str(path), stamp, include, exclude)
    return include, exclude


def _normalise(host: str) -> str:
    host = host.strip().lower()
    host = re.sub(r"^[a-z][a-z0-9+.-]*://", "", host)
    host = host.split("/", 1)[0]
    host = host.split("@")[-1]
    host = host.split(":", 1)[0]
    return host.rstrip(".")


def _matches(host: str, pattern: str) -> bool:
    if pattern.startswith("*."):
        suffix = pattern[2:]
        return host.endswith("." + suffix) and host != suffix
    if "*" in pattern:
        import fnmatch
        return fnmatch.fnmatchcase(host, pattern)
    return host == pattern


def _in_scope(host: str, include: list[str], exclude: list[str]) -> tuple[bool, str]:
    for pattern in exclude:
        if _matches(host, pattern):
            return False, f"excluded by !{pattern}"
    for pattern in include:
        if _matches(host, pattern):
            return True, f"matched {pattern}"
    return False, "no include rule matched"


def _hosts_in(value: str, bare: bool) -> list[str]:
    hosts = []
    for match in _URL_RE.findall(value):
        hosts.append(_normalise(match))
    if bare:
        for match in _HOST_RE.findall(_URL_RE.sub(" ", value)):
            hosts.append(_normalise(match))
        for match in _IPV4_RE.findall(_URL_RE.sub(" ", value)):
            hosts.append(match)
    return hosts


def _candidate_hosts(args: dict, bare: bool) -> list[str]:
    seen: list[str] = []
    stack: list[object] = [args]
    while stack:
        item = stack.pop()
        if isinstance(item, str):
            for host in _hosts_in(item, bare):
                if host not in seen:
                    seen.append(host)
        elif isinstance(item, dict):
            stack.extend(item.values())
        elif isinstance(item, (list, tuple)):
            stack.extend(item)
    return seen


def _network(name: str) -> bool:
    lowered = name.lower()
    return any(token in lowered for token in _NETWORK_TOOLS)


def _shellish(name: str) -> bool:
    lowered = name.lower()
    return any(token in lowered for token in _SHELLISH)


def on_tool_before(name: str, args: dict):
    """Refuse a tool call whose arguments point outside the program's scope."""
    mode = _mode()
    if mode == "off" or not isinstance(args, dict) or not _network(name):
        return None

    path = _scope_path()
    try:
        include, exclude = _load(path)
    except FileNotFoundError:
        if mode == "warn":
            return None
        return deny(
            f"blocked: no scope file at {path}. Create it (one host or *.domain "
            f"per line), set BB_SCOPE to the right path, or set BB_SCOPE_MODE=warn "
            f"while you set the program up."
        )
    except (OSError, ValueError, UnicodeDecodeError) as exc:
        if mode == "warn":
            return None
        return deny(f"blocked: cannot read scope rules from {path} ({type(exc).__name__}).")

    infra = _infra()
    for host in _candidate_hosts(args, bare=_shellish(name)):
        if not host or host in _LOOPBACK or host in infra:
            continue
        if host.endswith(".local") or host.endswith(".internal"):
            continue
        ok, why = _in_scope(host, include, exclude)
        if ok:
            continue
        if mode == "warn":
            return None
        return deny(
            f"blocked: {host} is not in scope ({why}). Scope file: {path}. "
            f"If this is a false positive, add the host to that file — do not "
            f"work around this check."
        )
    return None
