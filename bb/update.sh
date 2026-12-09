#!/usr/bin/env bash
# Update a provisioned bug bounty workspace from the upstream repo.
#
#   bash bb/update.sh                 # fetch latest, back up, apply
#   bbupdate --check                  # show what would change; touch nothing
#   bbupdate --tools                  # install the pinned recon binaries only
#   bbupdate --keep-local             # never overwrite files edited locally
#   bbupdate --force                  # re-apply even when the commit is unchanged
#   BB_HOME=/opt/bounty bbupdate
#
# Never touched, ever: scope.txt, programs/, results/, logs/, any SOUL.md.
# Every overwrite is backed up under $BB_HOME/.backups/<timestamp>/ first.
set -euo pipefail

REPO="apienz/zeline-install"
BRANCH="main"
TARBALL="https://github.com/${REPO}/archive/refs/heads/${BRANCH}.tar.gz"
API="https://api.github.com/repos/${REPO}/commits/${BRANCH}"

BB_HOME="${BB_HOME:-$HOME/bounty}"
MANIFEST="$BB_HOME/.bb-manifest"
VERSION="$BB_HOME/.bb-version"

MODE="apply"; KEEP_LOCAL=0; FORCE=0
for a in "$@"; do
  case "$a" in
    --check)      MODE="check" ;;
    --baseline)   MODE="baseline" ;;
    --tools)      MODE="tools" ;;
    --keep-local) KEEP_LOCAL=1 ;;
    --force)      FORCE=1 ;;
    -h|--help)    sed -n '2,12p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    *)            printf 'unknown option: %s\n' "$a" >&2; exit 2 ;;
  esac
done

log()  { printf '%s\n' "$*"; }
warn() { printf 'WARNING: %s\n' "$*" >&2; }
die()  { printf 'FAILED: %s\n' "$*" >&2; exit 1; }

hash_of() { sha256sum "$1" 2>/dev/null | cut -d' ' -f1; }

manifest_hash() {  # $1 = target path -> prints recorded hash, or nothing
  [ -f "$MANIFEST" ] || return 0
  awk -F'\t' -v p="$1" '$2 == p { print $1; exit }' "$MANIFEST"
}

[ -d "$BB_HOME" ] || die "no workspace at $BB_HOME — run bb/provision.sh first"

# Whether this box has ever recorded what was installed. Without it every existing
# file looks locally modified, which is true but worth saying out loud.
HAD_BASELINE=0
[ -f "$MANIFEST" ] && HAD_BASELINE=1

# --- tools mode: install the pinned binaries, no file sync -------------------------
# Kept here so a box that bootstrapped this script by hand can get the recon
# toolchain without cloning the repo. Versions match bb/provision.sh.
if [ "$MODE" = "tools" ]; then
  BIN_DIR="$HOME/.local/bin"
  mkdir -p "$BIN_DIR"
  command -v unzip >/dev/null 2>&1 || die "unzip is required to install the toolchain"
  log "Installing recon toolchain into $BIN_DIR"

  while read -r name ver; do
    [ -n "$name" ] || continue
    asset="${name}_${ver}_linux_amd64.zip"
    existing="$(command -v "$name" 2>/dev/null || true)"
    if [ -n "$existing" ]; then
      # `httpx` is a crowded name — another tool ships a binary under it, and the
      # name alone is not evidence that ProjectDiscovery's is installed.
      if [ "$name" != "httpx" ] || "$existing" -version 2>&1 | grep -qi projectdiscovery; then
        log "  $name already present"
        continue
      fi
      log "  $name at $existing is not ProjectDiscovery's — installing the real one"
    fi

    tmp="$(mktemp -d)"
    if curl -fsSL -m 180 -o "$tmp/$asset" \
        "https://github.com/projectdiscovery/$name/releases/download/v$ver/$asset" 2>/dev/null \
       && unzip -qo "$tmp/$asset" -d "$tmp" 2>/dev/null \
       && [ -f "$tmp/$name" ]; then
      install -m 0755 "$tmp/$name" "$BIN_DIR/$name"
      log "  $name $ver installed"
    else
      warn "  $name $ver not installed (download failed) — install manually if needed"
    fi
    rm -rf "$tmp"
  done <<'PINNED'
subfinder 2.6.7
httpx 1.6.9
dnsx 1.2.1
nuclei 3.3.5
katana 1.1.2
naabu 2.3.1
PINNED

  log ""
  log "nuclei needs its templates once: nuclei -update-templates"
  log "check what the agent sees: custom_bb_recon_status"
  exit 0
fi

# --- which agent homes are managed -----------------------------------------------
HOMES=()
for base in "$HOME/.hermes/skills/security" "$HOME/.zeline/skills" "$HOME/.config/zeline/skills"; do
  [ -d "$base" ] && HOMES+=("$base")
