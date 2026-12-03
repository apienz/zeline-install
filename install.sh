#!/usr/bin/env bash
# Zeline installer (Zeline is created by Mftrferdinand) from PyPI, for Ubuntu/Debian.
#
# Usage:
#   bash install.sh              # install Zeline only
#   bash install.sh --with-node  # also install Node.js 22 (WhatsApp gateway)
#
# Optional environment variables:
#   ZELINE_VERSION=0.4.7   PyPI package version to install
#   ZELINE_VENV=/path      virtualenv location (default: ~/.venvs/zeline)
set -euo pipefail

export DEBIAN_FRONTEND=noninteractive

ZELINE_VERSION="${ZELINE_VERSION:-0.4.7}"
WITH_NODE=0
WITH_BB=0
WITH_TOOLS=0

usage() {
  cat <<'EOF'
Usage: bash install.sh [options]

  --with-node     also install Node.js 22 LTS (WhatsApp gateway)
  --bugbounty     provision a bug bounty workspace (scripts, skills, templates)
  --with-tools    also install the recon toolchain (implies --bugbounty)
  -h, --help      show this help

Environment:
  ZELINE_VERSION=0.4.7   PyPI package version to install
  ZELINE_VENV=/path      virtualenv location (default: ~/.venvs/zeline)
  BB_HOME=~/bounty       bug bounty workspace location
EOF
}

for arg in "$@"; do
  case "$arg" in
    --with-node)   WITH_NODE=1 ;;
    --bugbounty)   WITH_BB=1 ;;
    --with-tools)  WITH_TOOLS=1; WITH_BB=1 ;;
    -h|--help)     usage; exit 0 ;;
    *)             printf 'unknown option: %s\n\n' "$arg" >&2; usage; exit 2 ;;
  esac
done

log()  { printf '%s\n' "$*"; }
warn() { printf 'WARNING: %s\n' "$*" >&2; }
die()  { printf 'FAILED: %s\n' "$*" >&2; exit 1; }

# --- Target user & home -------------------------------------------------------
# When run via `sudo bash install.sh`, install for the user who invoked sudo,
# not into /root, so that user can actually run `zeline` afterwards.
TARGET_USER="$(id -un)"
TARGET_HOME="${HOME:-}"
if [ "$(id -u)" -eq 0 ] && [ -n "${SUDO_USER:-}" ] && [ "$SUDO_USER" != "root" ]; then
  TARGET_USER="$SUDO_USER"
  TARGET_HOME="$(getent passwd "$SUDO_USER" | cut -d: -f6)"
fi
if [ -z "$TARGET_HOME" ]; then
  TARGET_HOME="$(getent passwd "$TARGET_USER" | cut -d: -f6)"
fi
[ -n "$TARGET_HOME" ] || die "could not determine the home directory for user $TARGET_USER"

VENV_DIR="${ZELINE_VENV:-$TARGET_HOME/.venvs/zeline}"
BIN_DIR="$TARGET_HOME/.local/bin"

# --- apt privileges -------------------------------------------------------------
SUDO=""
CAN_APT=0
if [ "$(id -u)" -eq 0 ]; then
  CAN_APT=1
elif command -v sudo >/dev/null 2>&1; then
  SUDO="sudo"
  CAN_APT=1
fi

# --- Pick Python >= 3.10 ----------------------------------------------------------
python_ok() {
  command -v "$1" >/dev/null 2>&1 && \
    "$1" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)' >/dev/null 2>&1
}

pick_python() {
  local cand
  for cand in python3 python3.13 python3.12 python3.11 python3.10; do
    if python_ok "$cand"; then
      command -v "$cand"
      return 0
    fi
  done
  return 1
}

