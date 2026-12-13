# Contributing

Start with the symptom, the affected OS/version, and what changed. A small patch with a redacted fixture usually lands faster than an overhaul. Use the templates for bugs, features and unsupported setups. Please don’t share real addresses, proxy URLs, serial numbers, Wi-Fi names, captures, or credentials.

All contributors are expected to follow the [Code of Conduct](CODE_OF_CONDUCT.md).

## Build and test

Use Python 3.10+ and run from the repository root:

```sh
python3 -m unittest discover -s tests -v
python3 fixmynetwork.py demo --no-open
```

Check the demo with networking disabled. Review its mobile layout, theme switching, graphs, details, export and print. Exercise missing metrics and failed/partial repairs as well as happy paths. CI results prove only the named runner and test scope. Don’t imply that a hosted runner tests physical Wi-Fi, router behavior, VPN loss or Proxmox failover.

## Diagnostic module checklist

1. Start with one clear question, such as “does this interface currently have a carrier?”
2. Select a native utility through OS and command detection; define permissions and a short timeout. Do not shell out to user-supplied snippets or concatenate commands.
3. Return a stable check ID, status, short explanation and minimal structured evidence. Don’t store raw native output, hostnames, tokens or credentials. Distinguish absent tools, denied access, unsupported operation and actual failure.
4. For live traffic, use only an explicitly scoped, approved destination, not ranges or nearby devices.
5. Add fixtures for success, missing commands, nonzero exit, timeout, empty/malformed/localized output and redaction. Mock commands and network errors; never change a CI runner’s network.

## Repair procedure checklist

A repair procedure starts as an evidence-backed, manual plan. Document the exact scoped change, prerequisites, likely outage, read-only baseline, approval text, local backup, rollback and verification. Changes that can break remote access must be refused remotely unless trustworthy independent recovery is already confirmed; prefer console handoff.

A procedure must not automatically turn off firewalls, disable security products, reset the network stack, touch routers, or apply an unbounded batch. Mark repair outcome failed or inconclusive until the original problem is re-tested. Include a fixture for no approval, remote block, unsuccessful verification and rollback. Never introduce a path from report data to privileged execution.

## Platform integration checklist

Add the platform check used to gate execution, capability and permission probes, tested native utilities, and the unsupported cases. A Linux distribution should reuse shared Linux checks unless its defaults genuinely differ. Document how to test local fixtures and headless rendering. If real hardware is required, ask for a redacted result rather than modifying a contributor’s machine.

Keep code comments short and helpful. Update the changelog and the relevant docs. Report vulnerabilities privately as described in [SECURITY.md](SECURITY.md).
