---
name: chain-builder
description: "Use when a single finding is Low but its combination with another reaches High or Critical. Chain primitives, proof requirements per hop, scoring, and when chaining is speculation."
license: MIT
metadata:
  hermes:
    tags: [bugbounty, chain, impact, severity, report]
    related_skills: [exploit-dev, superagent, hard-gate-validation-10pt]
---

# Chaining — turning three Lows into one High

Programs pay for impact, not for finding count. A chain is legitimate when every
hop is independently proven; it is speculation when one hop is a "would allow".

## The one rule

**Every hop must survive on its own.** Test link A alone, then B alone, then
A→B together. If B only works because you assume A, you have a story, not a
finding. A chain is a concatenation of proofs, never of guesses.

The weakest hop sets whether the chain exists at all. A perfect SSRF into a
metadata endpoint that only returns 403 is not a chain — it is a dead end with
extra steps.

## Primitives worth remembering

| Primitive | Alone | Chained with | Becomes |
|---|---|---|---|
| Open redirect | Low | OAuth `redirect_uri` allowlist, SSO callback | token theft → ATO |
| Email/user enumeration | Info | password reset with weak token, no rate limit | account takeover |
| SSRF (any) | Medium | cloud metadata, internal admin panel | cloud credentials → Critical |
| Self-XSS | None | CSRF on the same endpoint, clickjacking | stored XSS at scale |
| Prototype pollution | Low | a gadget in the bundle that reaches `innerHTML` | DOM XSS |
| IDOR read | Medium | IDOR write on the same object | mass data modification |
| Subdomain takeover | Medium | cookie scoped to `*.target.com` | session theft |
| Cache poisoning | Medium | reflected XSS in a cached header | stored XSS for every visitor |
| GraphQL introspection | Info | a mutation with missing authorisation | bulk data export |
| File upload | Low | path traversal in the filename | write outside the upload dir |

Use the table as a checklist, not a menu: pick the primitive you actually have
evidence for, then ask what its output feeds.

## Building one, in order

1. **Write the chain as a sentence before testing it.** "A reflects in a page B
   caches, so one request poisons the route for every user." If the sentence has
   a "somehow", the chain is not ready.
2. **Prove A alone.** Record it. `custom_bb_evidence_save` the request/response.
3. **Prove B alone**, with a hand-crafted input rather than A's output. If B
   cannot be triggered directly, you cannot tell whether A actually feeds it.
4. **Prove A→B.** Same session, same account, one run. Record the whole sequence.
5. **Prove the impact, once.** The victim's session, one row you should not see,
   one command that runs. Not a mass extraction.

## Scoring

Score the **final** impact, and state each hop's own severity in the report so a
triager can follow the arithmetic. Programs routinely split a chain back into its
parts during triage; a report that pre-splits it for them is harder to discount.

- The chain's CVSS reflects the end state, with preconditions named in the
  vector (`PR`, `UI`, `AC` are where chains usually lose points).
- If a hop needs a precondition you cannot create (victim must visit a page, must
  be logged in, must have a specific role), say so in the impact sentence — not
  in a footnote.

## Writing it up

One report, one chain. Structure:

- **Title** names the end state, not the first hop: "Chained open redirect and
  OAuth misconfiguration allow account takeover", not "Open redirect in /go".
- **Reproduction** is the sequence, numbered, with the account and role at each
  step. Mark clearly which requests are yours and which are the victim's.
- **Impact** names who is reachable: every account that ever logs in through the
  flow — not "users may be affected".
- **Remediation** fixes the last hop as well as the first. Fixing only the
  redirect leaves the token leak.

## When not to chain

- A hop needs a victim action you cannot demonstrate and the program excludes
  social engineering.
- A hop depends on a configuration you have not observed — "if the bucket were
  public" is not a finding.
- The chain's value is only rhetorical: two Lows that share a root cause are one
  finding, reported once, at the severity the root cause deserves.

Stating a short, proven chain beats a long, imagined one. Triagers reward the
first and remember the second.
