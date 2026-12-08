#!/usr/bin/env bash
# Bug bounty provisioning for Zeline.
#
# Called by install.sh --bugbounty, or run standalone after Zeline is installed.
#
#   bash bb/provision.sh                 # workspace + scripts + skills
#   bash bb/provision.sh --with-tools    # also install the recon toolchain
#   BB_HOME=/opt/bounty bash bb/provision.sh
#
# Idempotent: re-running refreshes scripts/templates and never deletes programs.
set -euo pipefail

BB_HOME="${BB_HOME:-$HOME/bounty}"
WITH_TOOLS=0
[ "${1:-}" = "--with-tools" ] && WITH_TOOLS=1

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

log()  { printf '%s\n' "$*"; }
warn() { printf 'WARNING: %s\n' "$*" >&2; }
die()  { printf 'FAILED: %s\n' "$*" >&2; exit 1; }

# --- workspace ------------------------------------------------------------------
log "Creating workspace: $BB_HOME"
mkdir -p "$BB_HOME"/{programs,scripts,templates,logs,results}

# scope.txt is the operator's file — never overwrite an existing one
if [ ! -f "$BB_HOME/scope.txt" ]; then
  cp "$HERE/templates/scope.txt" "$BB_HOME/scope.txt"
  log "  scope.txt created from template (edit it before the first request)"
else
  log "  scope.txt exists — left untouched"
fi

cp "$HERE/templates/scope.md" "$BB_HOME/templates/scope.md"

# --- scripts --------------------------------------------------------------------
log "Installing scripts into $BB_HOME/scripts"
for s in scope_guard.py hard_gate.py bbnew; do
  [ -f "$HERE/scripts/$s" ] || die "missing $HERE/scripts/$s"
  cp "$HERE/scripts/$s" "$BB_HOME/scripts/$s"
  chmod +x "$BB_HOME/scripts/$s"
done

# The updater ships into the workspace too, so a box installed with curl|bash — no repo
# checkout — can still pull later changes.
if [ -f "$HERE/update.sh" ]; then
  cp "$HERE/update.sh" "$BB_HOME/update.sh"
  chmod +x "$BB_HOME/update.sh"
fi

# convenience wrappers on PATH
BIN_DIR="$HOME/.local/bin"
mkdir -p "$BIN_DIR"
for s in scope_guard.py hard_gate.py bbnew; do
  ln -sf "$BB_HOME/scripts/$s" "$BIN_DIR/${s%.py}"
done
[ -f "$BB_HOME/update.sh" ] && ln -sf "$BB_HOME/update.sh" "$BIN_DIR/bbupdate"
log "  linked: scope_guard, hard_gate, bbnew, bbupdate → $BIN_DIR"

# --- skills ---------------------------------------------------------------------
# Install into every agent home that exists, so the same box can host more than one.
install_skills_to() {
  local target="$1"
  mkdir -p "$target"
  local installed=0 skipped=0
  for sk in "$HERE"/skills/*/; do
    local name; name="$(basename "$sk")"
    if [ -d "$target/$name" ] && [ "${FORCE_SKILLS:-0}" -eq 0 ]; then
      skipped=$((skipped + 1))
      continue
    fi
    rm -rf "$target/$name"
    cp -r "$sk" "$target/$name"
    installed=$((installed + 1))
  done
  log "  skills → $target ($installed installed, $skipped kept)"
}

log "Installing skills"
found=0
for base in "$HOME/.hermes/skills/security" "$HOME/.zeline/skills" "$HOME/.config/zeline/skills"; do
  if [ -d "$(dirname "$base")" ]; then
    install_skills_to "$base"
    found=1
  fi
done
if [ "$found" -eq 0 ]; then
  install_skills_to "$HOME/.hermes/skills/security"
  warn "no agent home detected; skills placed in ~/.hermes/skills/security"
fi

# --- recon toolchain (optional) --------------------------------------------------
install_tool() {
  local name="$1" ver="$2" asset="${1}_${2}_linux_amd64.zip"
  command -v "$name" >/dev/null 2>&1 && { log "  $name already present"; return 0; }
  local url="https://github.com/projectdiscovery/$name/releases/download/v$ver/$asset"
  local tmp; tmp="$(mktemp -d)"
  if curl -fsSL -m 120 -o "$tmp/$asset" "$url" 2>/dev/null \
     && unzip -qo "$tmp/$asset" -d "$tmp" 2>/dev/null \
     && [ -f "$tmp/$name" ]; then
    install -m 0755 "$tmp/$name" "$BIN_DIR/$name"
    log "  $name $ver installed"
  else
    warn "  $name $ver not installed (download/build failed) — install manually if needed"
  fi
  rm -rf "$tmp"
}

if [ "$WITH_TOOLS" -eq 1 ]; then
  command -v unzip >/dev/null 2>&1 || warn "unzip missing; tool install may fail (apt install unzip)"
  log "Installing recon toolchain (pinned versions)"
  install_tool subfinder 2.6.7
  install_tool httpx     1.6.9
  install_tool dnsx      1.2.1
  install_tool nuclei    3.3.5
  install_tool katana    1.1.2
  install_tool naabu     2.3.1
  log "  note: nuclei needs templates — run: nuclei -update-templates"
fi

# --- persona ---------------------------------------------------------------------
# The hunter charter ships as persona/critical-hunter.md and is installed as SOUL.md.
# A persona the operator already wrote is never overwritten.
PERSONA_SRC="$HERE/persona/critical-hunter.md"
[ -f "$PERSONA_SRC" ] || PERSONA_SRC="$HERE/persona/SOUL.md"
[ -f "$PERSONA_SRC" ] || PERSONA_SRC="$HERE/SOUL.md"

if [ -f "$PERSONA_SRC" ]; then
  installed_any=0
  for home in "$HOME/.zeline" "$HOME/.hermes"; do
    [ -d "$home" ] || continue
    if [ -f "$home/SOUL.md" ]; then
      log "  $home/SOUL.md exists — left untouched (charter not installed there)"
    else
      cp "$PERSONA_SRC" "$home/SOUL.md"
      log "  persona → $home/SOUL.md"
      installed_any=1
    fi
  done
  [ "$installed_any" -eq 0 ] && \
    log "  persona not installed: every agent home already has a SOUL.md"
else
  warn "no persona found in $HERE/persona — persona not installed"
fi

# --- done ------------------------------------------------------------------------
log ""
log "Bug bounty workspace ready: $BB_HOME"
log ""
log "Next:"
log "  1. edit $BB_HOME/scope.txt for your program"
log "  2. bbnew <program>        # scaffold programs/<program>/"
log "  3. scope_guard <host>     # confirm in scope before any request"
log "  4. hard_gate <finding>    # before any submission"
log "  5. bbupdate --check       # pull later changes on this box"
