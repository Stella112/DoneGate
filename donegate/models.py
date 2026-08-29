from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
import json


@dataclass(frozen=True)
class Criterion:
    id: str
    text: str


@dataclass(frozen=True)
class EvidenceSpec:
    id: str
    type: str
    path: str | None = None
    argv: tuple[str, ...] = ()
    cwd: str = "."
    expected_exit_code: int = 0
    description: str = ""


@dataclass(frozen=True)
class TaskSpec:
    id: str
    ticket: str
    criteria: tuple[Criterion, ...]
    evidence: dict[str, EvidenceSpec]
    workspace: Path
    expected_verdict: str | None = None


@dataclass(frozen=True)
class EvidenceResult:
    evidence_id: str
    status: str
    detail: str
    exit_code: int | None = None
    stdout: str = ""
    stderr: str = ""


@dataclass(frozen=True)
class CriterionResult:
    criterion_id: str
    criterion: str
    status: str
    evidence: tuple[EvidenceResult, ...] = ()
    note: str = ""


@dataclass(frozen=True)
class GateResult:
    task_id: str
    verdict: str
    criteria: tuple[CriterionResult, ...]
    unsupported_claims: tuple[str, ...] = ()

    @property
    def evidence_coverage(self) -> float:
        if not self.criteria:
            return 0.0
        covered = sum(1 for result in self.criteria if result.evidence)
        return covered / len(self.criteria)


def _parse_evidence(raw: dict[str, Any]) -> EvidenceSpec:
    return EvidenceSpec(
        id=raw["id"],
        type=raw["type"],
        path=raw.get("path"),
        argv=tuple(raw.get("argv", ())),
        cwd=raw.get("cwd", "."),
        expected_exit_code=int(raw.get("expected_exit_code", 0)),
        description=raw.get("description", ""),
    )


def load_task(path: str | Path) -> TaskSpec:
    task_path = Path(path).resolve()
    raw = json.loads(task_path.read_text(encoding="utf-8"))
    base = task_path.parent
    workspace = (base / raw["workspace"]).resolve()
    if not workspace.is_dir():
        raise ValueError(f"Workspace does not exist: {workspace}")

    evidence = {_raw["id"]: _parse_evidence(_raw) for _raw in raw["evidence_catalog"]}
    criteria = tuple(Criterion(id=item["id"], text=item["text"]) for item in raw["criteria"])
    return TaskSpec(
        id=raw["id"],
        ticket=raw["ticket"],
        criteria=criteria,
        evidence=evidence,
        workspace=workspace,
        expected_verdict=raw.get("expected_verdict"),
    )
