import socket
import unittest
from unittest.mock import patch

from diagnostics.checks import _probe


class ScopedServiceTests(unittest.TestCase):
    def test_single_loopback_handshake(self):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
            listener.bind(("127.0.0.1",0))
            listener.listen(1)
            listener.settimeout(2)
            with patch("diagnostics.checks._run", return_value=None):
                result = _probe("127.0.0.1", True, "Linux", listener.getsockname()[1])
            conn, _ = listener.accept()
            conn.close()
        row = next(item for item in result if item["id"]=="local_services")
        self.assertEqual(row["status"],"pass")
        self.assertNotIn("127.0.0.1", str(result))

    def test_no_handshake_without_online_opt_in(self):
        with patch("diagnostics.checks.socket.create_connection") as conn:
            checks = _probe("127.0.0.1", False, "Linux", 8123)
        conn.assert_not_called()
        self.assertTrue(all(row["status"]=="untested" for row in checks))

    def test_does_not_search_untrusted_path(self):
        from diagnostics.checks import _native_path
        with patch.dict("os.environ",{"PATH":"/tmp"}):
            self.assertIsNone(_native_path("./ping"))
