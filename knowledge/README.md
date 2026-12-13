# Troubleshooting from evidence

Use the baseline first. Optional checks below belong on the affected host and within approved scope. Use one known endpoint, not a discovery sweep.

| Symptom | Evidence to compare | What remains uncertain |
| --- | --- | --- |
| Wi-Fi connected but offline | Signal/cable, address, default route, DNS, approved service response | Ping alone cannot locate a router, ISP or firewall fault. |
| Ethernet won't recover after replugging | Carrier before/after, address renewal, bridge membership and driver status | Carrier with no address differs from carrier itself not recovering. |
| Works by IP, not by name | Resolver status vs a separately authorized service or address check | The cause may be resolver, VPN split DNS, or captive portal. |
| DHCP trouble / address conflict suspected | Link, expected address family, self-assigned address or conflict log from the affected host | A self-assigned address is a clue, not evidence that a second device owns an IP. |
| Browser works but local server doesn't | Confirm the named server and intended interface/VPN; check the single approved service | A timeout could be ACL, client isolation, routing or a down service. |
| Some sites stall, small requests work | Check VPN/MTU settings and compare controlled, approved endpoint behavior | Numeric MTU or lost pings alone do not measure path MTU. |
| Wi-Fi asks for sign-in | Check OS/browser captive portal indication; let user complete trusted login | Do not collect credentials or bypass the portal. |
| VPN / Tailscale issue | Check local adapter, route selection, client state and approved named peer | Connected overlay does not guarantee that ACLs or routes allow the service. |
| Docker / Home Assistant issue | Test on the host and guest/container separately; check the single known service and host mapping | A host pass is not a guest pass; published port and firewall rules may differ. |
| Internet speed complaint | Discuss a trusted service, destination, traffic volume and approval, then record the actual result | Speed can vary by access medium, server and current traffic. No routine throughput test. |

## Read a report

**Pass, warning and failure** are observations or rule-based classifications for checks that ran. **Untested** and **unavailable** mean no measurement. Findings can connect observations to a plausible cause, but should retain uncertainty until a scoped repeat test confirms it. A health score must not substitute for the checked/total coverage count.

## Inspect advanced settings without making the problem worse

Proxy, VPN, firewall and router checks start with local status. Never read secret-bearing settings or assume a firewall should be disabled. If reaching a router UI is part of the user’s explicit scope, use the user's trusted local interface; do not attempt a login or configuration change without separate authorization.
