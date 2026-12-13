#!/usr/bin/env python3
"""Offline report and read-only diagnostics entry point."""
import argparse
import base64
import datetime as dt
import hashlib
import ipaddress
import json
import math
import os
from pathlib import Path
import platform
import re
import sys
import tempfile
import webbrowser

from repairs.planner import make_plan

ROOT = Path(__file__).resolve().parent
STATUSES = {"pass", "warn", "fail", "untested", "unavailable"}
REPAIR_STATES = {"pending", "completed", "failed", "rolled_back", "partial", "skipped"}
CHECK_KEYS = {"id", "title", "status", "summary", "evidence", "command", "samples", "unit"}
MAX_BYTES = 2_000_000
PATTERNS = (
    (r"(?im)\b(?:bearer|basic)\s+[A-Za-z0-9._~+/=-]+", "[credential]"),
    (r"(?i)(?:https?|socks5?)://[^/\s]+", "[network URL]"),
    (r"(?im)\b(?:api[ _-]?key|private[ _-]?key|password|passwd|secret|token|ssid|psk|authorization)\s*[:=]\s*.*$", "[sensitive setting]"),
    (r"(?i)\b[\w.%+-]+@[\w.-]+\.[A-Z]{2,}\b", "[email]"),
    (r"(?i)\b(?:[0-9a-f]{2}[:-]){5}[0-9a-f]{2}\b", "[hardware address]"),
    (r"(?i)(?<![\w:])(?:[\da-f]{0,4}:){2,}[\da-f:.]*(?:%[\w.-]+)?(?!\w)", "[IPv6 address]"),
    (r"(?<![\w.])(?:\d{1,3}\.){3}\d{1,3}(?![\w.])", "[IPv4 address]"),
)

def clean(value, limit=600):
    if not isinstance(value, str):
        return ""
    for regex, replacement in PATTERNS:
        value = re.sub(regex, replacement, value)
    return "".join(c for c in value if c.isprintable() or c == "\n")[:limit].strip()

def entries(value, limit=100):
    return value[:limit] if isinstance(value, list) else []

def health(checks):
    weights = {"pass": 1, "warn": 0.5, "fail": 0}
    values = [weights[c["status"]] for c in checks if c["status"] in weights]
    return {"score": round(100*sum(values)/len(values)) if values else None,
            "assessed": len(values), "total": len(checks)}

def remote_state():
    if any(os.environ.get(k) for k in ("SSH_CONNECTION", "SSH_CLIENT", "SSH_TTY", "XRDP_SESSION", "VNCSESSION", "VNC_DESKTOP", "REMOTEHOST")):
        return "remote"
    session = os.environ.get("SESSIONNAME", "").upper()
    if session.startswith(("RDP-", "ICA-")) or os.environ.get("XDG_SESSION_TYPE") == "tty":
        return "remote" if session else "unknown"
    # Desktop presence is not proof of physical console access.
    return "unknown"

def device_info():
    family = platform.system()
    distribution = ""
    if family == "Linux":
        try:
            distribution = platform.freedesktop_os_release().get("PRETTY_NAME", "")
        except OSError:
            pass
        if Path("/usr/sbin/pveversion").is_file():
            distribution = "Proxmox VE · " + distribution
    elevated = getattr(os, "geteuid", lambda: None)()
    if family == "Windows":
        try:
            import ctypes
            elevated = 0 if ctypes.windll.shell32.IsUserAnAdmin() else 1
        except (AttributeError, OSError):
            pass
    return {"platform": family, "release": platform.release(), "distribution": distribution,
            "privilege": "elevated" if elevated == 0 else "standard" if elevated is not None else "unknown",
            "remote_session": remote_state()}

def clean_record(data):
    if not isinstance(data, dict) or data.get("schema_version") != "1.0":
        raise ValueError("Expected a FixMyNetwork report with schema_version 1.0.")
    if data.get("mode") not in {"live", "demo"}:
        raise ValueError("Report mode must be live or demo.")
    when = data.get("generated_at")
    if not isinstance(when, str) or dt.datetime.fromisoformat(when.replace("Z","+00:00")).tzinfo is None:
        raise ValueError("Use an ISO 8601 report timestamp with a timezone.")
    device = data.get("device") if isinstance(data.get("device"), dict) else {}
    scope = data.get("scope") if isinstance(data.get("scope"), dict) else {}
    result = {"schema_version": "1.0", "generated_at": when, "mode": data["mode"],
              "device": {k: clean(device.get(k), 100) or "unknown" for k in ("platform","release","distribution","privilege","remote_session")},
              "scope": {k: scope.get(k) is True for k in ("target_provided","online")},
              "checks": [], "findings": [], "repairs": []}
    used = set()
    for c in entries(data.get("checks")):
        if not isinstance(c, dict) or not isinstance(c.get("status"), str) or c["status"] not in STATUSES:
            continue
        ident = c.get("id")
        if not isinstance(ident, str) or not re.fullmatch(r"[a-z0-9_-]{1,60}", ident) or ident in used:
            continue
        used.add(ident)
        check = {"id": ident, "title": clean(c.get("title")) or ident, "status": c["status"],
                 "summary": clean(c.get("summary")), "evidence": [s for x in entries(c.get("evidence"), 16) if (s := clean(x))]}
        for key in ("command","unit"):
            if key in c:
                check[key] = clean(c[key], 150)
        samples = [x for x in entries(c.get("samples")) if type(x) in (int,float) and -1e12 <= x <= 1e12 and math.isfinite(x)]
        if samples:
            check["samples"] = samples
        result["checks"].append(check)
    for f in entries(data.get("findings"), 30):
        if isinstance(f, dict):
            refs = [x for x in entries(f.get("check_ids"), 20) if isinstance(x,str) and x in used]
            if refs:
                result["findings"].append({**{k:clean(f.get(k)) for k in ("title","severity","explanation","recommendation")}, "check_ids":refs})
    for r in entries(data.get("repairs"), 50):
        if isinstance(r, dict) and isinstance(r.get("status"),str) and r["status"] in REPAIR_STATES:
            result["repairs"].append({**{k: clean(r.get(k)) for k in ("title","verification","rollback","before","after")}, "status":r["status"]})
    result["health"] = health(result["checks"])
    return result