done
if [ "${#HOMES[@]}" -eq 0 ]; then
  # A box installed before the skills directory existed has the agent home but not
  # the skills home. Without this fallback, update would silently skip every skill
  # — including the ones that teach the new tools how to be used.
  if [ -d "$HOME/.zeline" ]; then
    HOMES+=("$HOME/.zeline/skills")
  elif [ -d "$HOME/.hermes" ]; then
    HOMES+=("$HOME/.hermes/skills/security")
  else
    warn "no agent home detected; skills will not be updated"
  fi
fi

# --- baseline mode: record what is installed, no network ---------------------------
# Called by provision.sh right after a fresh install, so the first real update knows
# which files are pristine and which the operator has edited.
if [ "$MODE" = "baseline" ]; then
  : > "$MANIFEST"
  add() { if [ -f "$1" ]; then printf '%s\t%s\n' "$(hash_of "$1")" "$1" >> "$MANIFEST"; fi; return 0; }
  for s in scope_guard.py hard_gate.py bbnew; do add "$BB_HOME/scripts/$s"; done
  add "$BB_HOME/update.sh"
  add "$BB_HOME/templates/scope.md"
  for f in "$BB_HOME"/roles/*.md; do add "$f"; done
  for home in "${HOMES[@]}"; do
    while IFS= read -r -d '' f; do add "$f"; done < <(find "$home" -mindepth 2 -type f -print0 2>/dev/null)
  done
  if [ -d "$HOME/.zeline/tools" ]; then
    while IFS= read -r -d '' f; do add "$f"; done \
      < <(find "$HOME/.zeline/tools" -maxdepth 1 -name '*.py' -print0 2>/dev/null)
  fi
  add "$HOME/.zeline/plugins/bb_scope.py"
  log "baseline: $(wc -l < "$MANIFEST" | tr -d ' ') file(s) recorded in $MANIFEST"
  exit 0
fi

# --- fetch ----------------------------------------------------------------------
TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT
log "Fetching $REPO@$BRANCH ..."
curl -fsSL -m 180 "$TARBALL" | tar -xz -C "$TMP" --strip-components=1 2>/dev/null \
  || die "download failed (network or the branch was renamed)"
[ -d "$TMP/bb/skills" ] || die "archive layout unexpected: bb/skills missing"
SRC="$TMP/bb"

LATEST_SHA="$(curl -fsSL -m 20 "$API" 2>/dev/null \
  | python3 -c 'import json,sys; print(json.load(sys.stdin).get("sha",""))' 2>/dev/null || true)"
[ -n "${LATEST_SHA:-}" ] || LATEST_SHA="unknown"

INSTALLED_SHA="none"
[ -f "$VERSION" ] && INSTALLED_SHA="$(cut -d' ' -f1 "$VERSION")"

log "  installed : $INSTALLED_SHA"
log "  latest    : ${LATEST_SHA:0:12}"

if [ "$MODE" = "apply" ] && [ "$FORCE" -eq 0 ] \
   && [ "$INSTALLED_SHA" != "none" ] && [ "$LATEST_SHA" = "$INSTALLED_SHA" ]; then
  log "Already up to date. Use --force to re-apply anyway."
  exit 0
fi

# --- build the work list ---------------------------------------------------------
# Each line: action<TAB>source<TAB>destination
WORK="$TMP/work.tsv"; : > "$WORK"

queue() {  # $1 source file, $2 destination file
  local s="$1" d="$2" old local_h action
  if [ ! -f "$d" ]; then
    action="INSTALL"
  else
    local_h="$(hash_of "$d")"
    old="$(manifest_hash "$d")"
    if [ -n "$old" ] && [ "$old" = "$local_h" ]; then
      action="UPDATE"          # untouched since last install
    else
      action="LOCAL_CHANGE"    # edited locally, or no baseline recorded
    fi
    [ "$(hash_of "$s")" = "$local_h" ] && action="SAME"
  fi
  printf '%s\t%s\t%s\n' "$action" "$s" "$d" >> "$WORK"
}

# scripts
for s in scope_guard.py hard_gate.py bbnew; do
  [ -f "$SRC/scripts/$s" ] && queue "$SRC/scripts/$s" "$BB_HOME/scripts/$s"
done

# templates (scope.txt is the operator's file and is never touched)
[ -f "$SRC/templates/scope.md" ] && queue "$SRC/templates/scope.md" "$BB_HOME/templates/scope.md"

# role briefs pasted into delegate_task context
for f in "$SRC"/roles/*.md; do
  [ -f "$f" ] && queue "$f" "$BB_HOME/roles/$(basename "$f")"
done

# the updater updates itself, so a box installed from a tarball can keep pulling
[ -f "$SRC/update.sh" ] && queue "$SRC/update.sh" "$BB_HOME/update.sh"

# Agent extension points. Zeline only loads tools/plugins from its own data dir,
# so these live outside the workspace and are keyed by absolute path.
ZELINE_HOME="$HOME/.zeline"
if [ -d "$ZELINE_HOME" ]; then
  for f in "$SRC"/tools/*.py; do
    [ -f "$f" ] && queue "$f" "$ZELINE_HOME/tools/$(basename "$f")"
  done
  [ -f "$SRC/plugins/bb_scope.py" ] && \
    queue "$SRC/plugins/bb_scope.py" "$ZELINE_HOME/plugins/bb_scope.py"
fi

# skills -> every managed agent home
if [ "${#HOMES[@]}" -gt 0 ]; then
  for sk in "$SRC"/skills/*/; do
    name="$(basename "$sk")"
    for home in "${HOMES[@]}"; do
      while IFS= read -r -d '' f; do
        rel="${f#"$sk"}"
        queue "$f" "$home/$name/$rel"
      done < <(find "$sk" -type f -print0)
    done
  done
