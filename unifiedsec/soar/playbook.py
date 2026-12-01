"""
Minimal SOAR playbook runner.

The runner is intentionally conservative: dry-run is enabled by default and
individual steps can require explicit approval before their handler executes.
"""
from __future__ import annotations

from collections.abc import Callable, Mapping, MutableMapping
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any


ActionHandler = Callable[[Mapping[str, Any], MutableMapping[str, Any]], Mapping[str, Any] | None]


@dataclass(frozen=True)
class PlaybookStep:
    name: str
    action: str
    parameters: Mapping[str, Any] = field(default_factory=dict)
    requires_approval: bool = False


@dataclass(frozen=True)
class ExecutionResult:
    step: str
    action: str
    status: str
    output: Mapping[str, Any] = field(default_factory=dict)
    reason: str = ""


class PlaybookRunner:
    """Register action handlers and execute playbook steps with audit records."""

    def __init__(self, *, dry_run: bool = True):
        self.dry_run = dry_run
        self._registry: dict[str, ActionHandler] = {}
        self.audit_log: list[dict[str, Any]] = []

    def register(self, action: str, handler: ActionHandler) -> None:
        if not action:
            raise ValueError("Action name cannot be empty")
        self._registry[action] = handler

    def run(
        self,
        steps: list[PlaybookStep],
        *,
        context: MutableMapping[str, Any] | None = None,
        approved_steps: set[str] | None = None,
        dry_run: bool | None = None,
    ) -> list[ExecutionResult]:
        execution_context = context if context is not None else {}
        approvals = approved_steps or set()
        effective_dry_run = self.dry_run if dry_run is None else dry_run
        results: list[ExecutionResult] = []

        for step in steps:
            result = self._run_step(step, execution_context, approvals, effective_dry_run)
            results.append(result)
            self._audit(step, result)

        return results

    def _run_step(
        self,
        step: PlaybookStep,
        context: MutableMapping[str, Any],
        approvals: set[str],
        dry_run: bool,
    ) -> ExecutionResult:
        if step.action not in self._registry:
            return ExecutionResult(
                step=step.name,
                action=step.action,
                status="failed",
                reason="unregistered-action",
            )

        if dry_run:
            return ExecutionResult(
                step=step.name,
                action=step.action,
                status="skipped",
                reason="dry-run",
            )

        if step.requires_approval and step.name not in approvals and step.action not in approvals:
            return ExecutionResult(
                step=step.name,
                action=step.action,
                status="skipped",
                reason="approval-required",
            )

        try:
            output = self._registry[step.action](step.parameters, context) or {}
        except Exception as exc:  # pragma: no cover - caller needs failure detail
            return ExecutionResult(
                step=step.name,
                action=step.action,
                status="failed",
                reason=f"{type(exc).__name__}: {exc}",
            )

        return ExecutionResult(
            step=step.name,
            action=step.action,
            status="completed",
            output=output,
        )

    def _audit(self, step: PlaybookStep, result: ExecutionResult) -> None:
        self.audit_log.append(
            {
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "step": step.name,
                "action": step.action,
                "status": result.status,
                "reason": result.reason,
                "parameters": _redact_mapping(step.parameters),
                "output": _redact_mapping(result.output),
            }
        )


def _redact_mapping(values: Mapping[str, Any]) -> dict[str, Any]:
    redacted: dict[str, Any] = {}
    for key, value in values.items():
        lowered = str(key).lower()
        if any(marker in lowered for marker in ("password", "secret", "token", "key")):
            redacted[str(key)] = "***"
        elif isinstance(value, Mapping):
            redacted[str(key)] = _redact_mapping(value)
        else:
            redacted[str(key)] = value
    return redacted
