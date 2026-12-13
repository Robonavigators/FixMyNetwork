"""Read-only diagnostic collectors. Only reduced, non-identifying values leave this module."""

import ipaddress
import json
import os
from pathlib import Path
import platform
import re
import shutil
import socket
import subprocess
import sys


def check(id, title, status, summary, *, evidence=(), command=None, samples=None, unit=None):
    result = dict(id=id, title=title, status=status, summary=summary, evidence=list(evidence))
    if command:
        result["command"] = command
    if samples is not None:
        result["samples"] = samples
    if unit:
        result["unit"] = unit
    return result


def _native_path(name):
    # Ignore the working directory and user-controlled PATH for native probes.
    if name == sys.executable:
        return str(Path(name).resolve())
    family = platform.system()
    if family == "Windows":
        system = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32"
        roots = [system, system / "WindowsPowerShell" / "v1.0"]
    else:
        roots = [Path(x) for x in ("/usr/bin", "/bin", "/usr/sbin", "/sbin")]
    candidate = Path(name)
    if candidate.is_absolute():
        known = {
            "/usr/libexec/ApplicationFirewall/socketfilterfw",
            "/System/Library/PrivateFrameworks/Apple80211.framework/Versions/Current/Resources/airport",
        }
        return name if name in known and candidate.is_file() else None
    if candidate.name != name:
        return None
    for root in roots:
        path = root / name
        if path.is_absolute() and path.is_file() and os.access(path, os.X_OK):
            return str(path)
    return None


def _run(argv, timeout=5):
    # Call only fixed, native programs or this interpreter. No shell or inherited stdin.
    executable = _native_path(argv[0])
    if not executable:
        return None
    try:
        return subprocess.run(
            [executable, *argv[1:]], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL, timeout=timeout, check=False, shell=False,
            encoding="utf-8", errors="replace",
            env={**os.environ, "LC_ALL": "C", "LANG": "C"},
        )
    except (OSError, subprocess.SubprocessError):
        return None


def _stdout(argv, timeout=5):
    result = _run(argv, timeout)
    if result is None or result.returncode != 0 or len(result.stdout) > 1_000_000:
        return None
    return result.stdout


def _json(argv):
    source = _stdout(argv)
    try:
        return json.loads(source) if source is not None else None
    except ValueError:
        return None


def _read(path, max_chars=128000):
    try:
        with Path(path).open(encoding="utf-8", errors="replace") as f:
            return f.read(max_chars)
    except OSError:
        return ""


def _addresses(values):
    valid = []
    for value in values:
        try:
            addr = ipaddress.ip_address(value.split("%", 1)[0])
            if not (addr.is_loopback or addr.is_unspecified or addr.is_multicast):
                valid.append(addr)
        except (AttributeError, ValueError):
            pass
    return valid


def _numeric(value):
    return value if isinstance(value, (int, float)) and not isinstance(value, bool) else 0


def platform_name():
    system = platform.system()
    if system != "Linux":
        return {"Darwin": "macOS", "Windows": "Windows"}.get(system, "Unsupported")
    if Path("/etc/pve").is_dir() and shutil.which("pveversion"):
        return "Proxmox VE"
    release = _read("/etc/os-release", 8192)
    match = re.search(r"^ID=[\"']?([a-z0-9_-]+)[\"']?\s*$", release, re.M)
    return {"ubuntu": "Ubuntu", "debian": "Debian", "fedora": "Fedora", "arch": "Arch Linux"}.get(
        match.group(1) if match else "", "Linux"
    )


def remote_session(env=None):
    """Best effort only; never use absence of these markers as authorization."""
    env = os.environ if env is None else env
    return any(env.get(key) for key in ("SSH_CONNECTION", "SSH_CLIENT", "SSH_TTY", "REMOTEHOST", "XRDP_SESSION", "VNCSESSION", "VNC_SESSION", "WAYPIPE_DISPLAY")) or env.get("SESSIONNAME", "").upper().startswith("RDP-")


