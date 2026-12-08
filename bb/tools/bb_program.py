"""Program state: what exists on disk, so an orchestrator plans from facts.

A fan-out is only as good as the decision to start it. These tools answer "what do
we already have, and what is still unproven" before any sub-agent is spawned.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _bbcommon as common  # noqa: E402


def _rules() -> tuple[list[str], list[str]] | tuple[None, None]:
    try:
        guard = common._load_guard()
        return guard.load_rules(common.scope_path())
    except Exception:  # noqa: BLE001 — a missing scope file is reported, not raised
        return None, None


def _human(size: float) -> str:
    for unit in ("B", "KB", "MB"):
        if size < 1024:
            return f"{size:.0f}{unit}"
        size /= 1024.0
    return f"{size:.1f}GB"


def bb_program_state(program: str) -> str:
    """Summarise a program: scope, recon output, evidence, and findings that passed the gate.

    program: program folder under programs/
    """
    root = common.program_root(program)
    include, exclude = _rules()

    scope_line = f"scope file: {common.scope_path()}"
    if include is None or exclude is None:
        scope_line += " — MISSING or unreadable (network tools are blocked)"
    else:
        scope_line += f" — {len(include)} include, {len(exclude)} exclusion"

    recon = root / "recon"
    recon_files = sorted(recon.glob("*.txt")) if recon.is_dir() else []
    recon_total = sum(path.stat().st_size for path in recon_files)
    latest = recon_files[-1].name if recon_files else "none"

    evidence = root / "evidence"
    evidence_files = [p for p in evidence.iterdir() if p.is_file() and p.name != ".manifest.tsv"] \
        if evidence.is_dir() else []
    manifest = evidence / ".manifest.tsv" if evidence.is_dir() else None
    recorded = len(manifest.read_text(encoding="utf-8").splitlines()) if manifest and manifest.is_file() else 0

    findings = _finding_rows(root)
    gated = [row for row in findings if row["verdict"] == "PASS"]
    failed = [row for row in findings if row["verdict"] == "FAIL"]
    ungated = [row for row in findings if row["verdict"] == "-"]

    return (
        f"program: {program} ({root})\n"
        f"{scope_line}\n"
        f"recon:    {len(recon_files)} file(s), {_human(recon_total)}, latest {latest}\n"
        f"evidence: {len(evidence_files)} artefact(s), {recorded} in manifest\n"
        f"findings: {len(findings)} total — {len(gated)} passed gate, "
        f"{len(failed)} failed, {len(ungated)} not gated yet\n"
        + ("\n  next: fan out validation on the ungated ones"
           if ungated else
           "\n  next: nothing ungated — recon or new hypotheses")
    )


def _finding_rows(root: Path) -> list[dict]:
    folder = root / "findings"
    rows: list[dict] = []
    if not folder.is_dir():
        return rows
    for entry in sorted(folder.iterdir()):
        if not entry.is_dir():
            continue
        result = entry / "gate-result.json"
        verdict, passed, total = "-", 0, 0
        if result.is_file():
            try:
                data = json.loads(result.read_text(encoding="utf-8"))
                verdict = str(data.get("verdict", "-"))
                passed = int(data.get("passed", 0))
                total = int(data.get("total", 0))
            except (json.JSONDecodeError, OSError, TypeError, ValueError):
                verdict = "unreadable"
        files = [p for p in entry.iterdir() if p.is_file()]
        poc = entry / "poc.md"
        rows.append({
            "name": entry.name,
            "verdict": verdict,
            "passed": passed,
            "total": total,
            "files": len(files),
            "poc_chars": len(poc.read_text(encoding="utf-8", errors="replace")) if poc.is_file() else 0,
        })
    return rows


def bb_program_findings(program: str) -> str:
    """List a program's findings with their gate verdict, so you know what needs work.

    program: program folder under programs/
    """
    rows = _finding_rows(common.program_root(program))
    if not rows:
        return f"no findings yet under programs/{common.slug(program)}/findings/"

    lines = []
    for row in rows:
        gate = f"{row['verdict']} {row['passed']}/{row['total']}" if row["total"] else "not gated"
        warn = "  <-- poc.md thin" if row["poc_chars"] < 200 else ""
        lines.append(f"{row['name']:28s} {gate:14s} {row['files']} file(s), poc {row['poc_chars']} chars{warn}")
    return f"{len(rows)} finding(s) in {program}\n" + "\n".join(lines)


def bb_program_scope(host: str) -> str:
    """Check one host against scope.txt, with the rule that decided it.

    host: hostname or URL
    """
    try:
        normalised = common.require_scope(host)
    except common.ScopeError as exc:
        return f"OUT — {exc}"
    return f"IN — {normalised} is covered by {common.scope_path()}"
