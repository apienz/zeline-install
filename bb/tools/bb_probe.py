"""HTTP probing: replay requests, diff privilege levels, test header bypasses.

This is the workhorse for web-app testing. It refuses any URL that scope.txt does
not include, and it writes what it saw into the program's evidence folder so a
finding can be reproduced from the recording rather than from memory.
"""
from __future__ import annotations

import hashlib
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _bbcommon as common  # noqa: E402

_UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"

# Header tricks that make some proxies and origin servers route around their own
# access control. Each is paired with what it is trying to prove.
_BYPASS = (
    ("X-Forwarded-For", "127.0.0.1"),
    ("X-Forwarded-Host", "localhost"),
    ("X-Originating-IP", "127.0.0.1"),
    ("X-Remote-IP", "127.0.0.1"),
    ("X-Remote-Addr", "127.0.0.1"),
    ("X-Client-IP", "127.0.0.1"),
    ("X-Host", "localhost"),
    ("X-Custom-IP-Authorization", "127.0.0.1"),
    ("X-Original-URL", "/"),
    ("X-Rewrite-URL", "/"),
    ("Referer", "http://localhost/"),
)


def _session():
    import requests
    session = requests.Session()
    session.headers.update({"User-Agent": _UA, "Accept": "*/*"})
    return session


def _headers(raw: str) -> dict:
    if not raw or not raw.strip():
        return {}
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ValueError(f"headers must be JSON, e.g. {{\"Authorization\": \"Bearer x\"}} ({exc})")
    if not isinstance(parsed, dict):
        raise ValueError("headers must be a JSON object")
    return {str(k): str(v) for k, v in parsed.items()}


def _record(program: str, label: str, payload: str) -> Path:
    # Goes through common.record so the artefact is hashed into the manifest,
    # not just dropped in the folder.
    return common.record(program, f"probe-{label}", payload)[0]


def _summarise(response) -> str:
    digest = hashlib.sha256(response.content).hexdigest()[:16]
    body = response.text or ""
    return (
        f"HTTP {response.status_code} {response.reason}\n"
        f"length={len(response.content)} sha256={digest}\n"
        f"content-type={response.headers.get('content-type', '-')}\n"
        f"location={response.headers.get('location', '-')}\n"
        f"--- body (first 1500) ---\n{common.tail(body, 1500)}"
    )


def bb_probe_request(url: str, method: str = "GET", headers: str = "", body: str = "",
                     program: str = "", timeout: int = 30, allow_redirects: bool = False) -> str:
    """Replay one HTTP request against an in-scope URL and record the result.

    url: absolute URL, must be in scope
    method: GET, POST, PUT, PATCH, DELETE, OPTIONS or HEAD
    headers: JSON object of headers, e.g. {"Authorization": "Bearer ..."}
    body: raw request body
    program: program folder under programs/ (default: adhoc)
    timeout: seconds before the request is abandoned
    allow_redirects: follow 3xx responses
    """
    try:
        host = common.require_scope(url)
        header_map = _headers(headers)
    except (common.ScopeError, ValueError) as exc:
        return f"REFUSED: {exc}"

    method = method.upper().strip()
    try:
        response = _session().request(
            method, url, headers=header_map, data=body.encode() if body else None,
            timeout=timeout, allow_redirects=allow_redirects,
        )
    except Exception as exc:  # noqa: BLE001 — network errors are data here
        return f"request failed: {type(exc).__name__}: {exc}"

    summary = _summarise(response)
    record = (
        f"{method} {url}\nhost={host}\nheaders={json.dumps(header_map, sort_keys=True)}\n"
        f"body={body}\n\n{summary}\n"
    )
    path = _record(program, host, record)
    return f"{summary}\n--- recorded: {path}"


