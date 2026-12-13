# Roadmap

## Initial release gate

- Demonstrate a real local read-only run and render its schema-valid report.
- Verify sample/demo labels, offline rendering, export, and hostile-input handling.
- Require passing Windows, macOS and Linux matrix jobs, browser interface tests, and security checks for the exact candidate revision. Document the tests that did not run and the hardware those jobs cannot cover.
- Review check coverage, sensitive-data redaction, liveness/timeout behavior and bounded probe controls.
- Verify release ZIP contents and checksums against its exact revision. Do not publish stable on skipped or failing required checks.

## Next

- Collect redacted, reproducible cases for Ethernet reconnect and DHCP failures.
- Improve fixture coverage for localized Windows/macOS output and Linux network manager variants.
- Expand Proxmox bridge, Docker, VPN, IPv6 and Home Assistant guidance based on actual device reports.
- Document more local-console remediation plans; preserve the approval boundary.

No AI API key, hosted backend, telemetry, or browser-based privileged operations are planned.
