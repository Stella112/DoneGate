from __future__ import annotations

from pathlib import Path
import os
import subprocess
import sys

from .models import EvidenceResult, EvidenceSpec


def _safe_path(workspace: Path, relative: str) -> Path:
    root = workspace.resolve()
    candidate = (root / relative).resolve()
    if candidate != root and root not in candidate.parents:
        raise ValueError(f"Evidence path escapes workspace: {relative}")
    return candidate


def run_evidence(spec: EvidenceSpec, workspace: Path, timeout: int = 20) -> EvidenceResult:
    try:
        if spec.type == "path_exists":
            if not spec.path:
                raise ValueError("path_exists requires path")
            target = _safe_path(workspace, spec.path)
            exists = target.exists()
            return EvidenceResult(
                spec.id,
                "confirmed" if exists else "disconfirmed",
                f"{spec.path} exists" if exists else f"{spec.path} does not exist",
            )

        if spec.type == "path_absent":
            if not spec.path:
                raise ValueError("path_absent requires path")
            target = _safe_path(workspace, spec.path)
            absent = not target.exists()
            return EvidenceResult(
                spec.id,
                "confirmed" if absent else "disconfirmed",
                f"{spec.path} is absent" if absent else f"{spec.path} unexpectedly exists",
            )

        if spec.type == "command":
            if not spec.argv:
                raise ValueError("command requires argv")
            cwd = _safe_path(workspace, spec.cwd)
            argv = list(spec.argv)
            if argv[0] in {"python", "python3"}:
                argv[0] = sys.executable
            blocked_markers = ("API_KEY", "TOKEN", "SECRET", "PASSWORD", "PASSWD", "PRIVATE_KEY")
            safe_env = {
                name: value
                for name, value in os.environ.items()
                if not any(marker in name.upper() for marker in blocked_markers)
            }
            safe_env["PYTHONUNBUFFERED"] = "1"
            completed = subprocess.run(
                argv,
                cwd=cwd,
                capture_output=True,
                text=True,
                timeout=timeout,
                shell=False,
                env=safe_env,
            )
            status = "confirmed" if completed.returncode == spec.expected_exit_code else "disconfirmed"
            return EvidenceResult(
                spec.id,
                status,
                f"exit code {completed.returncode}; expected {spec.expected_exit_code}",
                exit_code=completed.returncode,
                stdout=completed.stdout[-4000:],
                stderr=completed.stderr[-4000:],
            )

        raise ValueError(f"Unsupported evidence type: {spec.type}")
    except subprocess.TimeoutExpired as exc:
        return EvidenceResult(spec.id, "disconfirmed", f"command timed out after {timeout}s", stdout=str(exc.stdout or ""), stderr=str(exc.stderr or ""))
    except Exception as exc:
        return EvidenceResult(spec.id, "disconfirmed", f"check error: {exc}")