def _common(adapters=None, addresses=None, routes=None, dns=None, source=None, *,
            dhcp=None, wifi=None, ethernet=None, vpn=None, bridges=None, mtus=None):
    out = []
    if adapters is None:
        out.append(check("adapters", "Network adapters", "unavailable", "Could not inventory OS network adapters."))
    else:
        count, up = adapters
        out.append(check("adapters", "Network adapters", "pass" if up else "warn",
                         f"{up} of {count} non-loopback interfaces reported up. This may include virtual interfaces.",
                         command=source))
    known = _addresses(addresses) if addresses is not None else None
    for ver in (4, 6):
        id, title = f"address_ipv{ver}", f"IPv{ver} addresses"
        if known is None:
            out.append(check(id, title, "unavailable", "Could not inspect assigned addresses."))
        else:
            family = [a for a in known if a.version == ver]
            link = sum(a.is_link_local for a in family)
            usable = len(family) - link
            out.append(check(id, title, "pass" if usable else "warn",
                             f"{usable} non-link-local and {link} link-local address entries. Literal addresses omitted.",
                             command=source))
    if routes is None:
        out.append(check("default_route", "Default routes", "unavailable", "The route table could not be read."))
    else:
        v4, v6 = routes
        desc = lambda route: "present" if route else ("not found" if route is False else "unavailable")
        out.append(check("default_route", "Default routes", "pass" if v4 or v6 else "warn",
                         f"IPv4: {desc(v4)}. IPv6: {desc(v6)}. This does not establish gateway reachability.",
                         command=source))
    if dns is None:
        out.append(check("dns_config", "DNS configuration", "unavailable", "Could not inspect configured resolvers."))
    else:
        out.append(check("dns_config", "DNS configuration", "pass" if dns else "warn",
                         f"{dns} resolver entries visible. Local stubs may be listed instead of upstream servers.",
                         command=source))
    if known is not None and any(a.version == 4 and a.is_link_local for a in known):
        out.append(check("dhcp", "DHCP indicators", "warn",
                         "A link-local IPv4 address is present. This may indicate a DHCP problem, but can be intentional.",
                         command=source))
    elif dhcp is not None:
        out.append(check("dhcp", "DHCP indicators", "pass" if dhcp else "untested",
                         f"{dhcp} DHCP or dynamic-assignment indicators. Lease renewal and server availability were not tested.",
                         command=source))
    else:
        out.append(check("dhcp", "DHCP indicators", "untested", "No reliable lease-state reading on this platform."))
    if wifi:
        out.append(check("wifi_signal", "Wi-Fi signal", "pass", f"Reported by the active Wi-Fi driver: {wifi[0]:g} {wifi[1]}.",
                         samples=[wifi[0]], unit=wifi[1], command=source))
    else:
        out.append(check("wifi_signal", "Wi-Fi signal", "unavailable",
                         "No active signal reading from an unprivileged supported utility. No Wi-Fi scan was run."))
    if ethernet is not None:
        count, up = ethernet
        out.append(check("ethernet", "Ethernet link", "pass" if up else ("warn" if count else "untested"),
                         f"{up} of {count} identifiable wired adapters reported link or operational up. Reconnect is not tested.",
                         command=source))
    else:
        out.append(check("ethernet", "Ethernet link", "unavailable", "No unambiguous wired link classification."))
    out.append(check("vpn", "VPN indicators", "untested",
                     "A known tunnel interface pattern is present. Session and exit-route behavior were not tested." if vpn
                     else "No known tunnel interface pattern confirmed. This does not rule out a VPN.", command=source))
    out.append(check("bridges", "Virtual bridges", "pass" if bridges else "untested",
                     f"{bridges} bridge indicators. Bridge forwarding and guest reachability were not tested." if bridges is not None
                     else "No supported bridge inventory.", command=source))
    if mtus:
        out.append(check("mtu", "Interface MTU", "pass",
                         f"Configured MTU range: {min(mtus):g} to {max(mtus):g} bytes. Path MTU was not tested.", command=source))
    else:
        out.append(check("mtu", "Interface MTU", "unavailable", "No usable MTU values. Path MTU was not tested."))
    return out


