# FixMyNetwork

**Your network. Your AI. Your solution.**

FixMyNetwork collects evidence about a network problem on the affected computer and builds a private, offline HTML report. Use it with an AI agent you already have, or run the Python toolkit yourself. There’s no built-in chatbot, extra AI key, server, or telemetry.

[![CI](https://github.com/Robonavigators/FixMyNetwork/actions/workflows/ci.yml/badge.svg)](https://github.com/Robonavigators/FixMyNetwork/actions/workflows/ci.yml)
[![Releases](https://img.shields.io/github/v/release/Robonavigators/FixMyNetwork)](https://github.com/Robonavigators/FixMyNetwork/releases)
[![License: MIT](https://img.shields.io/badge/License-MIT-087ea4.svg)](LICENSE)

**Developed by RAYYAN SHARFAZ** · A [Robonavigators](https://github.com/Robonavigators) project

![Illustration of the FixMyNetwork offline report](examples/report-overview.svg)

## Quick start

**With your agent.** Open a terminal-capable agent on the affected computer, or ask it to help you run the toolkit there. Paste:

```text
Use https://github.com/Robonavigators/FixMyNetwork to diagnose and troubleshoot my network. Read AGENTS.md, perform safe diagnostics, identify problems, request approval before making changes, verify repairs and generate and open the graphical network report.
```

**Without an agent.** Download and extract the source or a [release](https://github.com/Robonavigators/FixMyNetwork/releases) while you still have internet. With Python 3.10+ installed, open a terminal in that folder:

```sh
python3 fixmynetwork.py diagnose
```

On Windows, use `py -3` instead of `python3` if that’s how you launch Python. Keep the whole extracted folder: the report generator uses the bundled interface. The CLI prints the report location. On a headless machine, copy the generated HTML to a trusted device and open it there. Use `--no-open` to skip automatic browser launch.

```sh
python3 fixmynetwork.py demo --no-open
python3 fixmynetwork.py plan ./path/to/report.json
python3 fixmynetwork.py render ./path/to/report.json --out ./rendered
```

The demo uses **sample data only**. The plan is advice, never a command runner. See `python3 fixmynetwork.py --help` for the current CLI.

## What it checks

| Area | What to look for |
| --- | --- |
| Physical link | Adapter state, Wi-Fi signal where available, Ethernet carrier and reconnect symptoms |
| Local configuration | Address families, DHCP and DNS settings, default routes, VPN/proxy indicators |
| Connectivity | Optional DNS, reachability and timing for one explicitly authorized target |
| Specialized setups | Guidance for bridges, Proxmox VE, Docker, Tailscale, Home Assistant, captive portals and MTU symptoms |

Checks vary by operating system and tooling. Read-only Linux collection was exercised locally; see [CI](https://github.com/Robonavigators/FixMyNetwork/actions) for the latest runner results. Physical Wi-Fi, VPN, Proxmox and router behavior have not been validated by the automated matrix. An unavailable check is not a failure, and a passing ping is not proof that a service works. Broad subnet scans, throughput uploads and automatic changes to router configuration are not part of the default collector.

For a single endpoint you’re authorized to probe, run `python3 fixmynetwork.py diagnose --target HOST --online`. The flags must be used together. Add `--tcp-port PORT` for one TCP handshake to that same target, without sending application data. This can distinguish an unavailable service port from a responding one, but cannot verify the application itself. With no probe flags, diagnose the affected device locally. Review what Windows, macOS and Linux can report in the [platform guide](platforms/README.md).

## Example: Wi-Fi is connected, but websites won’t load

1. Run baseline diagnostics with no public probes.
2. Inspect link and address status; a connected adapter can still lack usable DNS or a default route.
3. If you authorize checks for a specific endpoint, compare name resolution with reachability. Record the exact checks that worked and failed.
4. If the evidence points to DNS, the agent presents one proposed change and a way to revert it. It waits for your approval before changing anything.
5. Re-run the same checks. If they still fail, leave the outcome marked failed or inconclusive. Do not report a successful repair on the strength of a command exit code.

## How it fits together

```text
User / terminal agent
        │
        ├─ read AGENTS.md and platform notes
        │
        └─ run local read-only diagnostics
                      │
                      ▼
                structured JSON
           ┌──────────┴──────────┐
           ▼                     ▼
   offline report.html     repair plan for review
                              │
                       explicit approval
                              │
                    verify or safely revert
```

The same offline toolkit can run under OpenAI Codex, Claude Code, Gemini CLI, Google Antigravity, GitHub Copilot, Kimi Code, and other terminal-capable agents. A product’s shell, device access and approval behavior can vary; this is a workflow compatibility target, not a certification. An agent in the cloud cannot diagnose your home machine from its own shell.

## Safety and privacy

- Read-only diagnostics by default. The report interface never runs commands.
- Get explicit approval for each proposed change, with backup, recovery and verification steps.
- Stop before making a change that could strand an SSH or remote-desktop session. Do not restart networking or disable its protections.
- Reports stay local unless you share them. Review JSON, HTML and printouts for sensitive context before attaching them to a public issue.
- Report measurement, inference and missing evidence separately. A health score summarizes observed checks; it’s not a guarantee of network health.

Read the [agent rules](AGENTS.md), [troubleshooting guide](knowledge/README.md), and [security policy](SECURITY.md).

## Contribute

Good contributions start with a real symptom, a reproducible fixture, and a clear test. A redacted device report, a new read-only diagnostic, or an improvement to the offline interface is welcome.

[Contribution guide](CONTRIBUTING.md) · [Roadmap](ROADMAP.md) · [Changelog](CHANGELOG.md) · [Report an issue](https://github.com/Robonavigators/FixMyNetwork/issues/new/choose)

MIT licensed. Project owner: Rayyan Sharfaz Sait. Lead AI developer and maintainer: Dottie.
