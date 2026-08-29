from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import Any

from .checks import run_evidence
from .models import CriterionResult, EvidenceResult, GateResult, TaskSpec


def _normalize_plan(plan: Mapping[str, Any]) -> tuple[dict[str, list[str]], tuple[str, ...]]:
    mapping: dict[str, list[str]] = {}
    unsupported: list[str] = []
    for item in plan.get("criteria", []):
        if not isinstance(item, dict) or not isinstance(item.get("criterion_id"), str):
            unsupported.append("malformed criterion claim")
            continue
        criterion_id = item["criterion_id"]
        evidence_ids = item.get("evidence_ids", [])
        if not isinstance(evidence_ids, list):
            unsupported.append(f"{criterion_id}: evidence_ids is not a list")
            continue
        mapping[criterion_id] = [value for value in evidence_ids if isinstance(value, str)]
    return mapping, tuple(unsupported)


def verify_plan(task: TaskSpec, plan: Mapping[str, Any], timeout: int = 20) -> GateResult:
    mapping, unsupported = _normalize_plan(plan)
    cache: dict[str, EvidenceResult] = {}
    results: list[CriterionResult] = []

    for criterion in task.criteria:
        claimed_ids = mapping.get(criterion.id, [])
        evidence_results: list[EvidenceResult] = []
        invalid_ids: list[str] = []
        for evidence_id in claimed_ids:
            spec = task.evidence.get(evidence_id)
            if not spec:
                invalid_ids.append(evidence_id)
                continue
            if evidence_id not in cache:
                cache[evidence_id] = run_evidence(spec, task.workspace, timeout=timeout)
            evidence_results.append(cache[evidence_id])

        if invalid_ids:
            unsupported += (f"{criterion.id}: unknown evidence {', '.join(invalid_ids)}",)

        if not evidence_results:
            results.append(CriterionResult(criterion.id, criterion.text, "absent", note="No independently runnable evidence was attached."))
        elif any(item.status == "disconfirmed" for item in evidence_results):
            results.append(CriterionResult(criterion.id, criterion.text, "disconfirmed", tuple(evidence_results)))
        else:
            results.append(CriterionResult(criterion.id, criterion.text, "confirmed", tuple(evidence_results)))

    statuses = {item.status for item in results}
    if "disconfirmed" in statuses:
        verdict = "HOLD"
    elif "absent" in statuses:
        verdict = "INSUFFICIENT"
    else:
        verdict = "SHIP"
    return GateResult(task.id, verdict, tuple(results), tuple(unsupported))


def render_result(result: GateResult) -> str:
    lines = [f"{result.verdict}  {result.task_id}", ""]
    for criterion in result.criteria:
        lines.append(f"[{criterion.status.upper()}] {criterion.criterion_id}: {criterion.criterion}")
        if criterion.note:
            lines.append(f"  {criterion.note}")
        for evidence in criterion.evidence:
            lines.append(f"  - {evidence.evidence_id}: {evidence.status} ({evidence.detail})")
            if evidence.stdout.strip():
                lines.append(f"    stdout: {evidence.stdout.strip()[:500]}")
            if evidence.stderr.strip():
                lines.append(f"    stderr: {evidence.stderr.strip()[:500]}")
    if result.unsupported_claims:
        lines.append("")
        lines.append("Unsupported claims:")
        lines.extend(f"  - {item}" for item in result.unsupported_claims)
    lines.append("")
    lines.append(f"Evidence coverage: {result.evidence_coverage:.0%}")
    return "\n".join(lines)
