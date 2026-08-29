import json
import unittest
from pathlib import Path
from unittest.mock import patch

from donegate.models import load_task
from donegate.ollama import OllamaClient, OllamaError


ROOT = Path(__file__).resolve().parents[1]


class FakeResponse:
    def __init__(self, payload=None, status=200):
        self.payload = json.dumps(payload).encode("utf-8")
        self.status = status

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        return False

    def read(self):
        return self.payload


class OllamaTests(unittest.TestCase):
    def test_client_requires_endpoint_and_model(self):
        with self.assertRaises(OllamaError):
            OllamaClient()

    @patch("donegate.ollama.urlopen")
    def test_client_parses_strict_json_plan(self, urlopen):
        urlopen.return_value = FakeResponse({
            "message": {
                "content": '{"criteria":[{"criterion_id":"export-module","evidence_ids":["export-module-exists"],"rationale":"file check"}]}'
            }
        })
        task = load_task(ROOT / "fixtures/tasks/01_complete.json")
        plan = OllamaClient("http://ollama.test", "fixture-model").plan_evidence(task)
        self.assertEqual(plan["criteria"][0]["evidence_ids"], ["export-module-exists"])
        request = urlopen.call_args.args[0]
        self.assertTrue(request.full_url.endswith("/api/chat"))

    @patch("donegate.ollama.urlopen")
    def test_health_checks_the_server(self, urlopen):
        urlopen.return_value = FakeResponse({"version": "0.32.14"})
        self.assertTrue(OllamaClient("http://ollama.test", "fixture-model").health())
        request = urlopen.call_args.args[0]
        self.assertTrue(request.full_url.endswith("/api/version"))


if __name__ == "__main__":
    unittest.main()
