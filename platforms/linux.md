# Linux, Ubuntu, Debian, Fedora and Arch Linux

Run under your normal account. Use `/etc/os-release` only for distribution identification; probe whether tools are available rather than inferring the network manager from the distribution name. On stripped-down installations, report missing utilities and keep the remaining checks useful.

`ip link`, `ip addr` and `ip route` expose operating-system link, address and route state; `resolvectl status` may expose resolver status on a systemd-resolved host. `nmcli device status` can help on NetworkManager hosts, but not every distribution uses it. Wireless signal requires both a capable adapter and suitable utilities. Do not expose raw route or resolver output publicly.

Inspect the affected namespace. A container’s default route or loopback is not the host’s. Avoid restarting a network manager or changing the route handling your current session.
