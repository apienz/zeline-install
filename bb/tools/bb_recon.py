"""Recon wrappers: subfinder, httpx, naabu, katana.

Every entry point refuses to run against a host that scope.txt does not include,
writes its output under programs/<program>/recon/, and degrades to a clear
message when a binary is not installed instead of pretending it worked.
"""
from __future__ import annotations

import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _bbcommon as common  # noqa: E402

_TOOLS = ("subfinder", "httpx", "dnsx", "naabu", "katana", "nuclei")


def _stamp() -> str:
    return time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())


def _pd_httpx(path: str | None) -> bool:
    """ProjectDiscovery httpx answers -version; the Python package does not."""
    if not path:
        return False
    result = common.run([path, "-version"], timeout=15)
    return "projectdiscovery" in (result["out"] + result["err"]).lower()


def _find_pd(name: str) -> str | None:
    """Find a ProjectDiscovery binary, preferring ~/.local/bin.

    The first `httpx` on PATH is frequently another tool entirely, so the name
    alone is not evidence — every candidate has to answer -version properly.
    """
    candidates: list[str] = []
    local = Path.home() / ".local" / "bin" / name
    if local.is_file():
        candidates.append(str(local))
    for folder in (os.environ.get("PATH") or "").split(os.pathsep):
        path = Path(folder) / name
        if path.is_file() and str(path) not in candidates:
            candidates.append(str(path))
    for candidate in candidates:
        if _pd_httpx(candidate):
            return candidate
    return None


def _write(program: str, kind: str, content: str) -> Path:
    path = common.recon_dir(program) / f"{kind}-{_stamp()}.txt"
    path.write_text(content, encoding="utf-8")
    return path


def bb_recon_status() -> str:
    """Report which recon binaries are installed and usable on this box."""
    lines = []
    for name in _TOOLS:
        if name == "httpx":
            found = _find_pd("httpx")
            if found:
                lines.append(f"{name:10s} {found}")
            else:
                shadow = common.which("httpx")
                note = f" (a non-ProjectDiscovery httpx sits at {shadow})" if shadow else ""
                lines.append(f"{name:10s} missing{note}")
            continue
        path = common.which(name)
        lines.append(f"{name:10s} {path}" if path else f"{name:10s} missing")
    return "\n".join(lines)


def bb_recon_subdomains(domain: str, program: str = "", timeout: int = 300) -> str:
    """Enumerate subdomains of an in-scope domain with subfinder.

    domain: apex domain to enumerate, e.g. example.com
    program: program folder under programs/ (default: adhoc)
    timeout: seconds before the run is abandoned
    """
    try:
        host = common.require_scope(domain)
    except common.ScopeError as exc:
        return f"REFUSED: {exc}"
    binary = common.which("subfinder")
    if not binary:
        return "subfinder not installed — install it or use another source for this run"

    result = common.run([binary, "-d", host, "-silent"], timeout=timeout)
    if not result["ok"] and not result["out"].strip():
        return f"subfinder failed: {common.tail(result['err'], 800)}"

    hosts = sorted({line.strip() for line in result["out"].splitlines() if line.strip()})
    path = _write(program, f"subdomains-{host}", "\n".join(hosts) + "\n")
    return f"{len(hosts)} subdomain(s) of {host} -> {path}\n" + common.tail("\n".join(hosts), 2000)


def bb_recon_live(targets: str, program: str = "", timeout: int = 300) -> str:
    """Probe a list of in-scope hosts for live HTTP services with httpx.

    targets: newline- or space-separated hosts, or a path to a file with one per line
    program: program folder under programs/ (default: adhoc)
    timeout: seconds before the run is abandoned
    """
    raw = targets
    candidate = Path(targets)
    if candidate.is_file():
        raw = candidate.read_text(encoding="utf-8", errors="replace")

    wanted = [token for token in raw.replace(",", " ").split() if token]
    if not wanted:
        return "no targets given"

    in_scope, skipped = [], []
    for token in wanted:
        try:
            in_scope.append(common.require_scope(token))
        except common.ScopeError:
            skipped.append(token)
    if not in_scope:
        return f"REFUSED: none of the {len(wanted)} target(s) are in scope"

    binary = _find_pd("httpx")
    if not binary:
        return ("ProjectDiscovery httpx not installed (another tool answers to that "
                "name on this PATH) — run bb/provision.sh --with-tools, or probe "
                "with bb_probe_request instead")

    result = common.run(
        [binary, "-silent", "-status-code", "-title", "-tech-detect", "-no-color"],
        timeout=timeout, stdin_text="\n".join(in_scope) + "\n",
    )
    lines = [line for line in result["out"].splitlines() if line.strip()]
    path = _write(program, "live", "\n".join(lines) + "\n")
    note = f", {len(skipped)} out-of-scope skipped" if skipped else ""
    return f"{len(lines)} live of {len(in_scope)} in scope{note} -> {path}\n" + common.tail("\n".join(lines), 3000)


def bb_recon_ports(host: str, top_ports: str = "100", timeout: int = 300) -> str:
    """Scan an in-scope host's common TCP ports with naabu.

    host: in-scope hostname or IP
    top_ports: how many of the most common ports to try
    timeout: seconds before the run is abandoned
    """
    try:
        target = common.require_scope(host)
    except common.ScopeError as exc:
        return f"REFUSED: {exc}"
    binary = common.which("naabu")
    if not binary:
        return "naabu not installed — install it or scan manually"

    result = common.run([binary, "-host", target, "-silent", "-top-ports", top_ports],
                        timeout=timeout)
    lines = [line for line in result["out"].splitlines() if line.strip()]
    path = _write("adhoc", f"ports-{target}", "\n".join(lines) + "\n")
    return f"{len(lines)} open port(s) on {target} -> {path}\n" + common.tail("\n".join(lines), 1500)


def bb_recon_crawl(url: str, program: str = "", depth: int = 2, timeout: int = 300) -> str:
    """Collect URLs and endpoints from an in-scope site with katana.

    url: starting URL, must be in scope
    program: program folder under programs/ (default: adhoc)
    depth: crawl depth
    timeout: seconds before the run is abandoned
    """
    try:
        target = common.require_scope(url)
    except common.ScopeError as exc:
        return f"REFUSED: {exc}"
    if not url.lower().startswith(("http://", "https://")):
        url = f"https://{url}"
    binary = common.which("katana")
    if not binary:
        return "katana not installed — install it or enumerate endpoints manually"

    result = common.run([binary, "-u", url, "-silent", "-d", str(depth)], timeout=timeout)
    lines = sorted({line.strip() for line in result["out"].splitlines() if line.strip()})
    path = _write(program, f"urls-{target}", "\n".join(lines) + "\n")
    return f"{len(lines)} URL(s) from {target} -> {path}\n" + common.tail("\n".join(lines), 3000)
