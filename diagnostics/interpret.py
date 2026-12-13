"""Conservative explanations for measured symptoms, never a repair claim."""


def explain(checks):
    checks = {item["id"]: item for item in checks}
    result = []

    def measured(check_id, *states):
        return checks.get(check_id, {}).get("status") in states

    def finding(title, severity, explanation, recommendation, *check_ids):
        result.append(dict(title=title, severity=severity, explanation=explanation,
                           recommendation=recommendation, check_ids=list(check_ids)))

    if measured("adapters", "warn", "fail"):
        finding("No active adapter was reported", "high",
                "The adapter check reported no adapter as up. That does not identify whether the cause is a cable, radio, driver, or policy.",
                "At the affected device, check link lights or Wi-Fi association, then collect another report.", "adapters")
    if measured("default_route","warn","fail") and "IPv4: not found" in checks["default_route"]["summary"] and measured("address_ipv4","pass"):
        finding("An address is present but no default route was found", "high",
                "The device may still reach its local subnet. A missing default route could prevent access to other networks.",
                "Review the intended gateway for the affected interface without changing routes remotely.", "default_route","address_ipv4")
    if measured("dns_resolution","warn","fail"):
        finding("The selected name did not resolve", "medium",
                "The lookup failed. The result alone cannot distinguish a bad name from a resolver, policy, or routing problem.",
                "Check the known hostname and resolver status, then repeat the same authorized lookup.", "dns_resolution")
    if measured("packet_loss","warn", "fail"):
        finding("Some scoped ICMP probes did not return", "medium",
                "This can reflect link loss, congestion, filtering, or rate limiting. It does not prove that normal application traffic is lost.",
                "Repeat the scoped check and compare it with the affected application's behavior.", "packet_loss")
    return result
