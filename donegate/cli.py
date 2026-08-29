from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

from .ledger import render_result, verify_plan
from .models import load_task
from .ollama import OllamaClient, OllamaError


def _verify(task_path: str, timeout: int) -> int:
    task = load_task(task_path)
    client = OllamaClient()
    print(f"Planning evidence with Ollama model {client.model}...")
    plan = client.plan_evidence(task)
    result = verify_plan(task, plan, timeout=timeout)
    print(render_result(result))
    return 0 if result.verdict == "SHIP" else 2


def _evaluate(tasks_path: str, timeout: int) -> int:
    task_files = sorted(Path(tasks_path).glob("*.json"))
    if not task_files:
        raise ValueError(f"No task JSON files found in {tasks_path}")
    client = OllamaClient()
    rows = []
    for path in task_files:
        task = load_task(path)
        print(f"Evaluating {task.id}...")
        plan = client.plan_evidence(task)
        result = verify_plan(task, plan, timeout=timeout)
        expected = task.expected_verdict or "UNKNOWN"
        rows.append((task.id, expected, result.verdict))
        print(f"  expected={expected} actual={result.verdict}")
    correct = sum(expected == actual for _, expected, actual in rows)
    print(f"\nAccuracy: {correct}/{len(rows)} ({correct / len(rows):.0%})")
    print("\nTask                    Expected          Actual")
    for task_id, expected, actual in rows:
        print(f"{task_id:<23} {expected:<17} {actual}")
    return 0 if correct == len(rows) else 2


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="donegate")
    subparsers = parser.add_subparsers(dest="command", required=True)

    verify = subparsers.add_parser("verify", help="Verify one task using the required Ollama agent")
    verify.add_argument("task", help="Path to a task JSON file")
    verify.add_argument("--timeout", type=int, default=20)

    evaluate = subparsers.add_parser("evaluate", help="Evaluate all task fixtures using the required Ollama agent")
    evaluate.add_argument("tasks", help="Directory containing task JSON files")
    evaluate.add_argument("--timeout", type=int, default=20)

    serve = subparsers.add_parser("serve", help="Start the local DoneGate dashboard")
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", type=int, default=8765)

    args = parser.parse_args(argv)
    try:
        if args.command == "verify":
            raise SystemExit(_verify(args.task, args.timeout))
        if args.command == "evaluate":
            raise SystemExit(_evaluate(args.tasks, args.timeout))
        if args.command == "serve":
            from .server import serve as run_server
            run_server(args.host, args.port)
    except (OllamaError, ValueError, json.JSONDecodeError) as exc:
        print(f"DoneGate failed closed: {exc}", file=sys.stderr)
        raise SystemExit(3) from exc
