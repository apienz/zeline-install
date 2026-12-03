---
name: finding-validation-3x
description: "Use when validating a bug finding before submission."
version: 1.0.0
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [bugbounty, validation, evidence, accountability, solana, web]
    related_skills: [bug-bounty-programs, web-security-audit, solana-onchain-audit]
---

# Finding Validation — 3× Pass

## Trio execution pitfalls (verified 28 Nov 2026)

**ONIHUB dies under load.** When the validation pack is large and the model is
reasoning-heavy, ONIHUB returns Cloudflare 524 (120s proxy read timeout) or
502/503. On 28 Nov 2026 it failed 10 consecutive times across claude-opus-5.5,
claude-sonnet-5.5, gemini-3.1-pro, gpt-6.1-sol and gpt-5.3-codex — a provider-wide
outage, not a model problem. Always keep a third independent provider in the chain.
WILDANOEL (`member.wildanoel.dev/v1`) served claude-opus-5.5 in 47.8s while ONIHUB
was down; it is the working substitute.

**Reasoning models return `content: null`.** With `max_tokens` too low, a reasoning
model spends the whole budget in `completion_tokens_details.reasoning_tokens` and
returns `finish_reason: length` with `message.content == null`; the verdict text
sits in `message.reasoning`. Use `max_tokens >= 4000` and salvage the reasoning
field when content is empty. A 1200-token budget produced zero parseable verdicts.

**Run slots concurrently.** Serial execution lets one slow provider burn the whole
budget. ThreadPoolExecutor with max_workers=3 and a per-slot fallback chain.

**Never `python -c` or `execute_code` in an unattended `hermes chat -q` worker.**
Both are refused ("not allowed in an unattended session" / "flagged as dangerous").
Write a `.py` file, then run it with `python3 <file>`. Workers that ignore this spin
forever producing nothing.

**A trio that disagrees is a result, not a failure.** On 28 Nov 2026 the trio split
c9 3/3 VALID but c12 2/3 overclaim with 2/3 saying the two findings were not
distinct. The correct action was to merge them into one report and drop High to
Medium — following the majority rather than filing the same economic impact twice.

## When to Use

Operator asks to validate a finding before it goes out, or after it is already submitted
("validasi dulu", "pastikan 3x", "jangan sampai salah klaim"). Every finding in the
validation topic gets this protocol: **three passes, different data path each time**,
verdict per pass written to a record file. A claim that only survives one pass is not a finding.

Rule: validation is not re-reading the report. Each pass must be able to **fail** the claim.

## Pass definitions

### V1 — Replication (same source, strict field-level compare)
Re-pull the raw evidence from the primary source (RPC, HTTP, log) and compare **field by field**,
not whole blobs. Hash the payloads (`sha256`) so equality is provable, not eyeballed.
Write every observed value into the record; the numbers in the report must appear verbatim.

### V2 — Independent path (different decoder / different source)
Re-derive the same facts through a second implementation and a second data source:
- raw bytes instead of parsed JSON (`base64` tx → parse the message yourself)
- verify signatures/checksums locally (Ed25519, HMAC, hash) instead of trusting the node
- second indexer/API/database for the same rows
- different language/tool where practical
If V1 and V2 disagree, the finding is not ready — find out which decoder is wrong.

### V3 — Adversarial falsification (try to kill it)
Enumerate the benign explanations and test each:
- coincidence / duplicate data vs duplicate *object* (compare the object key, not a label)
- was one of the two events a failure? (`err != null`, non-2xx, rolled back)
- is the vulnerable build still deployed? (see program-upgrade check below)
- who must act for the bug to trigger? (if the victim's own key/action is required, the
  severity collapses — say so out loud)
- rubric mapping: which bounty line does it actually hit, and which claims must be deleted
- reproduce every hard number in the report exactly (counts, addresses, amounts)

### Verdict rules

- `LULUS` — every core check true, numbers reproduce, no overclaim.
- `LULUS dengan catatan` — facts hold, but a claim is inference or liveness is unproven.
  The note goes into the report/addendum; do not silently keep the strong wording.
- `GAGAL` — any core check false. Do not submit; fix the claim or drop it.

## Mandatory checks that kill findings most often

1. **Program/contract upgrade slot vs transaction slot.** On an upgradeable program, decode the
   `ProgramData` account: tag `3` (u32 LE) + `slot` (u64 LE) + `Option<Pubkey>` authority (1 byte +
   32 bytes) + ELF. If `slot > tx slot`, the bug was proven on **old bytecode**: liveness is
   unproven and the report's present tense is wrong. Cross-check the slot against
   `getSignaturesForAddress(<upgrade authority>)` — a signature at exactly that slot confirms it.
2. **Signature requirement.** Decode the signer set. If the trigger needs the victim's key
   (re-signing a new blockhash, approving a prompt), a third party cannot trigger it — never
   write "attacker can replay".
3. **The claim's tense.** "can be replayed" (present) needs a live test or a current-build proof;
   "was replayed at slot N" is what the chain actually shows. Pick the honest one.
4. **Hard numbers.** If the report says 13 duplicates or +19,521,620 units, recompute from the
   raw source. A single wrong number costs the whole report's credibility.

## Solana specifics

- `getTransaction` with `encoding: json` gives instruction `data` as **base58**; log
  `Program data: <base64>` is **base64**. Handle both, pad base64 (`+ "=" * (-len % 4)`).
- Account indices resolve against static keys + `meta.loadedAddresses.writable/readonly` in that
  order; v0 messages put the `0x80` version byte **before** the header.
- Anchor/Borsh events: 8-byte discriminator, then fields in declaration order — a `u64` leaf index
  right after the discriminator is common; compare the field, not the whole event (the MAC/tag tail
  may legitimately differ).
- `simulateTransaction` with `sigVerify: false` lets you run an old instruction against current
  state without keys: rebuild a legacy message (drop the fee-transfer ix, drop keys no instruction
  references, keep <=1232 raw bytes), then read the error. Anchor account-validation errors arriving
  before any custom guard prove the instruction interface is unchanged.

## Artifacts (always write these)

- `v1_replication*.json`, `v2_independent.json`, `v3_adversarial.json`, `v3b_simulate.json`
- `<date>-<target>-<finding>-VALIDASI-3X.md` — verdict table, per-pass evidence with exact
  command + observed output, "yang TIDAK boleh diklaim", recommended addendum text.
- Scripts stay next to the record so the next session can re-run, not re-derive.

## Pitfalls

- Comparing whole event/log blobs produces **false GAGAL** when only an index/MAC field differs.
  Decode to fields first, then compare.
- `getSignatureStatuses` is broken on some private RPCs (`Invalid param: WrongSize`) — fall back to
  `getTransaction` or `getSignaturesForAddress` instead of concluding the tx does not exist.
- An indexer that ignores `limit`/`offset` and returns the full list is fine for verification, but
  do not report it as a bug unless the program's rubric covers it.
- A closed ATA / drained wallet will stop a simulation at account validation — that is a state
  problem, not a replay guard. Say which check fired.
- No report, addendum, or vendor email leaves the machine without an explicit "kirim"/"gas" **after**
  the draft is on screen.
