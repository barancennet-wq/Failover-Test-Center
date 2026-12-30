import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parent
SCRIPT = ROOT / "failover_assess.py"
EXAMPLE = ROOT / "readiness.synthetic.json"
spec = importlib.util.spec_from_file_location("assessor", SCRIPT)
assessor = importlib.util.module_from_spec(spec)
spec.loader.exec_module(assessor)


class AssessmentTests(unittest.TestCase):
    def setUp(self):
        self.fixture = json.loads(EXAMPLE.read_text())

    def review(self):
        return assessor.assess(self.fixture)

    def cli(self, raw):
        with tempfile.TemporaryDirectory() as directory:
            p = Path(directory) / "fixture.json"
            p.write_bytes(raw)
            proc = subprocess.run([sys.executable, str(SCRIPT), str(p)], capture_output=True, text=True, timeout=5)
        self.assertEqual(proc.stderr, "")
        return proc.returncode, json.loads(proc.stdout)

    def cli_fixture(self):
        return self.cli(json.dumps(self.fixture).encode())

    def change(self, name, **updates):
        self.fixture["checks"][name].update(updates)

    def assertInvalid(self, code):
        with self.assertRaisesRegex(assessor.InvalidFixture, f"^{code}$"):
            self.review()

    def test_cli_ready(self):
        code, result = self.cli_fixture()
        self.assertEqual(code, 0)
        self.assertEqual(result["assessment"], "ready-for-human-review")
        self.assertFalse(result["execution_authorized"])

    def test_deterministic(self):
        self.assertEqual(self.review(), self.review())

    def test_failure_blocks(self):
        self.change("restore_tested", status="fail")
        code, result = self.cli_fixture()
        self.assertEqual((code, result["assessment"]), (1, "blocked"))

    def test_unknown(self):
        self.change("backup_verified", status="unknown", reviewed_at=None, evidence_id=None)
        code, result = self.cli_fixture()
        self.assertEqual((code, result["assessment"]), (3, "unknown"))

    def test_stale_pass(self):
        self.change("rollback_plan_reviewed", reviewed_at="2025-12-01T00:00:00Z")
        self.assertEqual(self.review()["assessment"], "unknown")

    def test_stale_failure_blocks(self):
        self.change("rollback_plan_reviewed", status="fail", reviewed_at="2025-12-01T00:00:00Z")
        self.assertEqual(self.review()["assessment"], "blocked")

    def test_incomplete_failure_priority(self):
        self.change("backup_verified", status="unknown", reviewed_at=None, evidence_id=None)
        self.change("restore_tested", status="fail")
        self.assertEqual(self.review()["assessment"], "blocked")

    def test_future_rejected(self):
        self.change("backup_verified", reviewed_at="2027-01-01T00:00:00Z")
        self.assertInvalid("future-evidence")

    def test_bad_date(self):
        self.fixture["as_of"] = "2026-02-31T12:00:00Z"
        self.assertInvalid("invalid-time")

    def test_no_real_mode(self):
        self.fixture["synthetic"] = False
        self.assertInvalid("synthetic-input-required")

    def test_schema_bool_rejected(self):
        self.fixture["schema_version"] = True
        self.assertInvalid("unsupported-schema")

    def test_arbitrary_scenario_rejected(self):
        self.fixture["scenario_id"] = "not-a-demo-identifier"
        self.assertInvalid("invalid-synthetic-scenario-id")

    def test_arbitrary_evidence_rejected(self):
        self.change("backup_verified", evidence_id="not-a-demo-identifier")
        self.assertInvalid("invalid-synthetic-evidence-id")

    def test_unknown_fields_rejected_without_echo(self):
        self.fixture["unrecognized"] = "SENTINEL-MUST-NOT-BE-ECHOED"
        code, result = self.cli_fixture()
        self.assertEqual(code, 2)
        self.assertNotIn("SENTINEL", json.dumps(result))
        self.assertFalse(result["execution_authorized"])

    def test_missing_check(self):
        del self.fixture["checks"]["redundancy_confirmed"]
        self.assertInvalid("invalid-check-fields")

    def test_duplicate_evidence(self):
        self.change("backup_verified", evidence_id=self.fixture["checks"]["restore_tested"]["evidence_id"])
        self.assertInvalid("duplicate-evidence-id")

    def test_unknown_with_evidence_rejected(self):
        self.change("failover_test_reviewed", status="unknown")
        self.assertInvalid("unknown-must-not-claim-evidence")

    def test_duplicate_json_keys(self):
        code, result = self.cli(b'{"synthetic":true,"synthetic":false}')
        self.assertEqual((code, result["error"]), (2, "duplicate-key"))

    def test_nonfinite_json(self):
        code, result = self.cli(b'{"schema_version":NaN}')
        self.assertEqual((code, result["error"]), (2, "non-finite-number"))

    def test_huge_integer(self):
        code, result = self.cli(b'{"schema_version":' + b"9" * 5000 + b"}")
        self.assertEqual((code, result["error"]), (2, "invalid-number"))

    def test_float(self):
        code, result = self.cli(b'{"schema_version":1.0}')
        self.assertEqual((code, result["error"]), (2, "invalid-number"))

    def test_oversize(self):
        code, result = self.cli(b" " * (assessor.MAX_INPUT_BYTES + 1))
        self.assertEqual((code, result["error"]), (2, "input-too-large"))

    def test_invalid_utf8(self):
        code, result = self.cli(b"\xff")
        self.assertEqual((code, result["error"]), (2, "invalid-json"))

    def test_directory_input(self):
        with tempfile.TemporaryDirectory() as directory:
            proc = subprocess.run([sys.executable, str(SCRIPT), directory], capture_output=True, text=True, timeout=5)
        self.assertEqual(proc.returncode, 2)
        self.assertEqual(json.loads(proc.stdout)["error"], "input-unavailable")
        self.assertEqual(proc.stderr, "")

    @unittest.skipUnless(hasattr(os, "mkfifo"), "FIFO unavailable on this platform")
    def test_fifo_rejected_without_blocking(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "fixture.fifo"
            os.mkfifo(path)
            proc = subprocess.run([sys.executable, str(SCRIPT), str(path)], capture_output=True, text=True, timeout=2)
        self.assertEqual(proc.returncode, 2)
        self.assertEqual(json.loads(proc.stdout)["error"], "input-unavailable")
        self.assertEqual(proc.stderr, "")

    def test_object_shape(self):
        self.fixture = []
        self.assertInvalid("invalid-top-level-fields")

    def test_30_day_boundary(self):
        self.change("rollback_plan_reviewed", reviewed_at="2025-12-21T12:00:00Z")
        self.assertEqual(self.review()["assessment"], "ready-for-human-review")


if __name__ == "__main__":
    unittest.main()
