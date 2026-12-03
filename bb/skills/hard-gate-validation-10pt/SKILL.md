---
name: hard-gate-validation-10pt
description: "Use when validating any bug bounty finding (chain or non-chain) before it can be marked verified or submitted. Mandatory 10-point hard gate with auto-reject gate."
version: 1.0.0
author: mas apienz
license: MIT
metadata:
  hermes:
    tags: [bugbounty, validation, hard-gate, evidence, severity, scope]
    related_skills: [finding-validation-3x, bugbounty-workflow-0xkonde, bug-bounty-programs, web-security-audit, evm-contract-audit]
---

# Hard Gate Validation — 10 Poin

Temuan yang valid (tidak di chain) dan temuan valid yang berhasil di chain harus di validasi dengan hard gate!

VALIDASI 10 POIN (wajib & berurutan — semua target, subagent, main agent)
Prinsip: Low tetap VALID & ELIGIBLE selama ada pelanggaran keamanan nyata, in-scope, terbukti, sesuai aturan program — tidak wajib cross-user, ATO, atau dampak CIA besar. Bukti kurang = NEEDS VERIFICATION (bukan OOS otomatis). Langgar aturan/tanpa dampak = INVALID/OOS.

1. Baca rules program lengkap (scope, OOS, eligibility, exclusions, severity, safe harbor, reporting) — jangan putuskan dari ringkasan/asumsi.
2. In-scope: tunjukkan asset/endpoint terdampak + klausul rules + kesesuaian tipe vuln. Di luar cakupan = OOS.
3. Bebas exclusion: cek kategori OOS/exclusion eksplisit. Dampak kecil ≠ otomatis OOS.
4. Kepatuhan: eligibility, safe harbor, batas pengujian, format laporan terpenuhi — pelanggaran aturan tidak boleh diabaikan meski vuln terbukti valid.
5. Trigger → Vulnerable Process → Impact. Cek dampak ke C/I/A/Authentication/Authorization/Security Boundary — tidak wajib kena semua. Dampak terbatas tetap valid (info non-kritis, manipulasi data terbatas, bypass kontrol, leak metadata, gangguan fungsi kecil, pelanggaran policy nyata), selama berbasis bukti bukan hipotetis.
6. PoC live & reproducible (request/response, state change, log, output sistem). Low tidak wajib bukti ATO/end-to-end besar. Hasil scanner tanpa verifikasi manual = tidak cukup.
7. Severity dari dampak terbukti: Low=nyata tapi terbatas; Medium=akses/manipulasi terbatas, bypass kontrol, atau auth violation moderat; High=kompromi signifikan/akses sensitif/dampak luas; Critical=kompromi sistem kritis. Pakai matriks program bila ada. Jangan overclaim/pakai skenario andai, jangan naikkan severity krn kemungkinan teoritis, jangan turunkan hanya krn tak ada account takeover.
8. Security boundary: cek unauth→fungsi terproteksi, User A→data User B, role rendah→aksi role tinggi, Tenant A→resource Tenant B, bypass kontrol, akses di luar hak. PENTING: cross-user/account/tenant/privesc BUKAN syarat wajib untuk Low — satu akun tetap valid jika ada pelanggaran nyata (bukan perilaku normal sistem). Self-XSS/Self-DoS/aksi dalam hak akses normal ≠ otomatis vuln.
9. Checklist 1–8 satu per satu dgn bukti konkret → PASS/FAIL/NEEDS VERIFICATION per poin. Jangan turunkan NEEDS VERIFICATION→FAIL tanpa dasar teknis.
10. Keputusan akhir (pilih satu):
 - VALID & ELIGIBLE — semua syarat terpenuhi, dampak nyata.
 - VALID — LOW SEVERITY — dampak terbatas tapi tetap melanggar boundary/control/policy & sesuai aturan.
 - NEEDS VERIFICATION — bukti/syarat belum cukup.
 - INVALID / OOS — langgar aturan, tanpa dampak qualifying, atau excluded.

AUTO-REJECT GATE
A. No impact — anomali UI tanpa konsekuensi, by-design, false positive, tanpa pelanggaran kontrol/kebijakan.
B. Self-impact tanpa pelanggaran — Self-XSS tanpa jalur ke pihak lain/pelanggaran lain yg diakui, Self-DoS ke diri sendiri, ubah data sendiri via fungsi resmi, aksi dalam hak akses normal.
C. Low-signal/non-exploitable — header/best-practice tanpa dampak terbukti, rate-limit/enumeration non-sensitif, info publik yang memang terbuka, hasil scanner tanpa PoC, social engineering tidak realistis/dilarang.
D. Langgar Safe Harbor — DoS terlarang, eksploitasi transaksi finansial melanggar aturan, pengujian destruktif tanpa izin, lampaui batas pengujian.
E. Prerequisite tak terjangkau — pakai ID/token/secret korban yang realistis tak didapat attacker. Valid hanya jika: acquisition path terbukti / nilai publik / bisa ditebak-dapat realistis / program izinkan eksplisit.

## Integrasi Agent 2 (wajib, tidak menggantikan gerbang yang sudah ada)

- Skill ini adalah gerbang pertama untuk SEMUA validasi Agent 2, temuan chain maupun non-chain. Jalankan 10 poin berurutan dan catat hasil per poin (PASS/FAIL/NEEDS VERIFICATION) beserta bukti konkretnya di indeks validasi program.
- Pemetaan keputusan akhir ke status panel: VALID & ELIGIBLE dan VALID — LOW SEVERITY boleh lanjut ke validasi trio 3 model dan audit anti-overclaim; NEEDS VERIFICATION tetap kandidat; INVALID / OOS dan temuan yang kena AUTO-REJECT GATE A–E dicatat rejected/OOS dengan alasan tertulis.
- Lolos hard gate saja TIDAK membuat finding verified. Verified tetap mensyaratkan checklist lengkap (PoC dapat diulang, kontrol pembanding, dedup tertulis, skill validasi) dan trio validator 3/3 verdict valid. Submit tetap mensyaratkan audit anti-overclaim passed/adjusted, persetujuan final mas apienz untuk finding persis itu, dan proof_file tanda terima.
- "PoC live & reproducible" berarti bukti nyata dari pengujian dalam scope resmi yang terotorisasi. Untuk temuan chain, PoC lokal/fork yang dapat diulang memenuhi poin ini; eksploitasi mainnet/produksi tetap dilarang. Berhenti pada jalur yang membutuhkan kredensial/login, captcha, atau pembayaran.
- Severity akhir memakai dampak terbukti dan matriks program bila ada; klaim hasil audit anti-overclaim (adjusted) adalah klaim yang dikirim bila berbeda.
