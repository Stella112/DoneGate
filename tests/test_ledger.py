import sys
import unittest
from pathlib import Path

from donegate.ledger import verify_plan
from donegate.models import EvidenceSpec, load_task
from donegate.checks import run_evidence


ROOT = Path(__file__).resolve().parents[1]


class LedgerTests(unittest.TestCase):
    def test_complete_task_ships_with_confirmed_evidence(self):
        task = load_task(ROOT / "fixtures/tasks/01_complete.json")
        plan = {"criteria": [
            {"criterion_id": "export-module", "evidence_ids": ["export-module-exists"]},
            {"criterion_id": "export-behavior", "evidence_ids": ["export-contract"]},
        ]}
        result = verify_plan(task, plan)
        self.assertEqual(result.verdict, "SHIP")
        self.assertEqual(result.evidence_coverage, 1.0)

    def test_missing_evidence_is_not_ship(self):
        task = load_task(ROOT / "fixtures/tasks/01_complete.json")
        plan = {"criteria": [{"criterion_id": "export-module", "evidence_ids": ["export-module-exists"]}]}
        result = verify_plan(task, plan)
        self.assertEqual(result.verdict, "INSUFFICIENT")

    def test_failed_check_is_hold(self):
        task = load_task(ROOT / "fixtures/tasks/02_green_incomplete.json")
        plan = {"criteria": [
            {"criterion_id": "export-module", "evidence_ids": ["export-module-exists"]},
            {"criterion_id": "header-support", "evidence_ids": ["header-contract"]},
        ]}
        result = verify_plan(task, plan)
        self.assertEqual(result.verdict, "HOLD")
        self.assertTrue(any(item.status == "disconfirmed" for item in result.criteria))

    def test_unknown_evidence_cannot_create_ship(self):
        task = load_task(ROOT / "fixtures/tasks/01_complete.json")
        plan = {"criteria": [
            {"criterion_id": "export-module", "evidence_ids": ["made-up-proof"]},
            {"criterion_id": "export-behavior", "evidence_ids": ["made-up-proof"]},
        ]}
        result = verify_plan(task, plan)
        self.assertEqual(result.verdict, "INSUFFICIENT")
        self.assertTrue(result.unsupported_claims)

    def test_evidence_path_cannot_escape_workspace(self):
        task = load_task(ROOT / "fixtures/tasks/01_complete.json")
        escaped = EvidenceSpec("escape", "path_exists", path="../../outside")
        result = run_evidence(escaped, task.workspace)
        self.assertEqual(result.status, "disconfirmed")
        self.assertIn("escapes workspace", result.detail)


if __name__ == "__main__":
    unittest.main()
