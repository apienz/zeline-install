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
| `ZELINE_VERSION=0.4.6 bash install.sh` | Install a specific PyPI version (default `0.4.7`) |
| `ZELINE_VENV=/opt/zeline-venv bash install.sh` | Use a different virtualenv location (default `~/.venvs/zeline`) |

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
