# Windows

Run from a normal terminal on the affected Windows host. If `python3` is not available but Python Launcher is, use `py -3 fixmynetwork.py diagnose`.

Use Windows-native view commands for supplemental read-only diagnosis. `Get-NetAdapter` checks link and driver-facing adapter state; `Get-NetIPConfiguration`, `Get-NetRoute`, and `Get-DnsClientServerAddress` distinguish address, route, and resolver symptoms if available. Treat the raw results as private. WLAN tools may be restricted by location/privacy settings; do not weaken those settings for a diagnostic. Never dump saved WLAN profiles with passwords.

Check that the relevant adapter is not a VPN, virtual switch, or inactive interface before blaming the connection. Remote Desktop and enterprise-managed devices should use their approved support path. Avoid resets or adapter restarts from a remote session.
