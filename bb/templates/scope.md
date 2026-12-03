# SCOPE — <PROGRAM NAME>

Policy: <URL>
Locked: <YYYY-MM-DD>

## In scope
- <host / wildcard>

## Out of scope (hard exclusions)
- <host>

## Reporting channel
- <email or platform URL>  — re-verify against the policy page before every submit

## Reward table
| Severity | Amount |
|---|---|
| Low | |
| Medium | |
| High | |
| Critical | |

## Validity definition (copy from policy, verbatim)
<what the program accepts as a real vulnerability>

## Critical focus
- SQL injection
- Remote code execution
- Server access (full command set)
- Broken authentication
- Other critical / very-easy-to-exploit

## Level None — never report
<paste the policy's out-of-scope list here>

## Testing rules (binding)
- Only accounts you own; minimum number needed for the PoC
- No DoS, no brute force; automated tooling at real-human pace only
- No social engineering, no touching other users' data
- If private data is acquired anyway: stop, dispose, log the incident, never copy it into the report
- One finding = one report = one ticket
- Main description in the report body, never only in an attachment
- Disclosure window: <N> days, approval required