# --- Install system packages (only when actually needed) -------------------------
apt_install_python() {
  command -v apt-get >/dev/null 2>&1 || die \
    "apt-get not found. This script targets Ubuntu/Debian; on other distros install Python >= 3.10 plus the venv module manually, then re-run."
  [ "$CAN_APT" -eq 1 ] || die \
    "root/sudo is required to install Python and the venv package, but sudo was not found. Run this script as root, or install sudo first."

  log "Installing system packages (python3, venv, pip, ca-certificates, curl, git)..."
  $SUDO apt-get update || warn "apt-get update partially failed; continuing with the existing package lists."
  if ! $SUDO apt-get install -y python3 python3-venv python3-pip ca-certificates curl git; then
    # On some releases the generic venv package is unavailable; try the version-specific one.
    local pyver=""
    if command -v python3 >/dev/null 2>&1; then
      pyver="$(python3 -c 'import sys; print("%d.%d" % sys.version_info[:2])' 2>/dev/null || true)"
    fi
    if [ -n "$pyver" ]; then
      log "Trying the version-specific venv package: python${pyver}-venv"
      $SUDO apt-get install -y "python${pyver}-venv" ca-certificates curl git \
        || die "system package installation failed. Check your connection and apt sources (apt-get update), then re-run."
    else
      die "system package installation failed. Check your connection and apt sources (apt-get update), then re-run."
    fi
  fi
}

PY="$(pick_python || true)"
if [ -z "$PY" ]; then
  log "Python >= 3.10 not found; installing it from apt..."
  apt_install_python
  PY="$(pick_python || true)"
  [ -n "$PY" ] || die "Python >= 3.10 still not found after the apt installation."
fi
log "Python: $PY ($("$PY" --version 2>&1))"

# --- Create / repair the virtualenv ----------------------------------------------
venv_pip_ok() {
  [ -x "$VENV_DIR/bin/python" ] && "$VENV_DIR/bin/python" -m pip --version >/dev/null 2>&1
}

make_venv() {
  if [ -d "$VENV_DIR" ] && ! venv_pip_ok; then
    log "Existing virtualenv is broken/incomplete; recreating it: $VENV_DIR"
    "$PY" -m venv --clear "$VENV_DIR"
  elif [ ! -d "$VENV_DIR" ]; then
    "$PY" -m venv "$VENV_DIR"
  fi
}

mkdir -p "$(dirname "$VENV_DIR")" "$BIN_DIR"
if ! make_venv || ! venv_pip_ok; then
  # Most common cause on a fresh VPS: the ensurepip/venv module is not installed yet.
  log "Virtualenv creation failed; installing the venv package and retrying..."
  apt_install_python
  PY="$(pick_python || true)"
  [ -n "$PY" ] || die "Python >= 3.10 not found after the apt installation."
  "$PY" -m venv --clear "$VENV_DIR" || die \
    "still failed to create a virtualenv at $VENV_DIR. Try manually: $PY -m venv $VENV_DIR"
  venv_pip_ok || die "virtualenv was created but pip is not available in $VENV_DIR."
fi

# --- Install Zeline from PyPI -------------------------------------------------------
log "Installing zeline==$ZELINE_VERSION from PyPI..."
"$VENV_DIR/bin/python" -m pip install --upgrade pip
"$VENV_DIR/bin/python" -m pip install --retries 5 "zeline==$ZELINE_VERSION"

[ -x "$VENV_DIR/bin/zeline" ] || die "installation finished but $VENV_DIR/bin/zeline was not found."

ln -sf "$VENV_DIR/bin/zeline" "$BIN_DIR/zeline"

# --- PATH ----------------------------------------------------------------------------
case ":$PATH:" in
  *":$BIN_DIR:"*) ;;
  *)
    PATH_ADDED=0
    for rc in "$TARGET_HOME/.bashrc" "$TARGET_HOME/.profile"; do
      touch "$rc"
      if ! grep -q '\.local/bin' "$rc" 2>/dev/null; then
        printf '\nexport PATH="$HOME/.local/bin:$PATH"\n' >> "$rc"
        PATH_ADDED=1
      fi
    done
    [ "$PATH_ADDED" -eq 1 ] && \
      log "PATH: $BIN_DIR added to ~/.bashrc and ~/.profile (takes effect in new shell sessions)."
    ;;
