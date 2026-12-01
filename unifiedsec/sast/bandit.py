"""
Programmatic Bandit orchestration.

Bandit remains an optional dependency. This module builds a safe command line,
executes it without a shell, and normalizes JSON output into dataclasses.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
import json
import subprocess
import sys
from typing import Any


SEVERITY_ORDER = {"LOW": 1, "MEDIUM": 2, "HIGH": 3}


@dataclass(frozen=True)
class SASTFinding:
    filename: str
    line_number: int
    severity: str
    confidence: str
    test_id: str
    test_name: str
    issue_text: str
    code: str = ""


@dataclass(frozen=True)
class SASTReport:
    target: str
    metrics: dict[str, Any] = field(default_factory=dict)
    findings: tuple[SASTFinding, ...] = ()

    def blocking_findings(self, minimum_severity: str = "MEDIUM") -> tuple[SASTFinding, ...]:
        threshold = SEVERITY_ORDER.get(minimum_severity.upper(), SEVERITY_ORDER["MEDIUM"])
        return tuple(
            finding
            for finding in self.findings
            if SEVERITY_ORDER.get(finding.severity.upper(), 0) >= threshold
        )

    def passed(self, minimum_severity: str = "MEDIUM") -> bool:
        return not self.blocking_findings(minimum_severity)


def scan_python_path(
    target: str | Path,
    *,
    config_file: str | Path | None = None,
    recursive: bool = True,
    severity_level: str = "low",
    confidence_level: str = "low",
    python_executable: str | None = None,
) -> SASTReport:
    """
    Run Bandit against a Python file or directory and return a structured report.

    Bandit exits with code 1 when findings exist, so both 0 and 1 are valid
    scanner outcomes. Any other exit code is treated as an execution failure.
    """

    target_path = Path(target).expanduser().resolve()
    if not target_path.exists():
        raise FileNotFoundError(f"SAST target does not exist: {target_path}")

    executable = python_executable or sys.executable
    command = [
        executable,
        "-m",
        "bandit",
        "-f",
        "json",
        "-q",
        "--severity-level",
        severity_level,
        "--confidence-level",
        confidence_level,
    ]
    if config_file is not None:
        command.extend(["-c", str(Path(config_file).expanduser().resolve())])
    if recursive and target_path.is_dir():
        command.append("-r")
    command.append(str(target_path))

    completed = subprocess.run(command, capture_output=True, text=True, check=False)
    if completed.returncode not in (0, 1):
        stderr = completed.stderr.strip() or completed.stdout.strip()
        raise RuntimeError(
            "Bandit scan failed. Install the optional extra with "
            "'pip install unifiedsec[sast]' and verify the target path. "
            f"Details: {stderr}"
        )

    payload = json.loads(completed.stdout or "{}")
    findings = tuple(_finding_from_json(item) for item in payload.get("results", ()))
    return SASTReport(
        target=str(target_path),
        metrics=payload.get("metrics", {}),
        findings=findings,
    )


def _finding_from_json(item: dict[str, Any]) -> SASTFinding:
    return SASTFinding(
        filename=str(item.get("filename", "")),
        line_number=int(item.get("line_number", 0) or 0),
        severity=str(item.get("issue_severity", "UNKNOWN")),
        confidence=str(item.get("issue_confidence", "UNKNOWN")),
        test_id=str(item.get("test_id", "")),
        test_name=str(item.get("test_name", "")),
        issue_text=str(item.get("issue_text", "")),
        code=str(item.get("code", "")),
    )
