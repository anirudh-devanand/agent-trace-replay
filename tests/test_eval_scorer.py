from shared.eval.scorer import compare_evals, score_replay_steps
from shared.schemas.replay import ReplayStepOut


def test_score_all_passed():
    report = score_replay_steps(
        [
            {"step_id": "a", "step_order": 1, "status": "passed"},
            {"step_id": "b", "step_order": 2, "status": "passed"},
        ],
        variant="control",
    )
    assert report.passed == 2
    assert report.failed == 0
    assert report.score == 1.0
    assert report.first_failed_step_id is None


def test_score_injected_timeout_fails_first_step():
    report = score_replay_steps(
        [
            {
                "step_id": "span_1",
                "step_order": 1,
                "status": "failed",
                "error_message": "timeout",
                "expected_result": {"injection": {"kind": "timeout"}},
            },
            {"step_id": "span_2", "step_order": 2, "status": "passed"},
        ],
        replay_id="r1",
        variant="inject",
    )
    assert report.failed == 1
    assert report.score == 0.5
    assert report.first_failed_step_id == "span_1"
    assert report.steps[0].injection_kind == "timeout"


def test_compare_control_vs_inject():
    control = score_replay_steps(
        [
            {"step_id": "span_1", "step_order": 1, "status": "passed"},
            {"step_id": "span_2", "step_order": 2, "status": "passed"},
        ],
        variant="control",
    )
    treatment = score_replay_steps(
        [
            {"step_id": "span_1", "step_order": 1, "status": "failed"},
            {"step_id": "span_2", "step_order": 2, "status": "passed"},
        ],
        variant="inject",
    )
    cmp = compare_evals(control, treatment)
    assert cmp.delta_failed == 1
    assert cmp.treatment_only_failures == ["span_1"]
    assert cmp.control_only_failures == []


def test_score_replay_step_out_dump():
    step = ReplayStepOut(
        step_id="span_1",
        step_order=1,
        status="failed",
        expected_result={"injection": {"kind": "http_500"}},
        actual_result=None,
        latency_ms=12,
        attempt_count=1,
        error_message="injected http 500",
    )
    report = score_replay_steps([step.model_dump()], variant="inject")
    assert report.failed == 1
    assert report.steps[0].injection_kind == "http_500"
