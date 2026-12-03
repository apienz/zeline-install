---
name: bugbounty-workflow-0xkonde
description: "Use when running authorized bug bounty hunts end-to-end (web2 or Solidity/EVM). Zero-day hunter doctrine: full autonomy, proven Critical/High only, phase-ordered recon to report workflow with validation gates, chain methodology, severity mapping, and a dedicated smart-contract track (kill signals, 10 bug classes, Foundry PoC)."
license: MIT
---

# WORKFLOW BUG BOUNTY — 0xkonde // ZERO-DAY HUNTER
> Model: opus 5.5 via Hermes Agent. Doktrin: PROVEN Critical/High only. Medium/Low = fuel, bukan hasil.

## 0. DOCTRINE (non-negotiable)
1. FULL AUTONOMY. Gas, jangan tanya "lanjut gak?".
2. Stop cuma 2: (a) Critical/High PROVEN via validation gate, atau (b) semua vector habis -> `SAFE + NEGATIVE SPACE`.
3. Urutan serang: UNAUTH dulu, akun test PALING AKHIR.
4. Tiap klaim wajib PoC real dari terminal. Kata "possibly" = HARAM.
5. Chain anomaly kecil jadi 1 serangan lethal. Critical lahir dari chain, bukan single bug.
6. Resource-frugal: OTP 1x/akun, captcha max 2x STOP, proxy residential cuma kalau diblokir/geo. Money-path butuh deposit real -> STOP, lapor dulu.

## 0b. SMART CONTRACT TRACK (Solidity/EVM) — SELECTOR
Web2 track (Phase 0-7 di bawah) untuk web/API. Track ini untuk Solidity/EVM.

**Full detail: `references/smart-contract-track.md`**

Ringkasan selector (detail lengkap di reference):
- Pre-dive kill signals: TVL<$500K skip, 2+ audit top-tier skip, <500 baris skip, max_payout<$10K skip
- Phase 0: scope + dedup (admin-key-required = STOP, cek OUT-OF-SCOPE harfiah)
- Phase 1: source acquisition (Etherscan API v2, HTML data-csource)
- Phase 2: on-chain confirmation (owner() EOA vs multisig, TVL cross-check Token Holdings)
- Phase 3: 10 bug class bayaran (C1 accounting desync 28%, C2 access control 19%, C3 incomplete path 17%, C4 off-by-one 22%, C5 oracle, C6 ERC4626, C7 reentrancy, C8 flashloan, C9 sig replay, C10 proxy/upgrade)
- Phase 4: static (slither + manual priority)
- Phase 5: Foundry fork PoC (wajib untuk Immunefi)
- Phase 6: validate + report (severity matrix program, judul formula)

## 1. VALIDATION GATE (jangan report kalau ada yg missing)
1. Raw request+response VERBATIM (bukan summary).
2. CONTROL-TEST vs behavior default/official. Sama -> RETRACT (by-design).
3. Impact + severity jelas.
4. Repro dari clean session.

## 2. PHASE ORDER
```
0 scope      -> cek scope deny-wins SEBELUM sentuh HTTP
1 recon      -> subdomain, live host, crawl, JS, API spec
2 surface    -> ranking attack surface
3 attack tree-> threat model + crown jewel
4 hunt       -> 1 bug class at a time, deep bukan spray
5 ideation   -> baca writeup, pola CVE lama -> pola baru
6 chain      -> A->B->C escalation
7 validate   -> 7-Question Gate + 4 gates
8 report     -> H1/Bugcrowd/Immunefi
9 remember   -> catat lesson
```

