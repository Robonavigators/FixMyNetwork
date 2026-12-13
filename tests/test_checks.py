import json
import subprocess
import unittest
from unittest.mock import patch

from diagnostics import checks


class CheckTests(unittest.TestCase):
    def test_explicit_scope(self):
        for target in ("-c4", "http://example.com", "example.org;id", "fe80::1%eth0",
                       "224.0.0.1", "255.255.255.255", "0.0.0.0", "::", "10.0.0.0/24",
                       "0x7f000001", "127.1", "hostname..test", " hostname"):
            with self.subTest(target=target), self.assertRaises(ValueError):
                checks._target(target)
        self.assertEqual(checks._target("my-host.test")[0], "my-host.test")
        self.assertEqual(str(checks._target("::1")[1]), "::1")

    def test_offline_does_not_execute_probe(self):
        with patch.object(checks, "_run") as command:
            checks._probe("example.test", False, "Linux")
            checks._probe(None, True, "Linux")
            checks._probe("http://example.test", True, "Linux")
            command.assert_not_called()

    def test_parse_unix_and_windows_ping(self):
        result = checks._parse_ping("icmp_seq=1 time=0.94 ms\n3 packets transmitted, 1 received, 66.6667% packet loss")
        self.assertEqual(result, (66.6667, [0.94]))
        self.assertEqual(checks._parse_ping("time<1ms\nLost = 0 (0% loss)"), (0.0, []))
        self.assertEqual(checks._parse_ping("command not found"), (None, []))

    def test_packet_failure_is_not_claimed_outage(self):
        response = subprocess.CompletedProcess([], 1, stdout="3 packets transmitted, 0 received, 100% packet loss")
        with patch.object(checks, "_run", return_value=response) as run:
            rows = checks._probe("192.0.2.9", True, "Linux")
        self.assertEqual(run.call_count, 1)
        self.assertEqual(run.call_args.args[0][-1], "192.0.2.9")
        self.assertEqual(rows[-1]["samples"], [100.0])
        self.assertNotIn("192.0.2.9", json.dumps(rows))

    def test_configured_addresses_are_not_exported(self):
        rows = checks._common((3, 2), ["fe80::cafe", "198.51.100.42", "169.254.2.9"], (True, False), 1)
        by_id = {r["id"]: r for r in rows}
        self.assertEqual(by_id["dhcp"]["status"], "warn")
        self.assertEqual(by_id["address_ipv4"]["status"], "pass")
        self.assertEqual(by_id["address_ipv6"]["status"], "warn")
        exported = json.dumps(rows)
        for secret in ("fe80::cafe", "198.51.100.42", "169.254.2.9"):
            self.assertNotIn(secret, exported)

    def test_remote_session_indicators(self):
        self.assertTrue(checks.remote_session({"SSH_CONNECTION": "do not report"}))
        self.assertTrue(checks.remote_session({"SESSIONNAME": "RDP-Tcp#4"}))
        self.assertFalse(checks.remote_session({}))

    def test_unknown_os_uses_no_platform_commands(self):
        with patch.object(checks.platform, "system", return_value="Unknown"), patch.object(checks, "_run") as run:
            rows = checks.collect("example.test", True)
        run.assert_not_called()
        self.assertEqual(next(r["status"] for r in rows if r["id"] == "network_environment"), "unavailable")
        self.assertEqual(len({r["id"] for r in rows}), len(rows))

