import copy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import fixmynetwork as fm
from repairs.planner import make_plan

BASE = json.loads((fm.ROOT / "examples/sample-report.json").read_text(encoding="utf-8"))

class ReportTests(unittest.TestCase):
    def test_score_is_derived_and_unknown_excluded(self):
        raw = copy.deepcopy(BASE)
        initial = fm.clean_record(raw)
        self.assertLess(initial["health"]["assessed"],initial["health"]["total"])
        raw["health"]["score"] = 1000
        self.assertEqual(initial["health"],fm.clean_record(raw)["health"])
        self.assertIsNone(fm.health([{"status":"untested"}])["score"])

    def test_report_handles_absent_data(self):
        r = fm.clean_record({"schema_version":"1.0","mode":"live","generated_at":"2026-12-01T10:00:00+00:00"})
        self.assertEqual(r["checks"],[])
        self.assertIsNone(r["health"]["score"])
        self.assertEqual(r["device"]["platform"],"unknown")

    def test_report_redacts_and_embeds_untrusted_text(self):
        raw = copy.deepcopy(BASE)
        raw["checks"][0]["summary"] = '</script><img src=x onerror=alert(1)>'
        raw["checks"][0]["evidence"] = ["password=SUPER-SECRET","8.8.8.8","2001:db8::1","alice@example.com","https://user:secret@host.example/path","90:21:34:45:ab:cd"]
        raw["checks"][0]["stdout"] = "NEVER-COPY"
        report = fm.clean_record(raw)
        html = fm.make_html(report)
        for secret in ("SUPER-SECRET","8.8.8.8","2001:db8::1","alice@example.com","user:secret","90:21:34:45:ab:cd","NEVER-COPY"):
            self.assertNotIn(secret,json.dumps(report))
        self.assertNotIn("</script><img src=x",html)
        self.assertIn(r"\u003c/script\u003e",html.lower())

    def test_output_and_manual_plan(self):
        with tempfile.TemporaryDirectory() as path:
            html = fm.write_report(BASE,path)
            self.assertTrue(html.is_file())
            report=fm.read_report(Path(path)/"report.json")
            plan=make_plan(report)
            self.assertFalse(plan["mutation_allowed"])
            self.assertTrue(plan["requires_explicit_approval"])
            self.assertTrue(all(p["status"]=="pending" and p["rollback"] and p["verify"] for p in plan["proposals"]))

    def test_target_guard(self):
        self.assertEqual(fm.validate_target("example.test"),"example.test")
        for target in ("--help","a;id","https://example.com","127.0.0.0/8","255.255.255.255","224.0.0.1","ff02::1"):
            with self.assertRaises(fm.argparse.ArgumentTypeError):
                fm.validate_target(target)

    def test_remote_detected_without_browser(self):
        with patch.dict(fm.os.environ,{"SSH_TTY":"set","DISPLAY":"present"},clear=True), tempfile.TemporaryDirectory() as path, patch.object(fm.webbrowser,"open") as browser:
            self.assertEqual(fm.remote_state(),"remote")
            fm.write_report(BASE,path,True)
            browser.assert_not_called()

if __name__ == "__main__":
    unittest.main()
