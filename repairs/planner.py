"""Evidence-linked plans. This module does not execute repairs."""
STEPS = {
    "ethernet": ("Check the physical Ethernet link", "Try a known-good cable and switch port at the device.", "Record the original cable/port; use the console if you may lose remote access.", "Restore the original cable/port.", "Repeat adapter/link and gateway checks."),
    "dhcp": ("Review DHCP lease and address assignment", "Confirm the intended interface uses DHCP instead of a static address. If approved, renew only that interface using the OS network UI.", "Record current IPv4/IPv6, gateway and DNS settings privately. Confirm local console and backup connectivity.", "Restore the prior settings; if still offline, stop and use local recovery.", "Verify the expected address/subnet and gateway; then repeat scoped DNS."),
    "dns_resolution": ("Compare resolver and gateway health", "Check whether the symptom affects one authorized name or several. Review current resolver policy before any approved change.", "Record configured DNS for the intended interface and VPN state.", "Restore the previous interface DNS and VPN settings.", "Repeat lookup of the same authorized name and confirm internal names still work."),
    "default_route": ("Review the default route with the network owner", "Check which interface and gateway should own the default route. Do not delete routes during an active session.", "Have local console access and record existing routes and network configuration.", "Restore the saved route configuration using the platform's recovery tools.", "Confirm the expected default route and test the intended gateway."),
}

def make_plan(report):
    remote = report["device"].get("remote_session","unknown")
    result = []
    for c in report["checks"]:
        if c["status"] not in {"fail","warn"} or c["id"] not in STEPS:
            continue
        title, action, backup, rollback, verify = STEPS[c["id"]]
        result.append({"check_id": c["id"], "title": title, "status":"pending", "action": action,
                       "backup":backup, "rollback":rollback, "verify":verify})
    return {"mode":"plan_only","based_on":report["mode"],"remote_session":remote,
            "mutation_allowed":False,"requires_explicit_approval":True,
            "next_step":"If needed, review the plan at the affected device. Confirm local console and recovery access before any change; remote detection cannot prove safety.",
            "proposals":result}
