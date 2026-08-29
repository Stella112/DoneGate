from __future__ import annotations

from datetime import datetime, timezone
import json
import os
from pathlib import Path
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from .ledger import verify_plan
from .models import GateResult, load_task
from .ollama import OllamaClient, OllamaError


ROOT = Path(__file__).resolve().parents[1]
TASKS_DIR = ROOT / "fixtures" / "tasks"
STATIC_DIR = Path(__file__).resolve().parent / "static"
HISTORY: list[dict[str, str]] = []


def _task_files() -> list[Path]:
    return sorted(TASKS_DIR.glob("*.json"))


def _safe_display_url(value: str) -> str:
    if not value:
        return ""
    parsed = urlparse(value)
    if parsed.hostname:
        host = parsed.hostname
        if parsed.port:
            host = f"{host}:{parsed.port}"
        return f"{parsed.scheme or 'http'}://{host}"
    return "configured"


def _task_by_id(task_id: str):
    for path in _task_files():
        task = load_task(path)
        if task.id == task_id:
            return task
    raise KeyError(task_id)


def _result_json(result: GateResult) -> dict:
    return {
        "task_id": result.task_id,
        "verdict": result.verdict,
        "evidence_coverage": result.evidence_coverage,
        "unsupported_claims": list(result.unsupported_claims),
        "criteria": [
            {
                "id": item.criterion_id,
                "text": item.criterion,
                "status": item.status,
                "note": item.note,
                "evidence": [
                    {
                        "id": evidence.evidence_id,
                        "status": evidence.status,
                        "detail": evidence.detail,
                        "exit_code": evidence.exit_code,
                        "stdout": evidence.stdout,
                        "stderr": evidence.stderr,
                    }
                    for evidence in item.evidence
                ],
            }
            for item in result.criteria
        ],
    }


def _task_json(task) -> dict:
    return {
        "id": task.id,
        "ticket": task.ticket,
        "criteria": [{"id": item.id, "text": item.text} for item in task.criteria],
        "evidence": [
            {"id": item.id, "type": item.type, "description": item.description}
            for item in task.evidence.values()
        ],
    }


class Handler(BaseHTTPRequestHandler):
    server_version = "DoneGate/0.1"

    def log_message(self, format, *args):
        print(f"{self.address_string()} - {format % args}")

    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path == "/":
            return self._file_response(STATIC_DIR / "index.html", "text/html; charset=utf-8")
        if parsed.path.startswith("/static/"):
            relative = parsed.path.removeprefix("/static/")
            candidate = (STATIC_DIR / relative).resolve()
            if STATIC_DIR.resolve() not in candidate.parents:
                return self._json({"error": "Not found"}, HTTPStatus.NOT_FOUND)
            content_type = "text/css; charset=utf-8" if candidate.suffix == ".css" else "text/javascript; charset=utf-8"
            return self._file_response(candidate, content_type)
        if parsed.path == "/api/config":
            client_url = os.environ.get("OLLAMA_BASE_URL", "")
            model = os.environ.get("OLLAMA_MODEL", "")
            configured = bool(client_url and model)
            reachable = False
            if configured:
                try:
                    reachable = OllamaClient().health()
                except OllamaError:
                    reachable = False
            return self._json({"ollama_configured": configured, "ollama_reachable": reachable, "model": model, "base_url": _safe_display_url(client_url)})
        if parsed.path == "/api/tasks":
            tasks = []
            for path in _task_files():
                task = load_task(path)
                tasks.append({"id": task.id, "title": task.ticket.split(".")[0], "criteria_count": len(task.criteria)})
            return self._json({"tasks": tasks, "history": HISTORY})
        if parsed.path == "/api/task":
            task_id = parse_qs(parsed.query).get("id", [""])[0]
            try:
                return self._json(_task_json(_task_by_id(task_id)))
            except KeyError:
                return self._json({"error": "Task not found"}, HTTPStatus.NOT_FOUND)
        return self._json({"error": "Not found"}, HTTPStatus.NOT_FOUND)

    def do_POST(self):
        if urlparse(self.path).path != "/api/verify":
            return self._json({"error": "Not found"}, HTTPStatus.NOT_FOUND)
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if size <= 0 or size > 100_000:
                return self._json({"error": "Request body must be between 1 and 100000 bytes"}, HTTPStatus.BAD_REQUEST)
            try:
                payload = json.loads(self.rfile.read(size))
            except json.JSONDecodeError:
                return self._json({"error": "Request body must be valid JSON"}, HTTPStatus.BAD_REQUEST)
            if not isinstance(payload, dict) or not isinstance(payload.get("task_id"), str) or not payload["task_id"].strip():
                return self._json({"error": "task_id is required"}, HTTPStatus.BAD_REQUEST)
            try:
                task = _task_by_id(payload["task_id"])
            except KeyError:
                return self._json({"error": "Task not found"}, HTTPStatus.NOT_FOUND)
            client = OllamaClient()
            plan = client.plan_evidence(task)
            result = verify_plan(task, plan)
            response = _result_json(result)
            HISTORY.insert(0, {"task_id": task.id, "verdict": result.verdict, "time": datetime.now(timezone.utc).strftime("%H:%M:%S UTC")})
            del HISTORY[10:]
            return self._json(response)
        except (OllamaError, ValueError) as exc:
            return self._json({"error": f"DoneGate failed closed: {exc}"}, HTTPStatus.BAD_GATEWAY)

    def _file_response(self, path: Path, content_type: str):
        try:
            data = path.read_bytes()
        except FileNotFoundError:
            return self._json({"error": "Not found"}, HTTPStatus.NOT_FOUND)
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _json(self, payload: dict, status: HTTPStatus = HTTPStatus.OK):
        data = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


def serve(host: str = "127.0.0.1", port: int = 8765):
    httpd = ThreadingHTTPServer((host, port), Handler)
    print(f"DoneGate running at http://{host}:{port}")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping DoneGate")
    finally:
        httpd.server_close()