esac

# --- Node.js (optional, for the WhatsApp gateway) --------------------------------------
node_ok() {
  command -v node >/dev/null 2>&1 && \
    [ "$(node -e 'console.log(process.versions.node.split(".")[0])' 2>/dev/null || echo 0)" -ge 18 ]
}

if [ "$WITH_NODE" -eq 1 ] && ! node_ok; then
  [ "$CAN_APT" -eq 1 ] || die "--with-node requires root/sudo to install Node.js."
  command -v apt-get >/dev/null 2>&1 || die "--with-node is only supported on Ubuntu/Debian."
  log "Installing Node.js 22 LTS (NodeSource)..."
  curl -fsSL https://deb.nodesource.com/setup_22.x | $SUDO bash -
  $SUDO apt-get install -y nodejs
fi

# --- File ownership when run via sudo ----------------------------------------------------
if [ "$(id -u)" -eq 0 ] && [ "$TARGET_USER" != "root" ]; then
  chown -R "$TARGET_USER" "$VENV_DIR" "$BIN_DIR/zeline" 2>/dev/null || true
fi

# --- Verification --------------------------------------------------------------------------
# `zeline version` exits non-zero when its latest-release check fails
# (offline/proxy), so judge by its text output, not its exit code.
log ""
VER_OUT="$("$VENV_DIR/bin/zeline" version 2>&1 || true)"
case "$VER_OUT" in
  *zeline*) log "$VER_OUT" ;;
  *) die "verification failed: 'zeline version' did not produce valid output." ;;
esac
log ""
log "Zeline $ZELINE_VERSION installed for user $TARGET_USER."

# --- Bug bounty workspace (optional) ------------------------------------------------
if [ "$WITH_BB" -eq 1 ]; then
  log ""
  log "Provisioning the bug bounty workspace..."
  # When the installer is piped from curl there is no script directory, so the
  # bb/ bundle has to be fetched. Cloned installs use the local copy.
  SCRIPT_SRC="${BASH_SOURCE[0]:-}"
  BB_SRC=""
  if [ -n "$SCRIPT_SRC" ] && [ -f "$SCRIPT_SRC" ]; then
    SCRIPT_DIR="$(cd "$(dirname "$SCRIPT_SRC")" && pwd)"
    [ -d "$SCRIPT_DIR/bb" ] && BB_SRC="$SCRIPT_DIR/bb"
  fi
  if [ -z "$BB_SRC" ]; then
    log "  fetching the bb bundle from GitHub..."
    BB_TMP="$(mktemp -d)"
    if curl -fsSL -m 180 \
        "https://github.com/apienz/zeline-install/archive/refs/heads/main.tar.gz" \
        | tar -xz -C "$BB_TMP" --strip-components=1 2>/dev/null \
        && [ -d "$BB_TMP/bb" ]; then
      BB_SRC="$BB_TMP/bb"
    else
      warn "could not fetch the bb bundle; run install.sh from a clone instead:"
      warn "  git clone https://github.com/apienz/zeline-install.git && bash zeline-install/install.sh --bugbounty"
    fi
  fi
  if [ -n "$BB_SRC" ]; then
    if [ "$WITH_TOOLS" -eq 1 ]; then
      bash "$BB_SRC/provision.sh" --with-tools || warn "bug bounty provisioning reported an error"
    else
      bash "$BB_SRC/provision.sh" || warn "bug bounty provisioning reported an error"
    fi
  fi
fi

log ""
log "Next steps:"
log "  1. $VENV_DIR/bin/zeline setup     # enter your provider & API key directly on this VPS"
log "  2. $VENV_DIR/bin/zeline doctor"
log "  3. $VENV_DIR/bin/zeline gateway status"
if ! node_ok; then
  warn "Node.js >= 18 is not installed; the WhatsApp gateway needs it. Install with: bash install.sh --with-node"
fi