def bb_probe_diff(url: str, headers_a: str, headers_b: str, program: str = "",
                  method: str = "GET", timeout: int = 30) -> str:
    """Send the same request under two header sets and report what differs.

    Use it to prove a privilege boundary: anonymous vs authenticated, user vs admin.

    url: absolute URL, must be in scope
    headers_a: JSON object for the first request (the baseline)
    headers_b: JSON object for the second request (the variant)
    program: program folder under programs/ (default: adhoc)
    method: HTTP method to use for both
    timeout: seconds before each request is abandoned
    """
    try:
        host = common.require_scope(url)
        first, second = _headers(headers_a), _headers(headers_b)
    except (common.ScopeError, ValueError) as exc:
        return f"REFUSED: {exc}"

    session = _session()
    results = []
    for label, headers in (("A", first), ("B", second)):
        try:
            response = session.request(method.upper(), url, headers=headers, timeout=timeout)
        except Exception as exc:  # noqa: BLE001
            return f"{label} request failed: {type(exc).__name__}: {exc}"
        results.append((label, response))

    (_, a), (_, b) = results
    same_status = a.status_code == b.status_code
    same_length = len(a.content) == len(b.content)
    same_body = a.content == b.content
    verdict = "IDENTICAL" if (same_status and same_body) else "DIFFERS"
    report = (
        f"{verdict} — {method.upper()} {url}\n"
        f"A: {a.status_code} len={len(a.content)} sha={hashlib.sha256(a.content).hexdigest()[:12]}\n"
        f"B: {b.status_code} len={len(b.content)} sha={hashlib.sha256(b.content).hexdigest()[:12]}\n"
        f"same_status={same_status} same_length={same_length} same_body={same_body}\n"
    )
    if not same_body:
        report += f"--- A body (first 600) ---\n{common.tail(a.text or '', 600)}\n"
        report += f"--- B body (first 600) ---\n{common.tail(b.text or '', 600)}\n"

    path = _record(program, f"diff-{host}", report)
    return f"{report}\n--- recorded: {path}"


def bb_probe_bypass(url: str, program: str = "", timeout: int = 20) -> str:
    """Try header-based access-control bypasses against an in-scope URL.

    The baseline response is compared with each variant; any status change is
    worth following up. A 200 here is a lead, not yet a finding — verify by hand.

    url: absolute URL, must be in scope
    program: program folder under programs/ (default: adhoc)
    timeout: seconds per request
    """
    try:
        host = common.require_scope(url)
    except common.ScopeError as exc:
        return f"REFUSED: {exc}"

    session = _session()
    try:
        baseline = session.get(url, timeout=timeout)
    except Exception as exc:  # noqa: BLE001
        return f"baseline failed: {type(exc).__name__}: {exc}"

    lines = [f"baseline: {baseline.status_code} len={len(baseline.content)}"]
    changed = 0
    for name, value in _BYPASS:
        try:
            response = session.get(url, headers={name: value}, timeout=timeout)
        except Exception as exc:  # noqa: BLE001
            lines.append(f"{name:26s} error: {type(exc).__name__}")
            continue
        diff = response.status_code != baseline.status_code or response.content != baseline.content
        changed += 1 if diff else 0
        lines.append(
            f"{name:26s} {response.status_code} len={len(response.content)}"
            f"{'  <-- CHANGED' if diff else ''}"
        )

    report = (
        f"bypass probe on {url} (host {host})\n" + "\n".join(lines) +
        f"\n\n{changed} variant(s) changed the response — verify each by hand before claiming anything."
    )
    path = _record(program, f"bypass-{host}", report)
    return f"{report}\n--- recorded: {path}"


def bb_probe_methods(url: str, timeout: int = 20) -> str:
    """Discover which HTTP methods an in-scope URL accepts.

    url: absolute URL, must be in scope
    timeout: seconds per request
    """
    try:
        common.require_scope(url)
    except common.ScopeError as exc:
        return f"REFUSED: {exc}"

    session = _session()
    lines = []
    for method in ("GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS", "TRACE"):
        try:
            response = session.request(method, url, timeout=timeout, allow_redirects=False)
            lines.append(f"{method:8s} {response.status_code}  allow={response.headers.get('allow', '-')}")
        except Exception as exc:  # noqa: BLE001
            lines.append(f"{method:8s} error: {type(exc).__name__}")
    return f"methods on {url}\n" + "\n".join(lines)