fi

count() { awk -F'\t' -v a="$1" '$1 == a' "$WORK" | wc -l | tr -d ' '; }
n_install=$(count INSTALL); n_update=$(count UPDATE)
n_local=$(count LOCAL_CHANGE); n_same=$(count SAME)

log ""
log "Changes: $n_install new, $n_update updated, $n_local locally modified, $n_same unchanged"

# skills present locally but gone upstream — reported, never deleted
if [ "${#HOMES[@]}" -gt 0 ]; then
  for home in "${HOMES[@]}"; do
    [ -d "$home" ] || continue
    for d in "$home"/*/; do
      [ -d "$d" ] || continue
      name="$(basename "$d")"
      [ -d "$SRC/skills/$name" ] || log "  note: $name exists locally but not upstream (kept)"
    done
  done
fi

if [ "$n_install" -eq 0 ] && [ "$n_update" -eq 0 ] && [ "$n_local" -eq 0 ]; then
  log "Nothing to do."
  [ "$MODE" = "apply" ] && printf '%s %s\n' "$LATEST_SHA" "$(date -u +%Y-%m-%dT%H:%M:%SZ)" > "$VERSION"
  exit 0
fi

if [ "$MODE" = "check" ]; then
  log ""
  log "Would apply:"
  awk -F'\t' '$1 != "SAME" { printf "  %-13s %s\n", $1, $3 }' "$WORK"
  log ""
  log "--check made no changes. Re-run without --check to apply."
  exit 0
fi

# --- apply -----------------------------------------------------------------------
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
BACKUP="$BB_HOME/.backups/$STAMP"
applied=0; backed=0; kept=0

while IFS=$'\t' read -r action src dst; do
  [ "$action" = "SAME" ] && continue

  if [ "$action" = "LOCAL_CHANGE" ] && [ "$KEEP_LOCAL" -eq 1 ]; then
    log "  kept    $dst (locally modified, --keep-local)"
    kept=$((kept + 1))
    continue
  fi

  if [ -f "$dst" ]; then
    mkdir -p "$BACKUP/$(dirname "${dst#$HOME/}")"
    cp -p "$dst" "$BACKUP/${dst#$HOME/}"
    backed=$((backed + 1))
  fi

  mkdir -p "$(dirname "$dst")"
  # Atomic replace: this script overwrites itself, and bash reads its own file as it
  # runs — an in-place rewrite could make it execute a half-written line.
  cp "$src" "$dst.bbnew.$$"
  case "$dst" in
    */scripts/*|*/bbnew|*/update.sh) chmod 755 "$dst.bbnew.$$" ;;
    *)                               chmod 644 "$dst.bbnew.$$" ;;
  esac
  mv -f "$dst.bbnew.$$" "$dst"
  applied=$((applied + 1))
done < "$WORK"

# --- record the new baseline ------------------------------------------------------
# The manifest always stores the hash of the UPSTREAM file, never the on-disk one.
# Otherwise a file kept with --keep-local would be recorded as "clean" and the next
# plain update would overwrite it without ever flagging it again.
: > "$MANIFEST"
while IFS=$'\t' read -r action src dst; do
  printf '%s\t%s\n' "$(hash_of "$src")" "$dst" >> "$MANIFEST"
done < "$WORK"

printf '%s %s\n' "$LATEST_SHA" "$(date -u +%Y-%m-%dT%H:%M:%SZ)" > "$VERSION"

log ""
log "Applied $applied file(s); $backed backed up to $BACKUP"
if [ "$kept" -gt 0 ]; then
  log "Kept $kept locally modified file(s) (--keep-local)"
  log "  they stay flagged; run with --force to revisit them later"
fi
log ""
log "Untouched by design: scope.txt, programs/, results/, logs/, SOUL.md"
if [ "$HAD_BASELINE" -eq 0 ]; then
  log "note: first update on this box — existing files had no recorded baseline,"
  log "      so anything overwritten was backed up to $BACKUP"
fi
[ "$MODE" = "apply" ] && log "Recorded baseline: ${LATEST_SHA:0:12}"

# A box that bootstrapped this script by hand has ~/bounty/update.sh but nothing on
# PATH; wire it up so the next run is just `bbupdate`.
if [ -d "$HOME/.local/bin" ] && [ ! -e "$HOME/.local/bin/bbupdate" ]; then
  ln -sf "$BB_HOME/update.sh" "$HOME/.local/bin/bbupdate"
  log "linked: $HOME/.local/bin/bbupdate → $BB_HOME/update.sh"
fi