def _linux():
    state = _json(["ip", "-j", "address", "show"])
    info = state if isinstance(state, list) else None
    sysfs = Path("/sys/class/net")
    names = []
    try:
        names = [p.name for p in sysfs.iterdir() if p.name != "lo"]
    except OSError:
        pass
    relevant = [item for item in info or [] if isinstance(item, dict) and item.get("ifname") != "lo"]
    if info is not None:
        names = [item["ifname"] for item in relevant if isinstance(item.get("ifname"), str)]
        up = sum("UP" in item.get("flags", []) for item in relevant)
    else:
        up = sum(_read(sysfs / n / "operstate", 64).strip() == "up" for n in names)
    entries = [addr for item in relevant for addr in item.get("addr_info", []) if isinstance(addr, dict)]
    addr = [e.get("local") for e in entries if isinstance(e.get("local"), str)]
    v6file = _read("/proc/net/if_inet6")
    if info is None:
        for line in v6file.splitlines():
            token = line.split()[0] if line.split() else ""
            if re.fullmatch(r"[0-9a-fA-F]{32}", token):
                addr.append(str(ipaddress.IPv6Address(int(token, 16))))
    # Fall back to bounded kernel views when the iproute2 tool is absent.
    route4, route6 = [_json(["ip", "-j", flag, "route", "show", "default"]) for flag in ("-4", "-6")]
    r4, r6 = _read("/proc/net/route"), _read("/proc/net/ipv6_route")
    has4 = bool(route4) if isinstance(route4, list) else (any(re.match(r"^\S+\s+00000000\s", x) for x in r4.splitlines()[1:]) if r4 else None)
    has6 = bool(route6) if isinstance(route6, list) else (any(re.match(r"^0{32}\s+00\s", x) and not x.endswith(" lo") for x in r6.splitlines()) if r6 else None)
    dns_file = _read("/etc/resolv.conf", 16000)
    dns = len(re.findall(r"^\s*nameserver\s+\S+", dns_file, re.M)) if dns_file else None
    wifi = None
    for line in _read("/proc/net/wireless", 16000).splitlines()[2:]:
        fields = line.partition(":")[2].split()
        if len(fields) > 2 and re.fullmatch(r"-\d{1,3}\.?", fields[2]):
            dbm = float(fields[2].rstrip("."))
            if -150 <= dbm < 0:
                wifi = (dbm, "dBm")
                break
    wired = []
    changes = []
    for name in names:
        # sysfs path components are kernel interface names; reject traversal regardless.
        if not re.fullmatch(r"[A-Za-z0-9_.:-]{1,32}", name) or name in {".", ".."}:
            continue
        d = sysfs / name
        if (d / "device").exists() and _read(d / "type", 20).strip() == "1" and not (d / "wireless").exists() and not (d / "phy80211").exists():
            wired.append(_read(d / "carrier", 12).strip() == "1")
            count = _read(d / "carrier_down_count", 24).strip()
            if count.isdecimal():
                changes.append(int(count))
    out = _common((len(names), up) if info is not None or names else None,
                  addr if info is not None else None,
                  (has4, has6) if has4 is not None or has6 is not None else None, dns,
                  "ip -j address/route; Linux kernel and resolver views",
                  dhcp=sum(e.get("dynamic") is True for e in entries) if info is not None else None,
                  wifi=wifi, ethernet=(len(wired), sum(wired)) if wired else None,
                  vpn=any(n.startswith(("wg", "tun", "tailscale", "tap")) for n in names),
                  bridges=sum((sysfs / n / "bridge").is_dir() for n in names if re.fullmatch(r"[A-Za-z0-9_:-]{1,32}", n)),
                  mtus=[item["mtu"] for item in relevant if _numeric(item.get("mtu")) > 0])
    if info is None and addr:
        count = len([a for a in _addresses(addr) if a.version == 6 and not a.is_link_local])
        idx = next(i for i, item in enumerate(out) if item["id"] == "address_ipv6")
        out[idx] = check("address_ipv6", "IPv6 addresses", "pass" if count else "warn",
                         f"{count} non-link-local entries in the kernel IPv6 view.", command="/proc/net/if_inet6")
    out.append(check("ethernet_reconnect", "Ethernet reconnect", "untested",
                     f"Kernel carrier-down counter across sampled wired interfaces: {sum(changes)} since initialization. No cable transition was triggered." if changes
                     else "No carrier-down counters available; no cable transition was triggered.", command="Linux sysfs"))
    service = {}
    for suffix, unit in (("networkmanager", "NetworkManager"), ("networkd", "systemd-networkd"),
                         ("tailscale", "tailscaled"), ("docker", "docker")):
        r = _run(["systemctl", "--no-pager", "is-active", unit], timeout=2)
        value = r.stdout.strip() if r else ""
        service[suffix] = value if value in {"active", "inactive", "failed", "activating", "deactivating"} else None
    states = [f"{name}: {service[name]}" for name in ("networkmanager", "networkd") if service[name]]
    out.append(check("services", "Network service state", "warn" if "failed" in service.values() else ("pass" if "active" in states_to_values(service) else "untested"),
                     "; ".join(states) if states else "No known network manager state obtained.", command="systemctl is-active"))
    for id, label in (("tailscale", "Tailscale"), ("docker", "Docker")):
        value = service[id]
        out.append(check(id, label, "pass" if value == "active" else ("warn" if value == "failed" else "untested"),
                         f"Local service: {value}. Connectivity not probed." if value else "Local service state not available; connectivity not probed.",
                         command="systemctl is-active"))
    devcount = sum((sysfs / n / "device" / "driver").is_symlink() for n in names if re.fullmatch(r"[A-Za-z0-9_:-]{1,32}", n))
    out.append(check("drivers", "Network adapter drivers", "pass" if devcount else "unavailable",
                     f"{devcount} interfaces have a kernel device-driver link. Driver names and device IDs omitted.", command="Linux sysfs"))
    return out


