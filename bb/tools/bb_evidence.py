"""Evidence store: capture, hash, and later verify what a finding rests on.

A report is only as good as its recording. Every artefact written here gets a
SHA-256 and a timestamp in the program's manifest, so a triager can tell whether
the file they were given is the file that was captured.
"""
from __future__ import annotations

import hashlib
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _bbcommon as common  # noqa: E402

_MANIFEST = ".manifest.tsv"
_manifest_path = common.manifest_path


def bb_evidence_save(program: str, label: str, content: str, ext: str = "txt") -> str:
    """Save one artefact into the program's evidence folder with a hash and timestamp.

    program: program folder under programs/
    label: short name of what this is, e.g. "stored-xss-comment"
    content: the text to record (request, response, screenshot note, notes)
    ext: file extension, txt, md, http or json
    """
    if not content.strip():
        return "refusing to save empty evidence"
    path, digest = common.record(program, label, content, ext)
    return f"saved {path}\nsha256 {digest}\nsize {path.stat().st_size} bytes"


def bb_evidence_list(program: str) -> str:
    """List the artefacts recorded for a program, with sizes and hashes.

    program: program folder under programs/
    """
    folder = common.evidence_dir(program)
    files = sorted(p for p in folder.iterdir() if p.is_file() and p.name != _MANIFEST)
    if not files:
        return f"no evidence recorded yet in {folder}"
    lines = []
    for path in files:
        digest = hashlib.sha256(path.read_bytes()).hexdigest()[:16]
        lines.append(f"{path.name:52s} {path.stat().st_size:9d} B  sha256:{digest}")
    return f"{len(files)} artefact(s) in {folder}\n" + "\n".join(lines)


def bb_evidence_verify(program: str) -> str:
    """Re-hash every recorded artefact and report anything that changed on disk.

    program: program folder under programs/
    """
    manifest = _manifest_path(program)
    if not manifest.is_file():
        return f"no manifest in {common.evidence_dir(program)} — nothing to verify"

    folder = common.evidence_dir(program)
    checked = missing = altered = 0
    lines = []
    for raw in manifest.read_text(encoding="utf-8").splitlines():
        parts = raw.split("\t")
        if len(parts) < 3:
            continue
        recorded, label, name = parts[0], parts[1], parts[2]
        path = folder / name
        checked += 1
        if not path.is_file():
            missing += 1
            lines.append(f"MISSING  {label} ({name})")
            continue
        current = hashlib.sha256(path.read_bytes()).hexdigest()
        if current != recorded:
            altered += 1
            lines.append(f"ALTERED  {label} ({name})\n  was {recorded}\n  now {current}")

    verdict = "intact" if not missing and not altered else "PROBLEM"
    head = f"{verdict} — {checked} recorded, {missing} missing, {altered} altered"
    return head if not lines else head + "\n" + "\n".join(lines)
