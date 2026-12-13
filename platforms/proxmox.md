# Proxmox VE

Diagnose the node and its guest separately. A guest can have a working interface while host management is unreachable, and the node can be healthy while a guest has a VLAN mismatch.

- Check physical NIC carrier and the bridge’s membership without changing either.
- Compare bridge state, VLAN intent, host management path, and guest connectivity. Identify which device owns the route before proposing a repair.
- Distinguish a host Ethernet cable reconnect issue from a guest's DHCP lease, Home Assistant service, or virtual bridge issue.
- Keep bridge/configuration identifiers and internal addresses out of public reports.
- Never reload host networking, edit the management bridge, or restart the host from a remote session without an independently confirmed recovery console and a separately approved recovery plan. No CI runner reproduces your actual uplink or bridge layout.