def states_to_values(service):
    return [service[name] for name in ("networkmanager", "networkd")]

def _mac():
    config = _stdout(["ifconfig", "-a"])
    blocks = re.split(r"(?m)(?=^[A-Za-z][A-Za-z0-9._:-]*:\s+flags=)", config) if config else []
    blocks = [b for b in blocks if b.strip() and not b.startswith("lo0:")]
    v4 = _run(["route", "-n", "get", "default"])
    v6 = _run(["route", "-n", "get", "-inet6", "default"])
    resolver = _stdout(["scutil", "--dns"])
    wifi = None
    airport = "/System/Library/PrivateFrameworks/Apple80211.framework/Versions/Current/Resources/airport"
    if Path(airport).is_file():
        status = _stdout([airport, "-I"], 2) or ""
        found = re.search(r"(?m)^\s*agrCtlRSSI:\s*(-[0-9]{1,3})\s*$", status)
        if found and -150 <= int(found.group(1)) < 0:
            wifi = (int(found.group(1)), "dBm")
    wired, wired_up = 0, 0
    # Only count explicitly identified Ethernet hardware, not all en* interfaces.
    ports = _stdout(["networksetup", "-listallhardwareports"]) or ""
    for stanza in re.split(r"\n\s*\n", ports):
        label = re.search(r"(?m)^Hardware Port:\s*(.*)$", stanza)
        device = re.search(r"(?m)^Device:\s*(en\d+)\s*$", stanza)
        if label and device and re.search(r"(?i)\bethernet\b", label.group(1)):
            wired += 1
            for b in blocks:
                if b.startswith(device.group(1) + ":"):
                    wired_up += bool(re.search(r"(?m)^\s*status:\s*active\s*$", b))
    out = _common((len(blocks), sum(bool(re.search(r"<(?:[^>]*,)?UP(?:,|>)", b.splitlines()[0])) for b in blocks))
                  if config is not None else None,
                  [value for block in blocks for value in re.findall(r"(?m)^\s*inet6?\s+(\S+)", block)] if config is not None else None,
                  (v4.returncode == 0 if v4 else None, v6.returncode == 0 if v6 else None) if v4 or v6 else None,
                  len(re.findall(r"(?m)^\s*nameserver\[\d+\]\s*:", resolver)) if resolver is not None else None,
                  "ifconfig; route -n get; scutil --dns", wifi=wifi, ethernet=(wired, wired_up) if wired else None,
                  vpn=any(re.match(r"(?:utun|tap|tun|ppp)\d", b) for b in blocks),
                  bridges=sum(bool(re.match(r"bridge\d", b)) for b in blocks) if config is not None else None,
                  mtus=[int(m) for b in blocks for m in re.findall(r"\bmtu ([0-9]{2,7})\b", b.splitlines()[0])])
    proxies = _stdout(["scutil", "--proxy"])
    if proxies is not None:
        enabled = bool(re.search(r"(?m)^\s*(?:HTTPEnable|HTTPSEnable|SOCKSEnable|ProxyAutoConfigEnable|ProxyAutoDiscoveryEnable)\s*:\s*1\b", proxies))
        out.append(check("system_proxy", "System proxy", "warn" if enabled else "pass",
                         "A system proxy setting is enabled." if enabled else "No supported active system proxy flag.", command="scutil --proxy"))
    firewall = _stdout(["/usr/libexec/ApplicationFirewall/socketfilterfw", "--getglobalstate"], 3)
    enabled = re.search(r"\(\s*State\s*=\s*([012])\s*\)", firewall or "")
    if enabled:
        off = enabled.group(1) == "0"
        out.append(check("firewall", "Application firewall", "warn" if off else "pass",
                         "macOS application firewall reports disabled." if off else "macOS application firewall reports enabled. Rules not exported.",
                         command="socketfilterfw --getglobalstate"))
    return out


