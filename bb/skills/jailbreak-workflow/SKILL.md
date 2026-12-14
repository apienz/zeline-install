---
name: jailbreak-workflow
description: "Use when building, importing, or running a visual multi-step workflow (graph of steps, bindings, and state) instead of a single-shot prompt — canvas editing, compile to plan or to an executable run, trace inspection, and export back out as a skill."
license: MIT
metadata:
  hermes:
    tags: [workflow, orchestration, pipeline, canvas, multi-step, dsh]
    related_skills: [superagent-v10, dsh-redteam, bb-orchestrator]
---

# Visual workflows

A workflow is a graph of steps with bindings, not a prompt. Use it when a task has stages that must run in order, branch on results, or hand state forward — recon → triage → exploit → report, or fetch → transform → validate → publish.

Source: `Minglink/dsh-jailbreak-workflow` (`plugins/antigravity/skills/jailbreak-workflow`).

## Core loop

1. **Open the canvas** with `workflow_canvas` (pass `workflow` when the name is known); `workflow_studio` shows the side-pane preview.
2. **List / edit / validate** the graph with `jailbreak_workflow`.
3. **Preview** with `compile` and `full: true` — read-only, no execution. Do this before every real run.
4. **Run** by compiling without the preview flag. A fully bound workflow executes through the configured models; an unbound workflow returns a **plan** for the host to follow step by step.
5. **Inspect** with `workflow_trace` using the returned instance ID — do not re-issue calls the trace already answers.

## Library and portability

- The library starts empty. Import a local pack with `workflow_import_pack`, or create a workflow from scratch.
- Export a version with `workflow_export_skill` — the exported artifact is a skill, so a proven pipeline becomes reusable instead of rebuilt.
- `workflow_check_updates` reports the plugin version and any configured workflow catalog.

## State (harness-agnostic mode)

When the workflow is exported as a skill and run outside the DSH host, the model owns the state itself:

- Create `.jailbreak-workflow/runs/{instance}/state.yaml` at the start of the run.
- Update it after each step; the compiled plan gives the initial content.
- Keep the instance name stable across steps — the trace and the state file are keyed by it.

Inside the DSH host, the plugin creates the instance and the model mutates state through the `state` tool instead.

## Compile dialects

The same graph compiles two ways:

- **DSH dialect** — may name tools and plugin actions directly; used when running inside the host.
- **Universal dialect** — names no tools at all; used when the graph is exported as a skill for another harness.

Anything environment-specific (how steps execute, executor reuse, goal setting, skill loading, run status) lives in the dialect layer, not in the graph. Keep both wordings in sync when editing.

## Practical rules

- Validate before running; a broken binding fails mid-run, not at compile time.
- One step, one responsibility — a step that both fetches and judges is two steps.
- Bind explicitly. A step with no binding silently becomes a plan instruction and will not execute.
- Re-read the trace before re-running; most "the workflow is wrong" reports are a stale instance.

## References

- `references/overview.md` — project overview, feature set, and install notes (English README).
- `references/llms.txt` — condensed machine-readable summary of the project.
