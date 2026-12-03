# Instalasi Zeline

Zeline dibuat oleh **Mftrferdinand**. Repository ini hanya berisi panduan instalasi Zeline dari PyPI dan bukan repository resmi Zeline.

Sumber paket yang dipakai: [PyPI zeline 0.4.7](https://pypi.org/project/zeline/0.4.7/).

## Persyaratan

- Ubuntu/Debian (VPS baru umumnya sudah memenuhi syarat ini)
- Python 3.10 atau lebih baru — script akan memasangnya dari apt bila belum ada
- Node.js 18+ bila memakai gateway WhatsApp (opsional, lihat `--with-node`)
- Hak root atau sudo, hanya bila paket sistem memang perlu dipasang

## Instalasi cepat (satu baris)

```bash
curl -fsSL https://raw.githubusercontent.com/apienz/zeline-install/main/install.sh | bash
```

Sekalian Node.js 22 untuk gateway WhatsApp:

```bash
curl -fsSL https://raw.githubusercontent.com/apienz/zeline-install/main/install.sh | bash -s -- --with-node
```

## Instalasi lewat clone

```bash
sudo apt update && sudo apt install -y git
git clone https://github.com/apienz/zeline-install.git
cd zeline-install
bash install.sh
```

Script ini aman dijalankan ulang: virtualenv yang rusak dari percobaan sebelumnya akan dibuat ulang, dan instalasi yang sudah berhasil akan diperbarui ke versi yang sama.

## Setelah instalasi

```bash
~/.venvs/zeline/bin/zeline setup     # isi provider & API key langsung di VPS
~/.venvs/zeline/bin/zeline doctor
~/.venvs/zeline/bin/zeline gateway status
```

Perintah `zeline` juga ditautkan ke `~/.local/bin/zeline` dan folder itu ditambahkan ke PATH di `~/.bashrc`/`~/.profile`, jadi di sesi shell baru cukup ketik `zeline`.

## Opsi

| Opsi | Kegunaan |
|---|---|
| `bash install.sh --with-node` | Sekalian pasang Node.js 22 LTS (NodeSource) untuk gateway WhatsApp |
| `ZELINE_VERSION=0.4.6 bash install.sh` | Pasang versi PyPI tertentu (default `0.4.7`) |
| `ZELINE_VENV=/opt/zeline-venv bash install.sh` | Lokasi virtualenv lain (default `~/.venvs/zeline`) |

## Instalasi manual

```bash
sudo apt update
sudo apt install -y python3 python3-venv python3-pip ca-certificates
python3 -m venv ~/.venvs/zeline
~/.venvs/zeline/bin/python -m pip install --upgrade pip
~/.venvs/zeline/bin/python -m pip install zeline==0.4.7
~/.venvs/zeline/bin/zeline setup
```

## Troubleshooting

| Gejala | Penyebab & perbaikan |
|---|---|
| `ensurepip is not available` / venv gagal dibuat | Paket venv belum terpasang. Jalankan `sudo apt install -y python3-venv` (atau `python3.12-venv` sesuai versi Python), lalu ulangi `bash install.sh` |
| `sudo: command not found` | User biasa tanpa sudo. Jalankan script sebagai root, atau pasang sudo: `apt install -y sudo` sebagai root |
| `zeline: command not found` setelah instalasi | PATH belum memuat `~/.local/bin`. Buka sesi shell baru, atau jalankan `export PATH="$HOME/.local/bin:$PATH"`. Perintah lengkap `~/.venvs/zeline/bin/zeline` selalu bisa dipakai |
| pip gagal unduh / error SSL | Sertifikat CA belum ada di image minimal: `sudo apt install -y ca-certificates`, lalu ulangi |
| Python terdeteksi < 3.10 | VPS lama (mis. Ubuntu 20.04). Pasang Python lebih baru (deadsnakes PPA / paket `python3.11`+) atau pakai image Ubuntu 22.04/24.04 |
| Instalasi gagal di tengah, percobaan berikutnya ikut gagal | Virtualenv setengah jadi. Script kini memperbaikinya otomatis; manual: `rm -rf ~/.venvs/zeline` lalu ulangi |
| Gateway WhatsApp tidak jalan | Node.js belum ada. Jalankan `bash install.sh --with-node` |

## Uninstall

```bash
rm -rf ~/.venvs/zeline ~/.local/bin/zeline
```

Konfigurasi di `~/.zeline` tidak ikut terhapus; hapus manual bila memang tidak dibutuhkan lagi.

## Catatan keamanan

Jalankan `zeline setup` langsung di VPS. Jangan membagikan API key, token bot, folder `~/.zeline`, atau file `.env` ke chat, repository, atau pihak lain.

## Credit

- Zeline: Mftrferdinand
- Paket: PyPI `zeline` 0.4.7