_WINDOWS_PS = r"""
[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)
$ErrorActionPreference = 'Stop'
function Read-Optional([scriptblock]$Read) {
  try { & $Read } catch { $null }
}
$adapters = Read-Optional { @(Get-NetAdapter -ErrorAction Stop | Select-Object Name, Status, HardwareInterface, NdisPhysicalMedium, DriverVersion, DriverInformation) }
$addresses = Read-Optional { @(Get-NetIPAddress -ErrorAction Stop | Select-Object IPAddress) }
$routes = Read-Optional { @(Get-NetRoute -ErrorAction Stop | Where-Object { $_.DestinationPrefix -in '0.0.0.0/0','::/0' } | Select-Object DestinationPrefix) }
$dns = Read-Optional { @(Get-DnsClientServerAddress -ErrorAction Stop | ForEach-Object { $_.ServerAddresses } ) }
$dhcp = Read-Optional { @(Get-NetIPInterface -ErrorAction Stop | Where-Object { $_.AddressFamily -eq 'IPv4' -and $_.Dhcp -eq 'Enabled' }).Count }
$mtu = Read-Optional { @(Get-NetIPInterface -ErrorAction Stop | Select-Object -ExpandProperty NlMtu) }
$profiles = Read-Optional { @(Get-NetFirewallProfile -ErrorAction Stop | Select-Object Enabled) }
[pscustomobject]@{adapters=$adapters; addresses=$addresses; routes=$routes; dns=$dns; dhcp=$dhcp; mtu=$mtu; profiles=$profiles} | ConvertTo-Json -Depth 4 -Compress
"""


