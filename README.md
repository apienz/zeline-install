# Zeline Installation

Zeline is created by **Mftrferdinand**. This repository only contains installation instructions for Zeline from PyPI; it is not the official Zeline repository.

Package used: [PyPI zeline 0.4.7](https://pypi.org/project/zeline/0.4.7/).

## Requirements

- Ubuntu/Debian (a fresh VPS usually already meets this)
- Python 3.10 or newer — the script installs it from apt when missing
- Node.js 18+ if you use the WhatsApp gateway (optional, see `--with-node`)
- Root or sudo, only when system packages actually need to be installed

## Quick install (one line)

```bash
curl -fsSL https://raw.githubusercontent.com/apienz/zeline-install/main/install.sh | bash
```

With Node.js 22 for the WhatsApp gateway:

```bash
curl -fsSL https://raw.githubusercontent.com/apienz/zeline-install/main/install.sh | bash -s -- --with-node
```

## Install via clone

```bash
sudo apt update && sudo apt install -y git
git clone https://github.com/apienz/zeline-install.git
cd zeline-install
bash install.sh
```

The script is safe to re-run: a broken virtualenv from a previous attempt is recreated, and a successful installation is simply refreshed to the same version.

## After installation

```bash
~/.venvs/zeline/bin/zeline setup     # enter your provider & API key directly on the VPS
~/.venvs/zeline/bin/zeline doctor
~/.venvs/zeline/bin/zeline gateway status
```

The `zeline` command is also linked to `~/.local/bin/zeline`, and that folder is added to PATH in `~/.bashrc`/`~/.profile`, so in a new shell session you can just type `zeline`.

## Options

| Option | Purpose |
|---|---|
| `bash install.sh --with-node` | Also install Node.js 22 LTS (NodeSource) for the WhatsApp gateway |
| `bash install.sh --bugbounty` | Provision a bug bounty workspace: scripts, skills, templates |
| `bash install.sh --with-tools` | `--bugbounty` plus the recon toolchain (subfinder, httpx, dnsx, nuclei, katana, naabu) |
| `ZELINE_VERSION=0.4.6 bash install.sh` | Install a specific PyPI version (default `0.4.7`) |
| `ZELINE_VENV=/opt/zeline-venv bash install.sh` | Use a different virtualenv location (default `~/.venvs/zeline`) |
| `BB_HOME=/opt/bounty bash install.sh --bugbounty` | Use a different workspace location (default `~/bounty`) |

## Bug bounty mode

`--bugbounty` turns a fresh VPS into a working hunt box. It creates `~/bounty/` with
templates and three tools that exist to stop the two ways a hunt goes wrong: testing
something out of scope, and submitting something that is not a real finding.

```
~/bounty/
├── scope.txt              # machine-readable scope — edit before the first request
├── programs/<name>/       # one directory per program
│   ├── recon/             # subfinder/httpx/naabu/katana output
│   └── evidence/          # captured requests, hashed into .manifest.tsv
├── templates/
├── roles/                 # briefs pasted into delegate_task context
├── scripts/
│   ├── scope_guard.py     # refuse every host outside scope
│   ├── hard_gate.py       # 10-point gate before any submission
│   └── bbnew              # scaffold a new program
├── update.sh              # pull later changes into this box (bbupdate)
└── logs/ results/
```

**Scope guard** — every request should pass through it first. Exclusions always win:

```bash
scope_guard app.example.com          # exit 0 in scope, 1 out of scope
scope_guard --file hosts.txt         # bulk check
curl "$(scope_guard --curl https://app.example.com/api/me)"
```

**Hard gate** — ten checks, split between what can be verified from disk and what the
agent must assert *with a written reason*. An assertion without a reason fails, because
"trust me" is the failure mode it exists to catch:

```bash
hard_gate ~/bounty/programs/acme/findings/F-001
```

It checks scope, a reproducible PoC, evidence files, a comparison control, a written dedup,
a qualifying impact, three reasoned assertions, and a self-contained single-finding report.
It writes `gate-result.json` and exits non-zero unless all ten pass.

### Scope is enforced, not suggested

`bb_scope.py` installs as a Zeline plugin (`~/.zeline/plugins/`). Zeline runs plugins
*before* every tool dispatch — including MCP tools — so a call that names an
out-of-scope host is refused inside the process. The model cannot talk its way past it,
and remembering to pipe through `scope_guard` stops being the safety mechanism.

It fails closed: no `scope.txt` means network tools are blocked, with a message that
says how to fix it.

```bash
BB_SCOPE=~/bounty/scope.txt      # which file to read
BB_SCOPE_MODE=enforce            # enforce (default) | warn | off
BB_SCOPE_INFRA=api.internal.lan  # extra hosts that are infrastructure, never targets
```

GitHub, PyPI, distro mirrors and public RPC endpoints are allowed by default — those
are the wire, not the thing under test.

### Custom tools in `~/.zeline/tools/`

Eighteen tools, all prefixed `custom_bb_`:

| File | Gives the agent |
|---|---|
| `bb_recon.py` | subfinder / httpx / naabu / katana, output under `programs/<p>/recon/` |
| `bb_probe.py` | request replay, privilege diff, header-bypass probe, method discovery |
| `bb_payloads.py` | probe payloads per class, plus encoders (url, url2, html, js, base64, hex) |
| `bb_evidence.py` | save / list / verify artefacts with SHA-256 in a manifest |
| `bb_evm.py` | selector, eth_call, raw storage — read-only, never signs |

Each tool re-checks scope at the moment it is about to send a request, so a tool
invoked from another tool cannot skip the guard. A missing binary degrades to a message
naming what to install; nothing pretends to have run.

`_bbcommon.py` is a helper, not a tool — the leading underscore tells the loader to skip
it. `_bb_scope_selftest.py` holds the plugin and `scope_guard.py` to the same answers on
the same host list; run it after editing either one.

### Skills installed

Into every detected agent home (`~/.hermes/skills/security`, `~/.zeline/skills`, …),
skipped if a skill of that name already exists:

- `superagent` — recon, vuln classes, PoC, reporting references
- `breach` — the arm trigger: one word loads the V10 router, the 168-row skill registry, the 23 red-team playbooks and the workflow engine (~70 KB of index, bodies on demand)
- `superagent-v10` — the full V10 pack: 158 on-demand skills (108 security), 76 CLI tools, router, 24/7 bug-bounty engine, integrity lock
- `dsh-redteam` — 23 field playbooks: recon, fingerprint, scan, credentials, webshells, tunnels, lateral movement
- `jailbreak-workflow` — visual multi-step workflow engine: canvas, compile to plan or run, trace, export as skill
- `bugbounty-workflow-0xkonde` — end-to-end hunt workflow
- `finding-validation-3x` — three-verdict validation before a finding is called verified
- `hard-gate-validation-10pt` — the 10-point validation procedure
- `exploit-dev` — the four-step ladder from suspicion to proof, per-class recipes, stop rule
- `chain-builder` — turning proven Lows into one justified High, with the arithmetic shown
- `bb-orchestrator` — when to fan out, the three phases, and the real delegation limits

### Orchestrating a hunt

`roles/` holds three self-contained briefs — `recon.md`, `validator.md`, `reporter.md`.
A sub-agent sees none of the parent's conversation, so the brief is pasted into
`delegate_task(context=...)` along with the program, the target and a request budget.

The limits are structural, so plan inside them: one level deep (no grandchildren),
three in parallel by default (capped at 8), same workspace and `scope.txt` for everyone,
and only the final answer comes back. The browser server holds a single session, so
browser work is serial — never in a parallel batch.

`custom_bb_program_state(<program>)` is what you read before deciding to fan out: is
scope configured, what recon already exists, how many findings are still ungated.

### Optional browser: `--with-browser`

```bash
bash bb/provision.sh --with-browser
```

Registers `seleniumbase-cdp` (SeleniumBase's Pure CDP MCP server) under `mcp.servers` in
`~/.zeline/config.json`, giving the agent a real browser: authenticated login flows, DOM
inspection, `run_javascript` to prove a payload actually fired, cookies and storage,
screenshots and PDFs as evidence.

It expects a checkout at `~/tools/seleniumbase-mcp` (the installer prints the two
commands if it is missing) and is off by default because it pulls in Chrome.

Three things it does not solve: one browser session per server, so parallel subagents
must serialise or run separate instances; `headless=True` is required on a box with no
display; and `solve_captcha` covers supported challenges, not all of them.

Re-run `bash bb/provision.sh` any time to refresh scripts and templates; existing programs
and `scope.txt` are left untouched. It skips skills that already exist (`FORCE_SKILLS=1`
overwrites them).

### Updating a box that is already provisioned

`provision.sh` is an installer, not an updater: it skips skills that already exist, so a
machine keeps whatever it was first given. To pull later changes — new skills, corrected
scripts, an updated scope template — run the update script on each box:

```bash
bash bb/update.sh --check       # show what would change, touch nothing
bash bb/update.sh               # fetch latest, back up, apply
bash bb/update.sh --keep-local  # never overwrite a file edited by hand
bash bb/update.sh --force       # re-apply even if the commit has not moved
bash bb/update.sh --tools       # install the pinned recon binaries only
```

What it does:

- downloads `main` as a tarball — no git, no deploy key, no auth (the repo is public)
- compares every managed file against a recorded baseline in `<workspace>/.bb-manifest`,
  so a file you edited yourself is flagged `LOCAL_CHANGE` instead of silently replaced
- copies anything it overwrites into `<workspace>/.backups/<timestamp>/` first
- writes the applied commit to `<workspace>/.bb-version`; the next run is a no-op until
  upstream moves

Never touched, by design: `scope.txt`, `programs/`, `results/`, `logs/`, and any
`SOUL.md`. Skills are refreshed in every agent home that exists on the box.

Run it per VPS. With several boxes, run `--check` on each first — it prints the commit
delta and the affected file list without writing anything.

Provisioning copies the updater into the workspace and links it on `PATH`, so a box
installed with `curl | bash` — no repo checkout — runs `bbupdate` instead:

```bash
bbupdate --check
bbupdate
bbupdate --keep-local
bbupdate --tools
```

`--tools` installs the six pinned binaries — `subfinder`, `httpx`, `dnsx`, `nuclei`,
`katana`, `naabu` — into `~/.local/bin` and exits without touching a single file in the
workspace. It exists so a box that bootstrapped the updater with `curl` can get the
recon toolchain without cloning the repo just to run `provision.sh --with-tools`. It is
idempotent, and it verifies `httpx -version` names ProjectDiscovery before deciding that
binary is already the right one. Afterwards `nuclei -update-templates` once, then
`custom_bb_recon_status` shows what the agent can actually see.

### Persona

`bb/persona/critical-hunter.md` is the hunter charter. Provisioning installs it as
`SOUL.md` into each detected agent home — but **never over an existing `SOUL.md`**. If you
already have a persona, it is left alone; merge the charter by hand if you want it.

The charter's section 6 is written as mechanisms rather than prohibitions, because a limit
that cannot be measured is not a limit: request-rate ceilings, a backoff ladder for 429/5xx,
an account budget, a data-quarantine procedure, a `~/bounty/STOP` kill switch, per-surface
time budgets, and a per-host request log that serves as proof of compliance.

Read `bb/persona/README.md` before installing — it lists the paths you may need to adjust.

### Testing rules the tooling assumes

The scripts enforce structure, not judgement. The limits that keep program access alive are
still yours to hold: own accounts only, human pace, no DoS or brute force, no social
engineering, no touching other users' data, one finding per report, and the program's
disclosure window.

## Manual installation

```bash
sudo apt update
sudo apt install -y python3 python3-venv python3-pip ca-certificates
python3 -m venv ~/.venvs/zeline
~/.venvs/zeline/bin/python -m pip install --upgrade pip
~/.venvs/zeline/bin/python -m pip install zeline==0.4.7
~/.venvs/zeline/bin/zeline setup
```

## Troubleshooting

| Symptom | Cause & fix |
|---|---|
| `ensurepip is not available` / venv creation fails | The venv package is not installed. Run `sudo apt install -y python3-venv` (or `python3.12-venv` matching your Python version), then re-run `bash install.sh` |
| `sudo: command not found` | Regular user without sudo. Run the script as root, or install sudo first: `apt install -y sudo` as root |
| `zeline: command not found` after installing | PATH does not include `~/.local/bin` yet. Open a new shell session, or run `export PATH="$HOME/.local/bin:$PATH"`. The full path `~/.venvs/zeline/bin/zeline` always works |
| pip download fails / SSL error | CA certificates are missing on a minimal image: `sudo apt install -y ca-certificates`, then re-run |
| Python detected as < 3.10 | Old VPS (e.g. Ubuntu 20.04). Install a newer Python (deadsnakes PPA / `python3.11`+ package) or use an Ubuntu 22.04/24.04 image |
| Installation failed midway and retries keep failing | Half-finished virtualenv. The script now repairs it automatically; manually: `rm -rf ~/.venvs/zeline`, then re-run |
| WhatsApp gateway does not run | Node.js is missing. Run `bash install.sh --with-node` |

## Uninstall

```bash
rm -rf ~/.venvs/zeline ~/.local/bin/zeline
```

Configuration in `~/.zeline` is not removed; delete it manually if you no longer need it.

## Security note

Run `zeline setup` directly on the VPS. Never share your API key, bot token, the `~/.zeline` folder, or `.env` files in chat, in a repository, or with anyone else.

## Credits

- Zeline: Mftrferdinand
- Package: PyPI `zeline` 0.4.7
