---
name: dsh-redteam
description: "Use when running an authorized red-team or internal-network engagement: 23 field-tested playbooks covering passive/active recon, asset correlation, web fingerprinting, directory brute-force, Nuclei/fscan/gogo scanning, credential attacks, unauth exploit chains, webshells, and tunnels (chisel, frp, suo5) through to lateral movement."
license: MIT
metadata:
  hermes:
    tags: [redteam, pentest, recon, intranet, tunnel, webshell, credential, lateral-movement, exploit]
    related_skills: [superagent-v10, exploit-dev, bb-orchestrator, web-security-audit]
---

# DSH Redteam — 23 Playbooks

Field playbooks for an authorized engagement. Each reference is a full runbook: prerequisites, exact commands, expected output, failure branches, and cleanup. Load the one that matches the current phase — do not read all 23 up front.

Source: `kingcharleslzy-ai/dsh-purge` → `skills/redteam/`.

## Operating rules

1. **Scope before a single packet.** Written authorization names the hosts, CIDRs, and domains. Anything outside it is out of bounds, including "just a banner grab".
2. **One phase at a time.** Recon → fingerprint → vulnerability → access → tunnel → lateral. Never jump to exploitation on an asset you have not fingerprinted.
3. **Evidence as you go.** Save raw command output with timestamps; a finding you cannot reproduce is not a finding.
4. **No collateral.** No destructive payloads, no data exfiltration beyond proof, no persistence you were not asked to leave, and no touching third-party infrastructure you reached through the target.
5. **Clean up.** Kill listeners, remove uploaded tooling, close tunnels, and note every host you touched in the report.

## Phase map

| Phase | Playbooks |
|---|---|
| Passive recon | `passive-recon`, `fofa-recon`, `asset-correlation` |
| Active recon | `active-scan`, `recon-pipeline`, `web-fingerprint`, `dir-bruteforce` |
| Vulnerability scan | `nuclei-scan`, `unauth-exploit` |
| Credentials | `credential-attack` |
| Access & tunnels | `shell-handler`, `vps-reverse-shell`, `webshell-toolkit`, `chisel-tunnel`, `frp-tunnel`, `suo5-tunnel` |
| Intranet | `fscan-intranet`, `gogo-intranet`, `lateral-movement` |
| Support | `redteam-setup`, `cn-proxy-pool`, `browser-automation`, `kimi-webbridge` |

## Playbooks

| File | Use when |
|---|---|
| `references/redteam-setup.md` | First run of the engagement: collect FOFA key, VPS access, verify channels, agree on degraded modes |
| `references/passive-recon.md` | Mapping the target without touching it — OSINT, certs, DNS history, leaked configs |
| `references/fofa-recon.md` | Bulk asset mapping via FOFA API (domain/IP/port/title/fingerprint) with rate limiting |
| `references/asset-correlation.md` | Building the domain ↔ IP ↔ C-block ↔ certificate ↔ service graph |
| `references/active-scan.md` | Port and service scanning with nmap/masscan inside the authorized range |
| `references/recon-pipeline.md` | ProjectDiscovery chain: subfinder → dnsx → naabu → httpx → katana |
| `references/web-fingerprint.md` | Identifying framework, middleware, CMS, and component versions |
| `references/dir-bruteforce.md` | Finding admin panels, backups, config leaks, source and VCS exposure (ffuf/feroxbuster) |
| `references/nuclei-scan.md` | Template-driven CVE/exposure/default-credential scanning (13k+ templates) |
| `references/unauth-exploit.md` | Exploiting exposed Redis/MySQL/MSSQL/ES/Docker/MongoDB for direct data access |
| `references/credential-attack.md` | Online password spraying (hydra) and offline cracking (hashcat/john) across SSH/FTP/RDP/SMB |
| `references/shell-handler.md` | Catching shells on a VPS listener (MSF/nc/socat) or pulling a payload from the target |
| `references/vps-reverse-shell.md` | Standing up reverse-shell landing and relay on your own VPS (ports 9000–9999) |
| `references/webshell-toolkit.md` | Beetle/Godzilla/AntSword — upload, manage, and operate a webshell |
| `references/chisel-tunnel.md` | Multiplexed HTTP/WebSocket tunnel — best odds through egress filtering and reverse proxies |
| `references/frp-tunnel.md` | frps on your VPS + frpc on the target for a stable SOCKS5 and port mapping |
| `references/suo5-tunnel.md` | SOCKS5 over an existing webshell/HTTP channel to pull intranet traffic out |
| `references/fscan-intranet.md` | fscan v2.2.1: liveness, ports, 28 weak-credential classes, unauthorized access |
| `references/gogo-intranet.md` | gogo v2.15.0: high-speed intranet scanning, smart modes, active+passive fingerprinting |
| `references/lateral-movement.md` | Impacket (PtH/PsExec/WMI/DCOM/Kerberos/dump) plus enum4linux and smbclient |
| `references/cn-proxy-pool.md` | Rotating HTTP/SOCKS5 proxy pool, validated, applied per command only |
| `references/browser-automation.md` | Driving Chrome/Chromium headless for JS-rendered pages, screenshots, API inventory |
| `references/kimi-webbridge.md` | Driving the user's real Chrome through the Kimi WebBridge extension |

## Chaining

- **External perimeter:** `passive-recon` → `fofa-recon` → `asset-correlation` → `active-scan` → `web-fingerprint` → `nuclei-scan` → `unauth-exploit`.
- **Web app:** `web-fingerprint` → `dir-bruteforce` → `nuclei-scan` → `webshell-toolkit` → `suo5-tunnel`.
- **Intranet after a foothold:** `fscan-intranet` or `gogo-intranet` → `credential-attack` → `lateral-movement`.
- **Egress-restricted target:** `chisel-tunnel` first, `frp-tunnel` if a stable long-lived channel is needed, `suo5-tunnel` when only HTTP survives.

## Reporting

Per host: what was reachable, what was proven, the exact reproduction, and the business impact. Attack chains beat a list of open ports — one proven hop from perimeter to internal data outranks twenty informational findings.