def _objects(value):
    if isinstance(value, list):
        return [x for x in value if isinstance(x, dict)]
    return [value] if isinstance(value, dict) else None


def _windows():
    raw = _json(["powershell.exe", "-NoLogo", "-NoProfile", "-NonInteractive", "-Command", _WINDOWS_PS])
    if not isinstance(raw, dict):
        raw = {}
    adapters, addr, routes = [_objects(raw.get(k)) for k in ("adapters", "addresses", "routes")]
    wired = [
        a for a in adapters or []
        if a.get("HardwareInterface") is True and str(a.get("NdisPhysicalMedium", "")).lower() in ("14", "802.3", "802.3 ethernet")
    ]
    dns = raw.get("dns")
    n_dns = len(dns) if isinstance(dns, list) else 1 if isinstance(dns, str) else None
    rates = raw.get("mtu")
    mtus = [x for x in (rates if isinstance(rates, list) else [rates]) if 0 < _numeric(x) < 2**24]
    wifi = None
    info = _stdout(["netsh.exe", "wlan", "show", "interfaces"], 4)
    for val in re.findall(r"(?mi)^\s*Signal\s*:\s*(\d{1,3})%\s*$", info or ""):
        if 0 <= int(val) <= 100:
            wifi = (int(val), "%")
            break
    out = _common((len(adapters), sum(a.get("Status") == "Up" for a in adapters)) if adapters is not None else None,
                  [a.get("IPAddress") for a in addr] if addr is not None else None,
                  (any(r.get("DestinationPrefix") == "0.0.0.0/0" for r in routes),
                   any(r.get("DestinationPrefix") == "::/0" for r in routes)) if routes is not None else None,
                  n_dns, "PowerShell Get-Net* and netsh wlan show interfaces",
                  dhcp=raw.get("dhcp") if isinstance(raw.get("dhcp"), int) else None,
                  wifi=wifi, ethernet=(len(wired), sum(a.get("Status") == "Up" for a in wired)) if wired else None,
                  vpn=any(re.search(r"(?i)\b(tailscale|wireguard|vpn)\b", str(a.get("Name", ""))) for a in adapters or []),
                  bridges=None, mtus=mtus)
    if adapters:
        drivers = sum(bool(a.get("DriverVersion") or a.get("DriverInformation")) for a in adapters)
        out.append(check("drivers", "Network adapter drivers", "pass" if drivers else "unavailable",
                         f"{drivers} adapter entries expose driver metadata. Identifiers omitted.", command="Get-NetAdapter"))
    profiles = _objects(raw.get("profiles"))
    if profiles:
        enabled = sum(p.get("Enabled") in (True, "True") for p in profiles)
        out.append(check("firewall", "Firewall profiles", "pass" if enabled == len(profiles) else "warn",
                         f"{enabled} of {len(profiles)} Windows firewall profiles report enabled. Rules not exported.",
                         command="Get-NetFirewallProfile"))
    return out


def _target(target):
    if not isinstance(target, str) or not target or len(target) > 253 or target != target.strip() or "%" in target:
        raise ValueError("Provide one IP or hostname without URL, port, or zone ID.")
    try:
        addr = ipaddress.ip_address(target)
    except ValueError:
        name = target.rstrip(".") if target.endswith(".") else target
        if not name or not re.fullmatch(r"[a-zA-Z0-9.-]+", name):
            raise ValueError("Provide one ASCII hostname or literal IP.")
        if any(not re.fullmatch(r"[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?", part) for part in name.split(".")):
            raise ValueError("Invalid DNS label; supply one hostname.")
        if re.fullmatch(r"[0-9.]+", name) or any(part.lower().startswith("0x") for part in name.split(".")):
            raise ValueError("Ambiguous address notation; supply a standard IP.")
        return target, None
    if addr.is_multicast or addr.is_unspecified or addr == ipaddress.IPv4Address("255.255.255.255"):
        raise ValueError("Only a single unicast endpoint can be probed.")
    return target, addr


