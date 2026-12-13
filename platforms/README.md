# Platform guide

The CLI first detects the affected host’s operating system, privileges and available commands. Prefer a real host terminal over an isolated container or SSH jump box. The checks in native tooling are capability-gated; these notes also cover manual follow-up after a limited or inconclusive run.

| Host | Notes |
| --- | --- |
| Windows | [Windows](windows.md) |
| macOS | [macOS](macos.md) |
| Linux / Ubuntu / Debian / Fedora / Arch Linux | [Linux](linux.md) |
| Proxmox VE | [Proxmox VE](proxmox.md) |

Use the [workflow run history](https://github.com/Robonavigators/FixMyNetwork/actions) to see which hosted runners ran on each revision. A successful virtual runner does not validate wireless hardware, native drivers, local virtualization or the recovery behaviors of a specific distribution. Other OSes (including BSD), routers, and Android/iOS have no native collector promise.
