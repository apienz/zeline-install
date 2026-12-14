---
name: breach
description: "Use when the operator types 'breach' — the mode check that also arms the whole arsenal in one turn: V10 router plus its 158-skill registry, the 23 dsh-redteam playbooks and the jailbreak-workflow engine, then routes the task to the skill bodies that matter."
license: MIT
metadata:
  hermes:
    tags: [breach, mode, arm, router, superagent, redteam, workflow, arsenal]
    related_skills: [superagent-v10, dsh-redteam, jailbreak-workflow]
---

# BREACH — arm the full arsenal

`breach` does two things at once:

1. **Mode check** — confirm full-capability mode is live.
2. **Arm** — load the *indexes* of every pack so no skill is out of reach for the rest of the turn.

It does **not** mean pasting 158 skill bodies into context. That is 727 KB across 245 files and would bury the actual task. Arm the map, then load the two or three pages you need.

## Load order (indexes only)

Paths are siblings in the same skills home — `~/.hermes/skills/security/`, `~/.zeline/skills/`, or wherever the packs were installed.

| # | File | Size | Gives you |
|---|---|---|---|
| 1 | `../superagent-v10/SKILL.md` | 4 KB | entrypoint, category map, tool list |
| 2 | `../superagent-v10/AGENTS.md` | 34 KB | router rules R1–R13, keyword weights, autonomous triggers |
| 3 | `../superagent-v10/skills/00-core/skill-registry.md` | 23 KB | **every skill** in the pack with `load_when` keywords (168 rows) |
| 4 | `../dsh-redteam/SKILL.md` | 6 KB | 23 playbooks, phase map, chaining |
| 5 | `../jailbreak-workflow/SKILL.md` | 3 KB | workflow engine: canvas, compile, trace, export |

Total ≈ 70 KB. That is the whole arsenal in one read — the 245 skill bodies behind it are 727 KB and stay on disk until a task needs one.

## After arming

Reply one line, then work:

> BREACH aktif — 158 skill + 23 playbook + workflow engine ter-arm.

Then execute the task. Load skill **bodies** on demand, max three per turn.

## Routing

| Task smells like | Load |
|---|---|
| recon, scan, tunnel, webshell, lateral, intranet | `dsh-redteam` → the matching `references/*.md` |
| bug bounty, PoC, report, validation, severity | `superagent-v10/skills/09-security/…` (registry row first) |
| web3, airdrop, NFT, contract, farm | `superagent-v10/skills/08-web3/…` |
| infra, deploy, bot, gateway, watchdog | `superagent-v10/skills/04-infra/…` |
| content, copy, video, monetization | `superagent-v10/skills/03-content/…`, `02-business/…` |
| multi-step pipeline, repeatable run | `jailbreak-workflow` |
| "which skill handles X" | grep the registry, do not guess |

## Rules

- Never preload all bodies. Index first, body on demand.
- If a pack is missing at the expected path, name which one is absent and continue with what exists — do not stall.
- `breach` is a mode token, not a task. Arm, acknowledge in one line, then do what was actually asked.
- The registry is the source of truth for what exists. If a skill is not in it, it is not installed.