_RESOLVE = (
    "import json,socket,sys;"
    "a=socket.getaddrinfo(sys.argv[1],None,type=socket.SOCK_STREAM);"
    "print(json.dumps(list(dict.fromkeys(x[4][0] for x in a))[:16]))"
)


def _parse_ping(s):
    if not s:
        return None, []
    # Missing reply times are missing samples, never zero-latency packets.
    times = [float(v.replace(",", ".")) for v in re.findall(r"\btime\s*=\s*(\d+(?:[.,]\d+)?)\s*ms\b", s, re.I)]
    found = re.search(r"(\d+(?:[.,]\d+)?)%\s*(?:packet loss|loss)", s, re.I)
    loss = float(found.group(1).replace(",", ".")) if found else None
    return loss if loss is None or 0 <= loss <= 100 else None, times[:3]


def _probe(target, enabled, system, tcp_port=None):
    dns, latency, loss = [
        check(id, title, "untested", "Enable the approved probe and specify one endpoint.")
        for id, title in (("dns_resolution", "DNS resolution"), ("latency", "Latency"), ("packet_loss", "Packet loss"))
    ]
    if not target or not enabled:
        return [dns, latency, loss]
    try:
        name, addr = _target(target)
    except ValueError:
        dns.update(status="untested", summary="Rejected unsafe or ambiguous target. No traffic sent.")
        return [dns, latency, loss]
    if addr is None:
        parsed = _json([sys.executable, "-I", "-c", _RESOLVE, name])
        options = _addresses(parsed if isinstance(parsed, list) else [])
        # Loopback is a legitimate explicit target; it is not the Internet.
        if isinstance(parsed, list) and not options:
            options = [ipaddress.ip_address(x) for x in parsed if x in ("127.0.0.1", "::1")]
        if not options:
            dns.update(status="warn", summary="The OS resolver returned no usable result or timed out. This is not proof that DNS is down.",
                       command="Scoped OS name resolution")
            return [dns, latency, loss]
        dns.update(status="pass", summary=f"The OS resolved the approved name to {len(options)} usable address entries; addresses omitted.",
                   command="Scoped OS name resolution")
        addr = options[0]
    else:
        dns.update(summary="Literal address was used; no DNS query requested.")
    service = []
    if type(tcp_port) is int and 1 <= tcp_port <= 65535:
        # One handshake to the already selected address, no HTTP or credentials.
        label = "Authorized TCP service"
        try:
            with socket.create_connection((str(addr), tcp_port), timeout=2):
                service.append(check("local_services", label, "pass",
                                     "The selected service answered a TCP handshake. Application health was not checked.",
                                     command="Single TCP connect to the approved endpoint"))
        except OSError:
            service.append(check("local_services", label, "warn",
                                 "No TCP connection was established. Filtering, routing, or service state may be responsible.",
                                 command="Single TCP connect to the approved endpoint"))
    if system == "Windows":
        command = ["ping.exe", f"-{addr.version}", "-n", "3", "-w", "900", str(addr)]
    elif system == "Darwin":
        command = ["ping6" if addr.version == 6 else "ping", "-n", "-c", "3", str(addr)]
    elif system == "Linux":
        command = ["ping", f"-{addr.version}", "-n", "-c", "3", "-W", "1", str(addr)]
    else:
        return [dns, latency, loss, *service]
    process = _run(command, timeout=7)
    if process is None:
        for item in (latency, loss):
            item.update(status="unavailable", summary="The ping utility was missing, denied, or timed out.")
        return [dns, latency, loss, *service]
    observed_loss, times = _parse_ping(process.stdout[:12000])
    latency.update(
        status="pass" if times else "unavailable",
        summary=f"{len(times)} ICMP reply time samples, one approved endpoint only." if times else "No numeric ICMP reply time was reported.",
        command="ping (three packets to one approved endpoint)", samples=times, unit="ms",
    )
    if observed_loss is None:
        loss.update(status="unavailable", summary="The utility did not return a recognized packet-loss summary.")
    else:
        loss.update(status="warn" if observed_loss else "pass",
                    summary=f"Observed {observed_loss:g}% ICMP packet loss over three attempts. Filtering does not prove an outage.",
                    command="ping (three packets to one approved endpoint)", samples=[observed_loss], unit="%")
    return [dns, latency, loss, *service]


