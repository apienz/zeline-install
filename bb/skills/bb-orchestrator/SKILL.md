---
name: bb-orchestrator
description: "Use when a hunt is broad enough to need parallel sub-agents: recon fan-out, per-hypothesis validation, and report writing, with the real limits of Zeline's delegation and the gates between phases."
license: MIT
metadata:
  hermes:
    tags: [bugbounty, orchestration, subagent, delegation, workflow]
    related_skills: [exploit-dev, chain-builder, superagent, hard-gate-validation-10pt]
---

# Orchestrating a hunt

Fan-out is a cost, not a default. It buys breadth — many hosts, many hypotheses —
and it costs you context isolation: a sub-agent returns only its final answer, so
whatever it learned and did not write down is gone.

Fan out when the work is **wide and independent**. Do it yourself when it is
narrow, or when each step depends on the last.

## The limits are real, not stylistic

These come from Zeline's implementation, so plan inside them:

- **One level.** A sub-agent cannot spawn another (`MAX_SUBAGENT_DEPTH`, default 1).
  Every fan-out is flat; there are no grandchildren.
- **Three at a time.** `MAX_PARALLEL_SUBAGENTS` defaults to 3, capped at 8. Send
  more tasks and they queue.
- **Shared everything.** Same workspace, same `scope.txt`, same profile. A
  sub-agent cannot be given a different scope, only a different instruction.
- **One browser.** The SeleniumBase MCP server holds a single session. Two
  sub-agents driving it at once corrupt each other's flow. Browser work is
  serial — never in a parallel batch.
- **Only the answer comes back.** Intermediate steps never reach you. If a
  sub-agent does not report it, you do not have it.

## Before any fan-out

```
custom_bb_program_state(<program>)
```

Read three things: does `scope.txt` exist and cover the target, what recon output
already exists, and how many findings are ungated. Fanning out without scope
configured means every sub-agent hits a denial and burns its budget learning that.

## Phase 1 — recon (parallel, wide)

One task per *host group* or per *surface*, not per host. Three tasks on three
subdomains beats three tasks on the same subdomain.

```
delegate_task(
  tasks=[
    {"goal": "Map the external surface of app.example.com and record it.",
     "context": "<contents of bb/roles/recon.md>\n\nPROGRAM: acme\nTARGET: app.example.com\nBUDGET: ~40 requests\nKNOWN: login at /login, API under /api/v2",
     "role": "researcher"},
    {"goal": "Map api.example.com and enumerate its endpoints.",
     "context": "<same brief>\n\nPROGRAM: acme\nTARGET: api.example.com\n...",
     "role": "researcher"},
  ]
)
```

`context` must be self-contained: the role brief, the program name, the target,
the request budget, and anything you already know that would otherwise make the
sub-agent re-discover it. It sees none of your conversation.

Demand a specific return shape in the brief. An unstructured answer cannot be
merged across three agents.

## Phase 2 — validation (parallel, one hypothesis per task)

Turn the recon output into hypotheses, then send **one hypothesis per task**. Two
hypotheses in one task means one of them gets the attention and the other gets a
sentence.

```
delegate_task(
  tasks=[
    {"goal": "Determine whether the `sort` parameter on /api/v2/users is injectable.",
     "context": "<contents of bb/roles/validator.md>\n\nPROGRAM: acme\nHYPOTHESIS: ...\nLEAD: GET /api/v2/users?sort=name (recon note: unvalidated, reflected in error text)\nACCOUNTS: use the test account in ~/bounty/programs/acme/accounts.md",
     "role": "worker"},
  ]
)
```

Use `role: "worker"` here. `reviewer` judges finished work; a validator has to go
and do something, and the role brief would fight the task.

## Phase 3 — reporting (serial, verified)

One reporter run per PROVEN finding — never batched, because each writes a
different file and needs the full context of its own evidence.

```
delegate_task(
  goal: "Write the submission-ready report for finding F-003.",
  context: "<contents of bb/roles/reporter.md>\n\nPROGRAM: acme\nFINDING: ~/bounty/programs/acme/findings/F-003\nGATE: PASS 10/10",
  role: "writer",
  verify=true
)
```

`verify=true` runs a second agent that checks the output against the goal. Use it
here, not on validation: a report is judged, a validation is tested.

## Between the phases

Each phase ends at a gate you check yourself. Do not start the next phase on hope.

| After | Check | Stop if |
|---|---|---|
| recon | `custom_bb_program_state` shows new recon files | nothing was written — the task failed |
| validation | each verdict is one of the four, evidence paths exist | verdict is prose instead of a verdict |
| gate | `hard_gate <finding-dir>` exits 0 | it exits non-zero — fix the evidence, do not "improve the wording" |
| report | `bb_evidence_verify` says intact | an artefact changed on disk |

The hard gate is the authority, not the reporter's opinion of its own draft.

## Anti-patterns

- **Fan-out as a substitute for thinking.** Three agents guessing is three times
  the guessing. Form the hypothesis first, then delegate it.
- **Vague goals.** "Hunt for bugs on example.com" returns a survey. "Test whether
  /api/v2/users?sort= is injectable" returns a verdict.
- **Parallel browser work.** Guaranteed to corrupt both runs.
- **Trusting a sub-agent's self-report.** A claim of "PROVEN" without an evidence
  path and a hash is not proven. Check the file exists before you believe it.
- **Re-running a phase that already answered.** If recon found no surface, more
  recon at the same depth finds nothing. Change the approach or stop.

## Recording what the fan-out cost

A run that spends three sub-agents to conclude "no surface" is a result worth
keeping. Write it into the program notes as negative space — the next run should
not pay for the same answer twice.
