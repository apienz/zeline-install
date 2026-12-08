"""Shared helpers for the bb_* custom tools.

The leading underscore keeps Zeline's loader from offering this file as a tool:
it is a helper the other modules import, not a callable surface.

Scope is enforced here as well as in the plugin. The plugin guards every tool
call the agent makes; this guards the moment a tool is about to send a request,
so a tool invoked from another tool cannot skip the check.
"""
from __future__ import annotations

import importlib.util
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path


class ScopeError(RuntimeError):
    """Raised when a target host is outside the program's scope."""


def bb_home() -> Path:
    return Path(os.environ.get("BB_HOME") or (Path.home() / "bounty")).expanduser()


def scope_path() -> Path:
    return Path(os.environ.get("BB_SCOPE") or (bb_home() / "scope.txt")).expanduser()


_guard = None


def _load_guard():
    """Load scope_guard.py from the workspace — one parser, used everywhere."""
    global _guard
    if _guard is not None:
        return _guard
    path = bb_home() / "scripts" / "scope_guard.py"
    if not path.is_file():
        raise ScopeError(f"scope_guard.py missing at {path} — run bb/provision.sh")
    spec = importlib.util.spec_from_file_location("_bb_scope_guard", path)
    if spec is None or spec.loader is None:
        raise ScopeError(f"cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules["_bb_scope_guard"] = module
    spec.loader.exec_module(module)
    _guard = module
    return module


def require_scope(target: str) -> str:
    """Return the normalised host, or raise ScopeError if it is out of scope."""
    guard = _load_guard()
    host = guard.normalise(target)
    if not host:
        raise ScopeError(f"cannot read a host from {target!r}")
    include, exclude = guard.load_rules(scope_path())
    ok, why = guard.in_scope(host, include, exclude)
    if not ok:
        raise ScopeError(
            f"{host} is not in scope ({why}) — scope file: {scope_path()}. "
            f"Add the host there if the program really covers it."
        )
    return host


def slug(text: str, fallback: str = "adhoc") -> str:
    cleaned = re.sub(r"[^a-z0-9._-]+", "-", (text or "").strip().lower()).strip("-")
    return cleaned or fallback


def program_root(program: str) -> Path:
    root = bb_home() / "programs" / slug(program)
    root.mkdir(parents=True, exist_ok=True)
    return root


def evidence_dir(program: str) -> Path:
    path = program_root(program) / "evidence"
    path.mkdir(parents=True, exist_ok=True)
    return path


def recon_dir(program: str) -> Path:
    path = program_root(program) / "recon"
    path.mkdir(parents=True, exist_ok=True)
    return path


def which(name: str) -> str | None:
    return shutil.which(name)


_MANIFEST = ".manifest.tsv"


def manifest_path(program: str) -> Path:
    return evidence_dir(program) / _MANIFEST


def record(program: str, label: str, content: str, ext: str = "txt") -> tuple[Path, str]:
    """Write an artefact and append its hash to the program manifest.

    One implementation for every writer, so nothing lands in the evidence folder
    without a hash a triager can check later.
    """
    import hashlib
    import time

    ext = "".join(character for character in ext if character.isalnum()) or "txt"
    folder = evidence_dir(program)
    stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    path = folder / f"{slug(label, 'evidence')}-{stamp}.{ext}"
    counter = 2
    while path.exists():
        path = folder / f"{slug(label, 'evidence')}-{stamp}-{counter}.{ext}"
        counter += 1

    path.write_text(content, encoding="utf-8")
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    with manifest_path(program).open("a", encoding="utf-8") as stream:
        stream.write(
            f"{digest}\t{label}\t{path.name}\t"
            f"{time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())}\n"
        )
    return path, digest


def run(argv: list[str], timeout: int = 180, stdin_text: str = "") -> dict:
    """Run a command and never raise: every failure mode comes back as data."""
    try:
        proc = subprocess.run(
            argv, capture_output=True, text=True, timeout=timeout, input=stdin_text,
        )
        return {"ok": proc.returncode == 0, "code": proc.returncode,
                "out": proc.stdout, "err": proc.stderr}
    except FileNotFoundError:
        return {"ok": False, "code": 127, "out": "", "err": f"{argv[0]} not installed"}
    except subprocess.TimeoutExpired:
        return {"ok": False, "code": 124, "out": "", "err": f"timed out after {timeout}s"}
    except OSError as exc:
        return {"ok": False, "code": 126, "out": "", "err": f"{type(exc).__name__}: {exc}"}


def tail(text: str, limit: int = 4000) -> str:
    text = text or ""
    if len(text) <= limit:
        return text
    return text[: limit // 2] + f"\n... [{len(text) - limit} chars omitted] ...\n" + text[-limit // 2:]