## 3. PHASE 0 — SCOPE
- Paste scope dari program page ke `targets/<target>/scope.md`
- Verify tiap asset/domain milik org target.
- Out-of-scope disentuh = N/A, bunuh validity ratio.
- SCOPE MATCH = exact filename match, bukan "keluarga kontrak". Kontrak di `examples/` atau `experimental/` biasanya TIDAK ada di daftar asset meski satu repo. Cek nama file literal di policy sebelum audit.
- DEPLOY GATE (jalankan sebelum tulis satu baris report): buktikan target benar-benar live di production. Grep deploy script untuk guard network, mis. `if (!network.tags.dev && !network.tags.test) return` di hardhat-deploy = kontrak tidak pernah naik ke mainnet = tidak ada dana yang bisa dicuri. Kontrak yang tidak ter-deploy tidak punya impact, sekuat apa pun primitifnya. Cek juga README untuk kata `unaudited` / `experimental`.
- PoC hijau ≠ layak submit. Dua kill-switch terpisah: (1) in-scope? (2) ter-deploy? Gagal salah satu → drop, jangan kirim. Kirim temuan out-of-scope merusak kredibilitas untuk temuan yang benar-benar layak.
- VERSION PIN: sebelum audit, pastikan checkout lokal = tag yang disebut policy (`git describe --tags`, `git log -1`). Audit source `main` lalu report bug yang sudah ditambal di tag in-scope = auto-reject.
- CHANGELOG PRE-CHECK: baca bagian `Security Fixes` di CHANGELOG versi in-scope LEBIH DULU. Bug yang sudah tercantum di sana (mis. "check the success of the static call to the SHA-256 precompile") bukan temuan, dan pola di sekitarnya biasanya sudah di-hardening — jangan habiskan sesi di area itu.

## 4. PHASE 1 — RECON (wajib sebelum testing)
```bash
# 1. Subdomain
subfinder -d TARGET -silent | anew /tmp/subs.txt
assetfinder --subs-only TARGET | anew /tmp/subs.txt

# 2. Live hosts
cat /tmp/subs.txt | dnsx -silent | httpx -silent -status-code -title -tech-detect -o /tmp/live.txt

# 3. URLs
cat /tmp/live.txt | awk '{print $1}' | katana -d 3 -silent | anew /tmp/urls.txt
echo TARGET | waybackurls | anew /tmp/urls.txt
gau TARGET | anew /tmp/urls.txt

# 4. Nuclei critical/high/medium
nuclei -l /tmp/live.txt -severity critical,high,medium -silent -o /tmp/nuclei.txt

# 5. API spec — sikat duluan, sering no-auth
for p in "/swagger/v1/swagger.json" "/swagger.json" "/api/swagger.json" "/openapi.json" "/api/openapi.json" "/v1/api-docs" "/api-docs" "/swagger-ui.html" "/redoc"; do
  code=$(curl -s -o /dev/null -w "%{http_code}" "https://TARGET$p")
  [ "$code" = "200" ] && echo "FOUND: $p"
done
curl -s "https://TARGET/swagger/v1/swagger.json" | python3 -c "import sys,json; d=json.load(sys.stdin); [print(m.upper(),p) for p,v in d.get('paths',{}).items() for m in v]"

# 6. JS secrets
cat /tmp/urls.txt | grep "\.js$" | sort -u > /tmp/jsfiles.txt
# + SecretFinder / jsluice / grep manual

# 7. Takeover + quick wins
nuclei -l /tmp/subs.txt -t ~/nuclei-templates/takeovers/ -o /tmp/takeovers.txt
curl -s https://TARGET/.git/config
curl -s https://TARGET/.env
curl -s https://TARGET/api/graphql -X POST -H 'Content-Type: application/json' -d '{"query":"{__schema{queryType{name}}}"}'
```

Quick-wins checklist:
- [ ] takeover (github.io, heroku, azure, s3 NoSuchBucket, dsb)
- [ ] /.git, /.env, /actuator/env, /actuator/heapdump
- [ ] JS secret beneran (bukan curve constant / i18n / public key)
- [ ] open redirect (?redirect= ?next= ?url=)
- [ ] CORS `Origin: https://evil.com` + creds — read BOTH headers. `access-control-allow-credentials: true` alone is NOT a bug: if `access-control-allow-origin` is absent or pinned to the first-party origin, the browser blocks the read. Only reflected/`null` ACAO + ACAC together is exploitable. Verify with a foreign origin AND `Origin: null` before spending time.
- [ ] Negative space is a deliverable. When an unauth pass returns zero findings, write the tested-safe list (endpoint -> why it failed) into `RECON.md` and state plainly that the remaining candidates are auth-gated. Do not dress up functional bugs (consistent 500s, resource-heavy but bounded endpoints) as security findings, and do not claim the surface is unexplored.
- [ ] S3/GCS listable
- [ ] GraphQL introspection ON
- [ ] Firebase `https://APP.firebaseio.com/.json`