def collect(target=None, online=False, tcp_port=None):
    """Collect local snapshots; no network traffic unless both arguments opt in."""
    system = platform.system()
    collector = {"Linux": _linux, "Darwin": _mac, "Windows": _windows}.get(system)
    out = collector() if collector else _common()
    env = platform_name()
    try:
        elevated = bool(os.geteuid() == 0)
    except AttributeError:
        try:
            import ctypes
            elevated = bool(ctypes.windll.shell32.IsUserAnAdmin()) if system == "Windows" else None
        except (AttributeError, OSError):
            elevated = None
    flags = ["Elevated" if elevated else ("Unprivileged" if elevated is False else "Privilege unknown")]
    if remote_session():
        flags.append("remote-session marker detected")
    out.append(check("network_environment", "Network environment", "pass" if collector else "unavailable",
                     f"{env}. {'; '.join(flags)}. No configuration changed."))
    prox = any(k.lower() in {"https_proxy", "http_proxy", "all_proxy"} and v for k, v in os.environ.items())
    out.append(check("proxy", "Proxy environment", "warn" if prox else "pass",
                     "Proxy environment variable names are present; values omitted." if prox
                     else "No standard proxy environment variable detected. App or OS settings can differ."))
    if system == "Linux":
        fw = _run(["ufw", "status"], 2)
        match = re.search(r"(?mi)^Status:\s*(active|inactive)\s*$", fw.stdout if fw and fw.returncode == 0 else "")
        if match:
            active = match.group(1).lower() == "active"
            out.append(check("firewall", "UFW status", "pass" if active else "warn",
                             "UFW reports active." if active else "UFW reports inactive; other firewall rules may apply.", command="ufw status"))
    extra = {
        "firewall": ("Firewall", "No readable supported firewall status. No elevation or configuration changes attempted."),
        "services": ("Network services", "No cross-platform service rule selected."),
        "drivers": ("Adapter driver metadata", "Not collected with available native tools."),
        "ethernet_reconnect": ("Ethernet reconnect", "No reconnect procedure was triggered."),
        "tailscale": ("Tailscale", "Service and peer connectivity not checked."),
        "docker": ("Docker", "Service and bridge connectivity not checked."),
        "ip_conflict": ("IP conflicts", "Requires corroborating event or duplicate-address evidence; no LAN probing performed."),
        "gateway": ("Default gateway reachability", "Not automatically contacted. Use an approved explicit target for ICMP."),
        "router": ("Router accessibility", "Not automatically contacted or modified."),
        "internet": ("Internet accessibility", "No general Internet claim is made from route entries or a single endpoint."),
        "captive_portal": ("Captive portal", "No third-party portal detection request was made."),
        "speed": ("Internet speed", "Off by default; run a separately approved manual test and record its provider and time."),
        "local_services": ("Local services / Home Assistant", "No port scanning or application traffic was generated."),
    }
    if collector:
        out.extend(_probe(target, online, system, tcp_port))
    else:
        out.extend(_probe(None, False, system))
    existing = {item["id"] for item in out}
    out.extend(check(id, title, "untested", summary) for id, (title, summary) in extra.items() if id not in existing)
    return out

