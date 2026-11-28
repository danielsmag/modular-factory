"""The trace is a tree. The ledger stays flat."""

from modfactory.telemetry.trace import Trace


def _event(kind: str, step: str | None, **payload: object) -> dict[str, object]:
    body: dict[str, object] = {
        "event_type": kind,
        "step": step,
        "timestamp": "2026-01-01T00:00:00Z",
        "payload": payload,
    }
    return body


def test_trace_groups_a_step_and_hides_the_ledger() -> None:
    entered: dict[str, object] = _event("step.entered", "build", pipeline="default", from_step="spec")
    entered["step_execution_id"] = "span-1"
    entered["round"] = 2
    entered["attempt"] = 1
    completed: dict[str, object] = _event(
        "step.completed", "build", outcome="FAIL", to_step="build", duration_ms=125000,
    )
    completed["step_execution_id"] = "span-1"
    completed["round"] = 2
    completed["attempt"] = 1
    usage: dict[str, object] = _event("usage.recorded", "build", cost_kind="estimated")
    usage["step_execution_id"] = "span-1"
    events: list[dict[str, object]] = [
        _event("job.created", None, pipeline="default", issue_ref="#4"),
        _event("run.started", None),
        entered,
        completed,
        usage,
        _event("job.completed", "done", outcome="failed"),
    ]
    history: list[dict[str, object]] = [{
        "step": "build", "outcome": "FAIL", "to": "build", "reason": "tests failed on vat rounding\nmore",
    }]
    runs: list[dict[str, object]] = [{
        "agent": "mfactory-build", "step": "build", "round": 2, "attempt": 1, "status": "done",
        "events": [{"kind": "tool", "name": "read", "summary": "src/vat.py"}],
    }]
    text: str = Trace("004-vat", events, history, runs).text()
    assert text.splitlines() == [
        "004-vat",
        "  job.created  default  #4",
        "  + 1 process events",
        "  build  round 2  FAIL -> build  2m  from spec",
        '    "tests failed on vat rounding"',
        "    agent  mfactory-build",
        "      read  src/vat.py",
        "    + 1 usage.recorded",
        "  job.completed  failed",
    ]


def test_trace_keeps_two_visits_of_the_same_step_apart() -> None:
    first: dict[str, object] = _event("step.completed", "build", outcome="FAIL", to_step="build")
    second: dict[str, object] = _event("step.completed", "build", outcome="READY", to_step="gate")
    text: str = Trace("004", [first, second], [], []).text()
    lines: list[str] = text.splitlines()
    assert lines[1] == "  build  FAIL -> build"
    assert lines[2] == "  build  READY -> gate"


def test_trace_marks_an_open_step_and_a_waiting_agent() -> None:
    entered: dict[str, object] = _event("step.entered", "intake", pipeline="default")
    runs: list[dict[str, object]] = [{
        "agent": "mfactory-intake", "step": "intake", "round": 1, "attempt": 1,
        "status": "running", "events": [],
    }]
    text: str = Trace("001", [entered], [], runs).text()
    assert "  intake  open" in text
    assert "    agent  mfactory-intake  waiting" in text