def read_report(path):
    with Path(path).open("rb") as handle:
        raw = handle.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise ValueError("Report exceeds the 2 MB input limit.")
    return clean_record(json.loads(raw))

def make_html(report):
    assets = ROOT / "interface"
    payload = json.dumps(report, ensure_ascii=True, allow_nan=False)
    payload = payload.replace("&", "\\u0026").replace("<", "\\u003c").replace(">", "\\u003e")
    fields = {"CSS": (assets/"report.css").read_text(encoding="utf-8"), "JS": (assets/"report.js").read_text(encoding="utf-8"), "DATA": payload}
    template = (assets/"report.html").read_text(encoding="utf-8")
    digest = base64.b64encode(hashlib.sha256(fields["JS"].encode("utf-8")).digest()).decode("ascii")
    template = template.replace("script-src 'unsafe-inline'", f"script-src 'sha256-{digest}'")
    if any(template.count("{{" + key + "}}") != 1 for key in fields):
        raise ValueError("Report template is missing an asset slot.")
    return re.sub(r"\{\{(CSS|JS|DATA)\}\}",lambda m: fields[m[1]],template)

def atomic_write(path, content):
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=path.parent, delete=False) as f:
        temp = Path(f.name)
        try:
            f.write(content)
            f.close()
            os.replace(temp, path)
        finally:
            temp.unlink(missing_ok=True)

def write_report(report, folder, open_browser=False):
    out = Path(folder).resolve()
    out.mkdir(parents=True, exist_ok=True)
    html = make_html(report)
    atomic_write(out/"report.json", json.dumps(report, indent=2, ensure_ascii=False, allow_nan=False)+"\n")
    atomic_write(out/"report.html", html)
    path = out/"report.html"
    print(path)
    desktop = platform.system() in ("Windows","Darwin") or any(os.environ.get(x) for x in ("DISPLAY","WAYLAND_DISPLAY"))
    if open_browser and desktop and remote_state() != "remote":
        try:
            webbrowser.open(path.as_uri())
        except (OSError, webbrowser.Error):
            pass
    return path

def new_report(mode, checks, *, target=False, online=False):
    from diagnostics.interpret import explain
    return clean_record({"schema_version":"1.0", "mode":mode,
                         "generated_at":dt.datetime.now(dt.timezone.utc).isoformat(),
                         "device":device_info(), "checks":checks, "findings":explain(checks),
                         "scope":{"target_provided":target,"online":online}})

def validate_target(value):
    if not value:
        return None
    try:
        parsed = ipaddress.ip_address(value)
        if parsed.is_multicast or parsed.is_unspecified or parsed.is_link_local or "%" in value or value == "255.255.255.255":
            raise argparse.ArgumentTypeError("Specify a single unicast destination without a scope suffix.")
        return value
    except ValueError:
        if len(value) <= 253 and re.fullmatch(r"[a-zA-Z0-9](?:[a-zA-Z0-9-]*[a-zA-Z0-9])?(?:\.[a-zA-Z0-9](?:[a-zA-Z0-9-]*[a-zA-Z0-9])?)*", value) and not re.fullmatch(r"[\d.]+",value):
            return value
        raise argparse.ArgumentTypeError("Specify one hostname or unicast IP, not a range, URL or command.")

def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    for name in ("diagnose","demo","render","plan"):
        cmd = sub.add_parser(name)
        if name in {"render","plan"}:
            cmd.add_argument("report")
        if name != "plan":
            cmd.add_argument("--out", default="./fixmynetwork-report")
            cmd.add_argument("--no-open", action="store_true")
        if name == "diagnose":
            cmd.add_argument("--target", type=validate_target, help="One explicitly authorized hostname or IP.")
            cmd.add_argument("--tcp-port", type=int, help="Optional single TCP service port on the approved target.")
            cmd.add_argument("--online", action="store_true", help="Allow scoped DNS/ICMP for --target; no upload.")
    args = parser.parse_args(argv)
    try:
        if args.action in ("render","plan"):
            report = read_report(args.report)
        elif args.action == "demo":
            report = read_report(ROOT/"examples"/"sample-report.json")
        else:
            from diagnostics.checks import collect
            if bool(args.target) != args.online:
                parser.error("Scoped probes require both --target and --online.")
            if args.tcp_port is not None and (not args.online or not 1 <= args.tcp_port <= 65535):
                parser.error("--tcp-port needs approved online scope and a port from 1 to 65535.")
            report = new_report("live", collect(target=args.target, online=args.online, tcp_port=args.tcp_port), target=bool(args.target), online=args.online)
        if args.action == "plan":
            print(json.dumps(make_plan(report), indent=2))
        else:
            write_report(report,args.out,not args.no_open)
    except (OSError, ValueError, TypeError, RecursionError) as err:
        print(f"FixMyNetwork: {clean(str(err))}",file=sys.stderr)
        return 1
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
