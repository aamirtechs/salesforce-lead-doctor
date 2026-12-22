import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import salesforce_lead_doctor as doctor


class DiffTests(unittest.TestCase):
    def test_added_removed_changed_and_unchanged(self):
        old = [
            {"lead_id": "1", "owner": "A", "status": "New"},
            {"lead_id": "2", "status": "New"},
            {"lead_id": "3", "is_converted": "false"},
        ]
        new = [
            {"lead_id": "1", "owner": "B", "status": "Working"},
            {"lead_id": "3", "is_converted": "0"},
            {"lead_id": "4"},
        ]
        result = doctor.diff_leads(old, new)
        self.assertEqual(result["added"], ["4"])
        self.assertEqual(result["removed"], ["2"])
        self.assertEqual(result["changed"], [{
            "lead": "1",
            "fields": {
                "owner": {"old": "A", "new": "B"},
                "status": {"old": "New", "new": "Working"},
            },
        }])

    def test_email_fallback_and_distinct_ids(self):
        old = [{"email": " A@example.com ", "rating": "Warm"},
               {"lead_id": "1", "email": "b@example.com"}]
        new = [{"lead_id": "2", "email": "a@EXAMPLE.com",
                "rating": "Hot"},
               {"lead_id": "3", "email": "b@example.com"}]
        result = doctor.diff_leads(old, new)
        self.assertEqual(result["added"], ["3"])
        self.assertEqual(result["removed"], ["1"])
        self.assertEqual(result["changed"][0]["fields"]["rating"],
                         {"old": "Warm", "new": "Hot"})

    def test_ambiguous_and_missing_identities_fail(self):
        for old, new in [
            ([{"lead_id": "1"}, {"lead_id": "1"}], []),
            ([{"email": "a"}, {"email": "a"}], [{"email": "a"}]),
            ([{"email": ""}], []),
        ]:
            with self.subTest(old=old), self.assertRaises(doctor.UsageError):
                doctor.diff_leads(old, new)

    def test_cli_reports_and_unchanged_default(self):
        with tempfile.TemporaryDirectory() as directory:
            old = Path(directory) / "old.csv"
            new = Path(directory) / "new.csv"
            old.write_text("Id,Status,OwnerId\n1,New,A\n",
                           encoding="utf-8")
            new.write_text("Id,Status,OwnerId\n1,Working,B\n2,New,C\n",
                           encoding="utf-8")

            def run(args):
                out, err = io.StringIO(), io.StringIO()
                with redirect_stdout(out), redirect_stderr(err):
                    code = doctor.main(args)
                return code, out.getvalue(), err.getvalue()

            _, baseline, _ = run([str(new), "--json"])
            self.assertNotIn("diff", json.loads(baseline))
            _, output, _ = run([str(new), "--json", "--diff", str(old)])
            payload = json.loads(output)
            self.assertEqual(payload["diff"]["added"], ["2"])
            self.assertEqual(payload["diff"]["changed"][0]["fields"]
                             ["status"], {"old": "New", "new": "Working"})
            del payload["diff"]
            self.assertEqual(payload, json.loads(baseline))
            _, output, _ = run([str(new), "--diff", str(old)])
            self.assertIn("Changes since previous export:", output)
            code, _, error = run([str(new), "--diff", str(old) + ".missing"])
            self.assertEqual(code, 2)
            self.assertIn("cannot read", error)


if __name__ == "__main__":
    unittest.main()
