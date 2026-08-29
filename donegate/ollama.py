from __future__ import annotations

import json
import os
import re
from typing import Any
from urllib.error import URLError, HTTPError
from urllib.request import Request, urlopen

from .models import TaskSpec


class OllamaError(RuntimeError):
    pass


class OllamaClient:
    def __init__(self, base_url: str | None = None, model: str | None = None, timeout: int = 90):
        self.base_url = (base_url or os.environ.get("OLLAMA_BASE_URL", "")).rstrip("/")
        self.model = model or os.environ.get("OLLAMA_MODEL", "")
        self.api_key = os.environ.get("OLLAMA_API_KEY", "")
        self.timeout = timeout
        if not self.base_url:
            raise OllamaError("OLLAMA_BASE_URL is required")
        if not self.model:
            raise OllamaError("OLLAMA_MODEL is required")

    def health(self, timeout: int = 5) -> bool:
        headers = {}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        request = Request(f"{self.base_url}/api/version", headers=headers, method="GET")
        try:
            with urlopen(request, timeout=timeout) as response:
                return response.status == 200
        except (HTTPError, URLError, TimeoutError, OSError):
            return False

    def plan_evidence(self, task: TaskSpec) -> dict[str, Any]:
        catalog = [
            {"id": item.id, "type": item.type, "description": item.description, "path": item.path, "argv": list(item.argv)}
            for item in task.evidence.values()
        ]
        criteria = [{"id": item.id, "text": item.text} for item in task.criteria]
        prompt = f"""You are the evidence planner for DoneGate.

Read the coding task and map every acceptance criterion to zero or more evidence IDs from the catalog. Return exactly one row for every criterion. Do not invent evidence IDs. Do not claim that a test passed from the ticket or agent summary; the harness will run checks itself. For behavioral criteria, prefer the strongest independent contract check when one exists, and cite every catalog item that directly supports the criterion. If no catalog item can support a criterion, return an empty evidence_ids list.

Return JSON only in this exact shape:
{{"criteria":[{{"criterion_id":"...","evidence_ids":["..."],"rationale":"short"}}]}}

TICKET:
{task.ticket}

ACCEPTANCE CRITERIA:
{json.dumps(criteria, indent=2)}

EVIDENCE CATALOG:
{json.dumps(catalog, indent=2)}
"""
        payload = {
            "model": self.model,
            "stream": False,
            "format": "json",
            "options": {"temperature": 0},
            "messages": [
                {"role": "system", "content": "You produce strict JSON evidence plans."},
                {"role": "user", "content": prompt},
            ],
        }
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        request = Request(
            f"{self.base_url}/api/chat",
            data=json.dumps(payload).encode("utf-8"),
            headers=headers,
            method="POST",
        )
        try:
            with urlopen(request, timeout=self.timeout) as response:
                body = json.loads(response.read().decode("utf-8"))
        except (HTTPError, URLError, TimeoutError, OSError) as exc:
            raise OllamaError(f"Ollama request failed: {exc}") from exc

        content = body.get("message", {}).get("content", "")
        if not content:
            raise OllamaError("Ollama returned no message content")
        return self._parse_json(content)

    @staticmethod
    def _parse_json(content: str) -> dict[str, Any]:
        cleaned = content.strip()
        cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", cleaned, flags=re.IGNORECASE)
        try:
            parsed = json.loads(cleaned)
        except json.JSONDecodeError as exc:
            raise OllamaError(f"Ollama returned invalid JSON: {exc}") from exc
        if not isinstance(parsed, dict) or not isinstance(parsed.get("criteria"), list):
            raise OllamaError("Ollama JSON must contain a criteria list")
        return parsed
