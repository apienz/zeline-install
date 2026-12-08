#!/usr/bin/env bash
# Bug bounty provisioning for Zeline.
#
# Called by install.sh --bugbounty, or run standalone after Zeline is installed.
#
#   bash bb/provision.sh                     # workspace + scripts + skills + tools/plugins
#   bash bb/provision.sh --with-tools        # also install the recon toolchain
#   bash bb/provision.sh --with-browser      # also register the SeleniumBase CDP MCP server
#   BB_HOME=/opt/bounty bash bb/provision.sh
#
# Idempotent: re-running refreshes scripts/templates and never deletes programs.
set -euo pipefail

BB_HOME="${BB_HOME:-$HOME/bounty}"
WITH_TOOLS=0
WITH_BROWSER=0
for arg in "$@"; do
  case "$arg" in
    --with-tools)   WITH_TOOLS=1 ;;
    --with-browser) WITH_BROWSER=1 ;;
    -h|--help)      sed -n '2,10p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    *)              printf 'unknown option: %s\n' "$arg" >&2; exit 2 ;;
  esac
done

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

# role briefs are pasted into delegate_task context — a sub-agent sees nothing else
if [ -d "$HERE/roles" ]; then
  mkdir -p "$BB_HOME/roles"
  for f in "$HERE"/roles/*.md; do
    [ -f "$f" ] && cp "$f" "$BB_HOME/roles/$(basename "$f")"
  done
  log "  roles → $BB_HOME/roles (recon, validator, reporter)"
fi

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

# --- agent extension points -------------------------------------------------------
# Zeline loads custom tools from <data>/tools/*.py and plugins from <data>/plugins.
# Copying them here is what makes the bb_* tools exist inside the agent at all.
ZELINE_HOME="$HOME/.zeline"
if [ -d "$ZELINE_HOME" ]; then
  mkdir -p "$ZELINE_HOME/tools" "$ZELINE_HOME/plugins"
  installed_tools=0
  for f in "$HERE"/tools/*.py; do
    [ -f "$f" ] || continue
    cp "$f" "$ZELINE_HOME/tools/$(basename "$f")"
    installed_tools=$((installed_tools + 1))
  done
  log "  tools → $ZELINE_HOME/tools ($installed_tools file(s))"
  if [ -f "$HERE/plugins/bb_scope.py" ]; then
    cp "$HERE/plugins/bb_scope.py" "$ZELINE_HOME/plugins/bb_scope.py"
    chmod 644 "$ZELINE_HOME/plugins/bb_scope.py"
    log "  plugin → $ZELINE_HOME/plugins/bb_scope.py (enforces scope.txt on every network tool)"
  fi
else
  log "  ~/.zeline not found — run 'zeline setup' first, then re-run this script"
fi

# --- optional browser MCP server ---------------------------------------------------
if [ "$WITH_BROWSER" -eq 1 ]; then
  BROWSER_BIN="$HOME/tools/seleniumbase-mcp/.venv/bin/seleniumbase-cdp"
  if [ ! -x "$BROWSER_BIN" ]; then
    warn "--with-browser: $BROWSER_BIN not found"
    warn "  git clone https://github.com/seleniumbase/seleniumbase-mcp ~/tools/seleniumbase-mcp && (cd it && uv sync)"
  elif [ ! -f "$ZELINE_HOME/config.json" ]; then
    warn "--with-browser: no $ZELINE_HOME/config.json — run 'zeline setup' first"
  else
    python3 - "$ZELINE_HOME/config.json" "$BROWSER_BIN" <<'PY'
import json
import sys

path, command = sys.argv[1], sys.argv[2]
with open(path, encoding="utf-8") as stream:
    config = json.load(stream)
servers = config.setdefault("mcp", {}).setdefault("servers", {})
servers["seleniumbase-cdp"] = {"transport": "stdio", "command": command, "enabled": True}
with open(path, "w", encoding="utf-8") as stream:
    json.dump(config, stream, indent=1)
    stream.write("\n")
print("  browser MCP → mcp.servers.seleniumbase-cdp")
PY
  fi
fi

# --- recon toolchain (optional) --------------------------------------------------
install_tool() {
  local name="$1" ver="$2" asset="${1}_${2}_linux_amd64.zip"
  local existing; existing="$(command -v "$name" 2>/dev/null || true)"
  if [ -n "$existing" ]; then
    # `httpx` is a crowded name — another tool ships a binary under it, and trusting
    # command -v silently kept a non-ProjectDiscovery httpx on PATH.
    if [ "$name" != "httpx" ] || "$existing" -version 2>&1 | grep -qi projectdiscovery; then
      log "  $name already present"
      return 0
    fi
    log "  $name at $existing is not ProjectDiscovery's — installing the real one"
  fi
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

# --- record the installed baseline -------------------------------------------------
# Without this the first update would flag every file as locally modified, because
# it has nothing to compare against.
if [ -x "$BB_HOME/update.sh" ]; then
  if BB_HOME="$BB_HOME" bash "$BB_HOME/update.sh" --baseline >/dev/null 2>&1; then
    log "  baseline recorded (update.sh now knows which files are pristine)"
  else
    warn "could not record the update baseline — updates still work, first run is noisier"
  fi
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
