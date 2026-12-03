#!/usr/bin/env bash
# Instalasi Zeline (dibuat oleh Mftrferdinand) dari PyPI untuk Ubuntu/Debian.
#
# Pemakaian:
#   bash install.sh              # instal Zeline saja
#   bash install.sh --with-node  # sekalian instal Node.js 22 (gateway WhatsApp)
#
# Variabel lingkungan opsional:
#   ZELINE_VERSION=0.4.7   versi paket PyPI yang dipasang
#   ZELINE_VENV=/path      lokasi virtualenv (default: ~/.venvs/zeline)
set -euo pipefail

export DEBIAN_FRONTEND=noninteractive

ZELINE_VERSION="${ZELINE_VERSION:-0.4.7}"
WITH_NODE=0
[ "${1:-}" = "--with-node" ] && WITH_NODE=1

log()  { printf '%s\n' "$*"; }
warn() { printf 'PERINGATAN: %s\n' "$*" >&2; }
die()  { printf 'GAGAL: %s\n' "$*" >&2; exit 1; }

# --- Pengguna & home tujuan -------------------------------------------------
# Bila dijalankan lewat `sudo bash install.sh`, pasang untuk pengguna yang
# memanggil sudo, bukan ke /root, supaya `zeline` bisa dijalankan user itu.
TARGET_USER="$(id -un)"
TARGET_HOME="${HOME:-}"
if [ "$(id -u)" -eq 0 ] && [ -n "${SUDO_USER:-}" ] && [ "$SUDO_USER" != "root" ]; then
  TARGET_USER="$SUDO_USER"
  TARGET_HOME="$(getent passwd "$SUDO_USER" | cut -d: -f6)"
fi
if [ -z "$TARGET_HOME" ]; then
  TARGET_HOME="$(getent passwd "$TARGET_USER" | cut -d: -f6)"
fi
[ -n "$TARGET_HOME" ] || die "tidak bisa menentukan folder home untuk user $TARGET_USER"

VENV_DIR="${ZELINE_VENV:-$TARGET_HOME/.venvs/zeline}"
BIN_DIR="$TARGET_HOME/.local/bin"

# --- Hak akses untuk apt ------------------------------------------------------
SUDO=""
CAN_APT=0
if [ "$(id -u)" -eq 0 ]; then
  CAN_APT=1
elif command -v sudo >/dev/null 2>&1; then
  SUDO="sudo"
  CAN_APT=1
fi

# --- Pilih Python >= 3.10 -----------------------------------------------------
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

# --- Instal paket sistem (hanya bila memang dibutuhkan) -----------------------
apt_install_python() {
  command -v apt-get >/dev/null 2>&1 || die \
    "apt-get tidak ditemukan. Script ini untuk Ubuntu/Debian; di distro lain pasang Python >= 3.10 + modul venv secara manual, lalu jalankan ulang."
  [ "$CAN_APT" -eq 1 ] || die \
    "butuh hak root/sudo untuk memasang Python dan paket venv, tapi sudo tidak ditemukan. Jalankan script ini sebagai root, atau pasang sudo dulu."

  log "Memasang paket sistem (python3, venv, pip, ca-certificates, curl, git)..."
  $SUDO apt-get update || warn "apt-get update gagal sebagian; mencoba lanjut dengan daftar paket yang ada."
  if ! $SUDO apt-get install -y python3 python3-venv python3-pip ca-certificates curl git; then
    # Di beberapa rilis, paket venv generik tidak tersedia; coba yang spesifik versi.
    local pyver=""
    if command -v python3 >/dev/null 2>&1; then
      pyver="$(python3 -c 'import sys; print("%d.%d" % sys.version_info[:2])' 2>/dev/null || true)"
    fi
    if [ -n "$pyver" ]; then
      log "Mencoba paket venv spesifik versi: python${pyver}-venv"
      $SUDO apt-get install -y "python${pyver}-venv" ca-certificates curl git \
        || die "instalasi paket sistem gagal. Periksa koneksi dan sumber apt (apt-get update), lalu jalankan ulang."
    else
      die "instalasi paket sistem gagal. Periksa koneksi dan sumber apt (apt-get update), lalu jalankan ulang."
    fi
  fi
}

PY="$(pick_python || true)"
if [ -z "$PY" ]; then
  log "Python >= 3.10 belum ditemukan; memasang dari apt..."
  apt_install_python
  PY="$(pick_python || true)"
  [ -n "$PY" ] || die "Python >= 3.10 tetap tidak ditemukan setelah instalasi apt."
