from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class EvalStepScore(BaseModel):
    step_id: str
    step_order: int
    status: str
    passed: bool
    injection_kind: str | None = None
    error_message: str | None = None


class EvalReport(BaseModel):
    replay_id: str | None = None
    trace_id: str | None = None
    variant: str
    step_count: int
    passed: int
    failed: int
    skipped: int
    score: float = Field(ge=0.0, le=1.0)
    first_failed_step_id: str | None = None
    steps: list[EvalStepScore]


class EvalCompareReport(BaseModel):
    control: EvalReport
    treatment: EvalReport
    delta_failed: int
    control_only_failures: list[str]
    treatment_only_failures: list[str]


def _injection_kind(step: dict[str, Any]) -> str | None:
    expected = step.get("expected_result") or {}
    injection = expected.get("injection") or {}
    kind = injection.get("kind")
    return str(kind) if kind else None


def score_replay_steps(
    steps: list[dict[str, Any]],
    *,
    replay_id: str | None = None,
    trace_id: str | None = None,
    variant: str = "control",
) -> EvalReport:
    scored: list[EvalStepScore] = []
    passed = failed = skipped = 0
    first_failed: str | None = None

    ordered = sorted(steps, key=lambda s: int(s.get("step_order") or 0))
    for raw in ordered:
        status = str(raw.get("status") or "pending")
        step_id = str(raw.get("step_id") or "")
        is_pass = status == "passed"
        is_fail = status == "failed"
        is_skip = status == "skipped"
        if is_pass:
            passed += 1
        elif is_fail:
            failed += 1
            if first_failed is None:
                first_failed = step_id
        elif is_skip:
            skipped += 1

        scored.append(
            EvalStepScore(
                step_id=step_id,
                step_order=int(raw.get("step_order") or 0),
                status=status,
                passed=is_pass,
                injection_kind=_injection_kind(raw),
                error_message=raw.get("error_message"),
            )
        )

    total = max(len(scored), 1)
    return EvalReport(
        replay_id=replay_id,
        trace_id=trace_id,
        variant=variant,
        step_count=len(scored),
        passed=passed,
        failed=failed,
        skipped=skipped,
        score=round(passed / total, 4) if scored else 0.0,
        first_failed_step_id=first_failed,
        steps=scored,
    )


def compare_evals(control: EvalReport, treatment: EvalReport) -> EvalCompareReport:
    control_fails = {s.step_id for s in control.steps if not s.passed and s.status == "failed"}
    treatment_fails = {s.step_id for s in treatment.steps if not s.passed and s.status == "failed"}
    return EvalCompareReport(
        control=control,
        treatment=treatment,
        delta_failed=treatment.failed - control.failed,
        control_only_failures=sorted(control_fails - treatment_fails),
        treatment_only_failures=sorted(treatment_fails - control_fails),
    )