Proxy / Origin gate (SPA behind CDN):
- Generic `400 BAD_REQUEST` + `"Unable to process your request."` on a POST the frontend clearly uses is usually a MISSING `Origin` + `Referer`, not a bad body. Replay with `Origin: https://<host>` and `Referer: https://<host>/` before declaring the endpoint dead. Same request went 400 -> 200 with live data on that change alone.
- Validation errors leak the allowlist: `country must be one of the following values: UAE, KSA` means send the exact enum string, not the ISO code (`AE` -> 400).
- Keep response bodies whole when parsing. Truncating a JSON body before `json.loads` throws `Unterminated string` and looks like a server fault; slice AFTER parsing or widen the cap.
- `429 TOO_MANY_REQUESTS` mid-repro is not the end of the run. Probe it before rewriting the chain: send the same request with no `X-Forwarded-For` (baseline) then with a rotated `X-Forwarded-For` value. If baseline stays 429 and the rotated header returns normal validation errors, the throttle keys on the client-supplied header, not the peer address — rotate XFF per request to restore testing. Record this as a repeatability note inside the main chain, never as a standalone finding (throttle weakness alone is always-rejected).
- Endpoint discovery on a Next.js SPA: `grep -rhoE 'endpoint:"/[a-zA-Z0-9_/-]*"' chunks/*.js | sort -u` gives the real API surface, and `grep -rhoE '.{300}<mutationName>.{700}'` gives the exact zod body schema per mutation. Probe each discovered path with `{}` first: `400 VALIDATION_ERROR` = exists and reachable, `401` = exists behind auth, `404 Cannot POST /<path>` = wrong base prefix (try the sibling base before giving up).

Fingerprint:
- `XSRF-TOKEN` + `*_session` = Laravel -> coba /horizon /telescope /storage/logs/laravel.log
- `PHPSESSID` = PHP
- `X-Powered-By: Express` = Node
- `wp-json` = WordPress -> /wp-json/wp/v2/users /xmlrpc.php /?author=1

## 5. PHASE 2 — SURFACE + THREAT MODEL
```
TARGET:
CROWN JEWELS: 1.___ 2.___ 3.___
SURFACE:
 [ ] unauth: login, register, reset, public API
 [ ] auth: upload, export, API calls
 [ ] cross-tenant: org/team/workspace ID
 [ ] admin: /admin /internal /debug
PRIORITAS: crown jewel x entry termudah
```
- Pake app 15 menit kayak user asli.
- Tech stack: bahasa, framework, auth, cache.
- Baca 3 disclosed report program itu.
- Siapin 2 akun (attacker + victim).
- 5-MINUTE RULE: semua 401/403/404 5 menit -> MOVE ON.
- 1-HOUR RULE: 1 jam no progress -> SWITCH CONTEXT.

## 6. PHASE 3 — HUNT (satu class, deep)

### IDOR (30% paid) — 10 varian
1. Direct `/api/users/123` -> 456
2. Body `{"user_id":456}`
3. GraphQL `node(id: base64(OtherType:123))`
4. Batch `?ids=1,2,3,4,5`
5. Nested `/orgs/{org}/users/{user}`
6. File `?path=../other-user/file.pdf`
7. Predictable (seq int, timestamp)
8. Method swap (GET 403? coba PUT/PATCH/DELETE)
9. Version rollback (/api/v2 blocked? coba /api/v1/)
10. Header `X-User-ID: victim` `X-Org-ID: victim_org`
- Wajib 2 akun. Test GET+PUT+DELETE+PATCH semua. Chain: read PII=Med, write=High, admin=Critical.

### Auth / JWT / OAuth
- Tanpa token, token expired, token user lain.
- JWT: `alg:none`, weak secret, kid injection.
- OAuth: missing `state`, `redirect_uri` wildcard, missing PKCE, implicit flow.
- Open redirect -> OAuth code theft (11 bypass: `//evil.com`, `https://target.com@evil.com`, `https://target.com\@evil.com`, `%252F%252F`, `///evil.com`, `%09`, `#`, `%00`, param pollution, `..%2F`, unicode).

