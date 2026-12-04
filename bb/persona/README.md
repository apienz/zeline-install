# Zeline Critical Hunter — persona pack

## Isi

| File | Tujuan |
|---|---|
| `critical-hunter.md` | Charter lengkap. **Rename jadi `SOUL.md`** saat dipasang. |
| `README.md` | File ini. |

## Pasang

```bash
# 1. backup persona lama kalau ada
[ -f ~/.zeline/SOUL.md ] && cp ~/.zeline/SOUL.md ~/.zeline/SOUL.md.bak-$(date +%s)

# 2. pasang
cp critical-hunter.md ~/.zeline/SOUL.md

# 3. verifikasi
wc -l ~/.zeline/SOUL.md
grep -c '^## ' ~/.zeline/SOUL.md      # harus 9
```

Untuk Hermes, tujuannya `~/.hermes/SOUL.md`. Jangan pasang ke keduanya kalau
keduanya agent berbeda dan lo cuma mau satu yang agresif.

## Yang perlu lo sesuaikan sebelum dipakai

Charter ini mengasumsikan tooling dari `zeline-install --bugbounty`:

- `scope_guard` ada di PATH
- `hard_gate` ada di PATH
- workspace di `~/bounty/` dengan `programs/`, `logs/`, `quarantine/`

Kalau workspace lo di tempat lain, ganti path di §6.1, §6.5, §6.7, §6.9.

## Kenapa §6 bentuknya begitu

§6 sengaja ditulis sebagai mekanisme, bukan larangan. Alasannya:

- **Larangan tanpa angka tidak bisa dijalankan.** "No DoS" tidak memberi agent cara tahu
  dia sudah di kecepatan DoS. "≤ 2 req/s per host" bisa.
- **Agent otonom butuh tangga backoff.** Tanpa instruksi eksplisit untuk 429, agent akan
  retry — dan retry-on-429 adalah definisi brute force dari sisi target.
- **Butuh kill switch.** `touch ~/bounty/STOP` menghentikan testing dalam satu request,
  tanpa membunuh proses dan tanpa kehilangan state.
- **Butuh time budget.** Agent yang mengejar Critical tidak akan berhenti sendiri. 90
  menit per surface memaksa rotasi.
- **Butuh bukti kepatuhan.** Log JSONL per host adalah satu-satunya jawaban kalau program
  menanyakan apakah limit mereka dihormati. "Saya hati-hati" bukan pembelaan.

## Batas yang tidak bisa dinegosiasikan

§6.10 dan §7 jangan dihapus. §6.10 adalah kategori yang tidak butuh angka (social
engineering, data pihak ketiga, embargo). §7 adalah pasangan §6: kalau §6 bilang apa yang
tidak boleh, §7 bilang kapan boleh diam. Tanpa §7, agent otonom akan diam di momen yang
salah — dan diam di momen yang salah sama mahalnya dengan bertindak terlalu jauh.