fi
log "Python: $PY ($("$PY" --version 2>&1))"

# --- Buat / perbaiki virtualenv ----------------------------------------------
venv_pip_ok() {
  [ -x "$VENV_DIR/bin/python" ] && "$VENV_DIR/bin/python" -m pip --version >/dev/null 2>&1
}

make_venv() {
  if [ -d "$VENV_DIR" ] && ! venv_pip_ok; then
    log "Virtualenv lama rusak/tidak lengkap; membuat ulang: $VENV_DIR"
    "$PY" -m venv --clear "$VENV_DIR"
  elif [ ! -d "$VENV_DIR" ]; then
    "$PY" -m venv "$VENV_DIR"
  fi
}

mkdir -p "$(dirname "$VENV_DIR")" "$BIN_DIR"
if ! make_venv || ! venv_pip_ok; then
  # Penyebab paling umum di VPS baru: modul ensurepip/venv belum terpasang.
  log "Pembuatan virtualenv gagal; memasang paket venv lalu mencoba lagi..."
  apt_install_python
  PY="$(pick_python || true)"
  [ -n "$PY" ] || die "Python >= 3.10 tidak ditemukan setelah instalasi apt."
  "$PY" -m venv --clear "$VENV_DIR" || die \
    "tetap gagal membuat virtualenv di $VENV_DIR. Coba manual: $PY -m venv $VENV_DIR"
  venv_pip_ok || die "virtualenv terbentuk tapi pip tidak tersedia di $VENV_DIR."
fi

# --- Instal Zeline dari PyPI ---------------------------------------------------
log "Menginstal zeline==$ZELINE_VERSION dari PyPI..."
"$VENV_DIR/bin/python" -m pip install --upgrade pip
"$VENV_DIR/bin/python" -m pip install --retries 5 "zeline==$ZELINE_VERSION"

[ -x "$VENV_DIR/bin/zeline" ] || die "instalasi selesai tapi $VENV_DIR/bin/zeline tidak ditemukan."

ln -sf "$VENV_DIR/bin/zeline" "$BIN_DIR/zeline"

# --- PATH ----------------------------------------------------------------------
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
      log "PATH: $BIN_DIR ditambahkan ke ~/.bashrc dan ~/.profile (berlaku di sesi shell baru)."
    ;;
esac

# --- Node.js (opsional, untuk gateway WhatsApp) --------------------------------
node_ok() {
  command -v node >/dev/null 2>&1 && \
    [ "$(node -e 'console.log(process.versions.node.split(".")[0])' 2>/dev/null || echo 0)" -ge 18 ]
}

if [ "$WITH_NODE" -eq 1 ] && ! node_ok; then
  [ "$CAN_APT" -eq 1 ] || die "--with-node butuh root/sudo untuk memasang Node.js."
  command -v apt-get >/dev/null 2>&1 || die "--with-node hanya didukung di Ubuntu/Debian."
  log "Memasang Node.js 22 LTS (NodeSource)..."
  curl -fsSL https://deb.nodesource.com/setup_22.x | $SUDO bash -
  $SUDO apt-get install -y nodejs
fi

# --- Kepemilikan file bila dijalankan via sudo ---------------------------------
if [ "$(id -u)" -eq 0 ] && [ "$TARGET_USER" != "root" ]; then
  chown -R "$TARGET_USER" "$VENV_DIR" "$BIN_DIR/zeline" 2>/dev/null || true
fi

# --- Verifikasi ------------------------------------------------------------------
# `zeline version` keluar dengan kode non-nol bila cek rilis terbarunya gagal
# (offline/proxy), jadi nilai dari keluaran teksnya, bukan kode keluarnya.
log ""
VER_OUT="$("$VENV_DIR/bin/zeline" version 2>&1 || true)"
case "$VER_OUT" in
  *zeline*) log "$VER_OUT" ;;
  *) die "verifikasi gagal: 'zeline version' tidak memberi keluaran yang valid." ;;
esac
log ""
log "Zeline $ZELINE_VERSION terinstal untuk user $TARGET_USER."
log "Langkah berikutnya:"
log "  1. $VENV_DIR/bin/zeline setup     # isi provider & API key langsung di VPS ini"
log "  2. $VENV_DIR/bin/zeline doctor"
log "  3. $VENV_DIR/bin/zeline gateway status"
if ! node_ok; then
  warn "Node.js >= 18 belum terpasang; gateway WhatsApp membutuhkannya. Pasang dengan: bash install.sh --with-node"
fi