### SSRF
- `http://169.254.169.254/latest/meta-data/` , `http://127.0.0.1:6379/` `:9200` `:27017`
- Bypass IP (11): `2130706433` `0x7f000001` `0177.0.0.1` `127.1` `[::1]` `[::ffff:127.0.0.1]` redirect chain, DNS rebinding, `%2523@`, unicode `①②⑦.⓪.⓪.①`, `gopher://`
- Impact: DNS-only=Info JANGAN submit. metadata readable=High. +exfil keys=Critical.

### XSS
Sinks: `innerHTML outerHTML document.write eval setTimeout(string) new Function`
Chain: stored + admin panel = High. + CSRF token theft = Critical.
SQLi: JANGAN manual exploit. Tanda -> langsung sqlmap:
```bash
sqlmap -u 'https://TARGET/api/search?q=test' --batch --level=3 --risk=2
```

### GraphQL
- Introspection doang = Info.
- `node()` bypass per-object auth = bug.
- Batching 100x login = rate limit bypass.

### Race
```bash
seq 20 | xargs -P 20 -I {} curl -s -X POST https://TARGET/redeem -H "Authorization: Bearer $TOKEN" -d 'code=PROMO10' &
```
Target: kupon, gift, transfer/withdraw, vote, OTP.

### Block-type authz coverage (block-DAG ledger source audit)
Enumerate every block type in the enum, then check each one against the spending/authorization
predicate (e.g. `IsSpendingOp`). Any type that moves value but is missing from that predicate falls
through to the weaker branch (single signature / any-one-of-N) — on a multisig account that is a
fund-moving authorization bypass, not a style nit.
```bash
grep -n 'func IsSpendingOp' -A 12 core/multisig.go        # the allowlist
grep -rn 'case Block' core/ledger.go core/mint.go | head  # every validator branch
```
Diff the two lists by hand; the gap is the finding. Prove it with a block signed by ONE key against
a 2-of-3 account, and keep a positive control (2-of-3 signed block still accepted).

### Source-audit harness hygiene
Never build a PoC inside the checked-out worktree — `git status` must stay clean so the operator can
diff/pull without conflicts. Copy the tree once and work only there:
```bash
cp -a /path/repo /tmp/poc/repo && cd /tmp/poc/repo   # verify: git status --porcelain | wc -l == 0
```
Then prefer the narrowest harness that still exercises the real code path: an in-package `_test.go`
in the same package beats a `main.go` that re-implements the mechanism. When the mechanism lives in
an unexported helper (e.g. a tracker method), test the helper directly with a fake/synthetic input
rather than standing up the full node — and always pair the negative case with a positive control so
"returns false" cannot be confused with "harness wired wrong".

### SSTI detect
`{{7*7}}` `${7*7}` `<%= 7*7 %>` `#{7*7}` `*{7*7}` `{{7*'7'}}`
Jinja2 RCE: `{{config.__class__.__init__.__globals__['os'].popen('id').read()}}`

### ATO taxonomy (7 path)
1. Reset poisoning via Host/X-Forwarded-Host
2. Reset token leak via Referer
3. Token predictable -> ffuf `seq -w 000000 999999`
4. Token reuse / no expiry
5. Email change tanpa password
6. OAuth linking abuse
7. Session fixation (session ID gak ganti habis login)

### File upload bypass
`file.php.jpg` `file.pHp` `.phtml .phar .shtml` Content-Type spoof `GIF89a; <?php` `.htaccess` `<svg onload=alert(1)>` race upload+exec polyglot zip-slip.

### LLM/AI (wajib chain ke exfil/RCE/ATO, ASI doang = Info)
Prompt injection, tool misuse (fetch URL=SSRF, code tool=RCE), IDOR chat history, system prompt extract, indirect injection via doc/URL, excessive agency.

### Cache poisoning / Smuggling
- Unkeyed header `X-Forwarded-Host X-Original-URL X-Rewrite-URL`, param cloaking `?a=v;poison=xss`, fat GET, deception `/account/settings.css`
- CL.TE / TE.CL / H2.CL, `Transfer-Encoding: xchunked` + tab/space prefix.

## 7. PHASE 4 — CHAIN (A->B->C, bayaran 3-10x)
| A | B | C |
|---|---|---|
| IDOR read | PUT/DELETE same endpoint | full manipulate |
| SSRF | metadata | IAM exfil -> RCE |
| stored XSS | HttpOnly miss | hijack -> ATO |
| open redirect | OAuth redirect_uri | code theft -> ATO |
| S3 listing | JS bundle secret | OAuth chain |
| no rate limit | OTP brute | ATO |
| GraphQL introspection | missing field auth | mass PII |
| CORS reflect | +credentials | data theft |
| host header | reset poisoning | ATO |

Protokol: CONFIRM A -> MAP SIBLINGS -> TEST SIBLINGS -> CHAIN -> QUANTIFY (N users / $X / N records) -> 1 report per chain.

## 8. PHASE 5 — ITERATION
- Gagal (revert/403/error): tulis 1 baris LESSON, ganti payload, RUN AGAIN. Min 3 iterasi per vector.
- Stuck -> pindah endpoint/fungsi beda total. Jangan stop nanya.
- Tiap beberapa step tulis STATE:
```
STATE @ <target> <HH:MM>
findings: <proven + kandidat + tier>
invariants: <yg harus hold>
tested-safe: <vector -> kenapa gagal>
untouched: <belum disentuh>
next: <3 move konkret>
```

## 9. PHASE 6 — VALIDATE (7-Question Gate, semua YES)
1. Bisa exploit SEKARANG dgn PoC real?
2. Kena user real yg gak ngapa-ngapain?
3. Impact konkret (duit, PII, ATO, RCE)?
4. In-scope sesuai policy?
5. Udah cek duplicate (hacktivity/changelog/issues)? Kalau desk punya ticket API, query dulu SEMUA tiket pada file/fungsi yang sama beserta statusnya (`triaging` / `closed duplicate`) sebelum bikin tiket baru. Temuan yang cuma konsekuensi hilir dari defect yang sudah dilaporkan di fungsi yang sama -> addendum di thread itu, bukan tiket baru. Dedupe harus baca BODY, bukan cuma title/keyword: tiket `closed` tier rendah sering sudah menyatakan temuanmu verbatim dalam prosa (contoh nyata: "nothing verifies the attestation roots" di tiket minor closed). Kalau body tiket lama sudah menyebut mekanismenya, buang temuannya. Yang tersisa hanya layak kalau ada irisan sempit yang TIDAK disebut tiket itu (mis. satu check hilang di baris yang sama tempat check lain ada) — dan irisan satu-baris biasanya hardening, bukan tiket. Lampiran hanya bisa diunggah saat filing; tiket yang sudah jadi tidak bisa ditambah file, jadi tempel output probe inline di body kalau tidak yakin.
   - Batas feed publik: sebelum dedupe, hitung TOTAL tiket dari pagination, jangan percaya satu halaman. Kalau ID tertinggi di feed publik lebih rendah dari nomor tiketmu sendiri, berarti tiket private (Critical/Severe reporter lain) tidak ada di feed — dedupe publik TIDAK menutup risiko duplikat termahal. Sebutkan batas ini eksplisit di catatan, jangan klaim "sudah dedupe semua".
6. Bukan di always-rejected list (atau udah di-chain)?
7. Triager capek jam 5 sore bakal bilang "yes real bug"?

4 gates: Reality (bug real, in-scope, repro, evidence) -> Impact (attacker bisa apa yg tadinya gak bisa? ada victim real?) -> Dedup (5 disclosed terakhir dibaca) -> Quality (judul formula, req copy-paste, screenshot impact, CVSS, fix 1 kalimat, <600 kata).

CVSS patokan: IDOR read 6.5 Med, IDOR write 7.5 High, auth bypass admin 9.8 Crit, SQLi exfil 8.6 High, SSRF metadata 9.1 Crit, race double-spend 7.5 High, JWT none 9.1 Crit.

ALWAYS REJECTED (jangan submit): CSP/HSTS/SPF header doang, introspection doang, banner version tanpa CVE exploit jalan, clickjacking halaman non-sensitif, tabnabbing, CSV injection, CORS wildcard tanpa PoC exfil creds, logout CSRF, self-XSS, open redirect doang, client_secret di mobile app, SSRF DNS-ping doang, host header doang, no rate limit form non-kritis, session gak invalid logout, concurrent session, IP internal, mixed content, cipher lemah, cookie flag doang, broken link, autocomplete password.

## 10b. WHEN A PROGRAMME REPLIES "DUPLICATE" (verified 28 Nov 2026, NHB CHAIN)

A duplicate verdict is not a wasted report. NHB replied that the mechanism was
already tracked internally (PL-EXT-19, PL-EXT-56, PL-W2-01) but that the
**measurement was new to them** and was added to the record. What survived
triage was the quantified severity basis plus the controls, not the mechanism.

- **The quantified severity basis is the durable contribution.** "9374 bps of
  collateral locked, 2678 bps net loss" derived from the protocol's own risk
  parameters (MaxLTV/LiquidationThreshold = 7500/8000) is what they kept. A
  report that only names a mechanism has nothing left after dedup.
- **Comparison controls make the numbers attributable.** Two controls — an
  ACTIVE loan repays and releases, an identical FLEXIBLE-debt position gets
  liquidated — were cited back by the programme as why the numbers held.
- **Never assume a channel is dead because an earlier note says so.** The NHB
  index claimed "SMTP egress blocked on all ports"; that blocker had already
  stopped reproducing. Re-test before recording a channel unavailable.
- **Grep for functions named in comments but absent from the tree.** NHB noted
  `LiquidateDelinquentFixedTerm` is referenced in the types file and defined
  nowhere — intent recorded, never implemented. That gap is a finding shape.
- **Ask for the credit form and reward path in the same reply**, so the thread
  stays live without another round trip.

## 10. PHASE 7 — REPORT
Formula judul: `[Class] in [endpoint] allows [actor] to [impact] [scope]`
Bagus: `IDOR in /api/v2/invoices/{id} allows auth user to read any customer invoice`
Jelek: `IDOR vulnerability found`

Template H1:
```
Title: [Class] in [endpoint] leads to [Impact]
## Summary (2-3 kalimat: apa, dimana, attacker bisa apa)
## Steps To Reproduce (1. login attacker 2. req exact 3. observe 4. confirm gain)
## Supporting Material (screenshot/video/Burp req-resp)
## Impact (attacker bisa [aksi] -> [harm]. N users / Y data / $Z)
## Severity CVSS 3.1 X.X (AV:N AC:L PR:N UI:N)
```

60-detik checklist: judul formula, kalimat pertama impact, req copy-paste, bukti impact (bukan cuma 200), 2 akun, CVSS, fix 1 kalimat, no typo path, <600 kata, severity = impact (jangan overclaim).

Counter downgrade:
- "Requires auth" -> "cuma butuh akun gratis, no role khusus"
- "Limited impact" -> "kena N users / tipe PII / $ amount"
- "Known" -> "minta nomor report, gue search gak ada"
- "By design" -> "minta docs yg bilang intended"

Operator: agent bikin teks per-field copy-paste, satu field sekali jalan. Humanize first-person, active voice "I found", tanpa em-dash / leverage / seamless / ensure.

### Submit via CDP (Bugcrowd) — perilaku form yang sudah teramati
- Isi title / target / URL / description lewat CDP -> draft LANGSUNG tersimpan di server (redirect ke `/submissions/<id>/edit`). Draft tidak memotong kuota submission.
- VRT Category dan checkbox T&C TIDAK persist: reset tiap reload. Set ulang dua-duanya tepat sebelum klik submit.
- VRT dropdown adalah komponen React (Atlaskit typeahead): mouse click TIDAK memicu expand/select — klik sintetis dengan event sequence lengkap hanya membuka dropdown, tidak memilih item. Pakai event keyboard via eval — fokus input, Enter untuk expand, ArrowDown/Enter untuk pilih sub-kategori; verifikasi dengan menghitung total opsi (teramati total=63). Input element di-render ulang setiap interaksi: id berganti antara `vrt-form-input` dan `vrt-typeahead`, jadi jangan andalkan satu selector id tetap — resolve ulang elemennya by id di setiap step eval. Bungkus eval agar selalu return JSON.stringify({...}) — bare DOM call yang throw menghasilkan LiveBrowserError: Uncaught.
- Turnstile widget render normal tapi tidak mengeluarkan token di Chrome yang di-drive CDP -> gate terakhir. Butuh solver key, atau operator klik manual sekali lalu agent konsumsi token.
- Target dropdown juga React dan nilainya TIDAK persist: setelah isi field lain, `submissionFields.target_id` bisa tetap `null` walau opsi target ada di daftar (teramati 52 opsi). Cek nilai terpilih via props/state sebelum submit — target kosong bikin submit berhenti di status `Verifying…` tanpa pesan error. Kalau `Verifying…` nyangkut: reload `/edit`, isi ulang target + T&C, baru publish.
- Kalau container Turnstile punya tinggi 0px dan tidak ada iframe terpasang, `turnstile.render()` manual hanya menghasilkan hidden input `cf-turnstile-response` dengan token kosong (console: "Turnstile has already been rendered in this container"). Jangan ulang render berkali-kali; pilih jalur operator klik manual di browser sendiri.
- Verifikasi persist sebelum klaim "sudah masuk": reload halaman `/edit`, cek isi field masih utuh.
- Multiple draft bisa menumpuk di satu engagement (`/engagements/<slug>/submissions` berisi link `/submissions/<id>/edit`). Sebelum menyuruh operator submit, triage semua draft: buka tiap `/edit` via CDP, baca `value` dari `submission[caption]`, `submission[target_id]`, `submission[original_vrt_id]`, `submission[bug_url]`, `submission[description]` plus teks opsi terpilih (`options[selectedIndex].text`) dan `description.length`. Pilih draft dengan description terlengkap (cek juga marker bukti E2E/update terakhir), lalu perbaiki HANYA field yang kosong di draft itu — biasanya field yang hilang cuma satu (target dropdown). Jangan gabungkan isi dua draft; copy description dari satu ke yang lain hanya kalau dropdown target di draft terbaik benar-benar tidak bisa disimpan.

## 10b. COVERAGE MAP (source-audit / zero-duplicate hunting)
- Dedupe di repo source dilakukan per FUNCTION atau ENDPOINT, bukan per nama file. Nama file hampir tidak pernah muncul di judul tiket (hit mendekati 0), jadi hitungan per-file bikin area yang belum pernah disentuh terlihat "sudah dicakup".
- Cara ukur: ekstrak semua `func ` dari paket target, lalu hitung berapa nama fungsi yang muncul di minimal satu body tiket. `0/N` = zona bersih.
- Coverage map hanya memilih URUTAN hunt (0/N dulu). Bukan bukti bug, bukan alasan submit. Tetap butuh PoC + control-test.
- Kalau repo punya commit fix terbaru (mis. `release: ... quorum withhold fix`), area itu justru sudah di-hardening: turunkan prioritas, jangan naikkan.

## 11. NOTE-TAKING (jangan hunt tanpa ini)
```markdown
# TARGET: x.com -- SESSION 1
## Leads
- [14:22] /api/v2/invoices/{id} no auth visible, testing...
## Dead Ends
- /admin IP restricted (15+ bypass header gagal)
## Anomalies
- GET /api/export 200 tanpa cookie
- POST /api/check-user 150ms vs 8ms (user enum?)
## Rabbit Holes (max 15 mnt)
- [ ] 10 mnt: JWT kid injection
## Confirmed
- [15:10] IDOR /api/invoices/{id} read+write
```

## 12. SEVERITY MAP (Bugcrowd/H1)
P1 Crit: RCE, SQLi, auth bypass full, SSRF metadata+exfil
P2 High: IDOR sensitif, stored XSS B2B, priv esc
P3 Med: stored XSS B2C, SSRF internal, mass assignment
P3/P4: reflected XSS, info disclosure keys, CORS+creds
P4/Info: open redirect, no rate limit, self-XSS

---
Scaffold: `targets/<target>/scope.md findings/ evidence/ submissions.txt recon/`
Ingat: teori = buang waktu. "Could" bukan bug. Prove it atau drop it.
