"""One job as a tree: a step span, its outcome, and the agent actions under it.

The JSONL file stays the ledger. This view is for reading. Usage, artifacts,
config snapshots, and process start/end stay collapsed. The reason line is the
first line of ``job.json`` history, which telemetry does not copy.
"""

from datetime import datetime
from typing import Any

from ..util import parse_time

_NOISE: frozenset[str] = frozenset({
    "usage.recorded", "artifact.recorded", "config.snapshot",
    "run.started", "run.ended", "step.transitioned",
})
_JOB: frozenset[str] = frozenset({"job.created", "job.completed"})
_OPENERS: frozenset[str] = frozenset({"step.entered", "step.completed"})
_CHILDREN: frozenset[str] = frozenset({
    "step.dispatched", "agent.started", "agent.completed", "check.completed",
    "review.completed", "human.requested", "human.responded", "error.occurred",
    "step.skipped", "step.interrupted",
})
_TOOL_CAP: int = 20


class _Span:
    """Events that share one entry into a step."""

    def __init__(self, step: str) -> None:
        self.step: str = step
        self.events: list[dict[str, Any]] = []
        self.reason: str | None = None


class Trace:
    """Indented text for one job. Activity runs hang under the matching span."""

    def __init__(
        self,
        job_id: str,
        events: list[dict[str, Any]],
        history: list[dict[str, Any]] | None = None,
        runs: list[dict[str, Any]] | None = None,
    ) -> None:
        self._job_id: str = job_id
        self._events: list[dict[str, Any]] = events
        self._history: list[dict[str, Any]] = list(history or [])
        self._runs: list[dict[str, Any]] = list(runs or [])

    def text(self) -> str:
        """The trace, ending in a newline."""
        job_events: list[dict[str, Any]]
        spans: list[_Span]
        job_events, spans = _group(self._events)
        _attach_reasons(spans, self._history)
        placed: dict[int, list[dict[str, Any]]] = _place_runs(spans, self._runs)
        lines: list[str] = [self._job_id]
        for event in job_events:
            kind: object = event.get("event_type")
            if kind == "job.created":
                lines.append("  " + _created(event))
            elif kind == "job.completed" or kind in _NOISE:
                continue
        process: int = sum(1 for event in job_events if event.get("event_type") in _NOISE)
        if process:
            lines.append(f"  + {process} process events")
        for index, span in enumerate(spans):
            lines.extend(_span_lines(span, placed.get(index, [])))
        for event in job_events:
            if event.get("event_type") == "job.completed":
                lines.append("  " + _completed(event))
        return "\n".join(lines) + "\n"


def _group(events: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[_Span]]:
    """Job-level rows, and one span per step execution, in file order."""
    job_events: list[dict[str, Any]] = []
    spans: list[_Span] = []
    by_exec: dict[str, _Span] = {}
    last_open: dict[str, _Span] = {}
    for event in events:
        if not isinstance(event, dict):
            continue
        kind: object = event.get("event_type")
        if kind in _JOB:
            job_events.append(event)
            continue
        step: object = event.get("step")
        if not isinstance(step, str) or not step:
            job_events.append(event)
            continue
        exec_id: object = event.get("step_execution_id")
        span: _Span | None
        if isinstance(exec_id, str) and exec_id:
            span = by_exec.get(exec_id)
            if span is None:
                span = _Span(step)
                by_exec[exec_id] = span
                spans.append(span)
        elif kind in _OPENERS:
            span = _Span(step)
            spans.append(span)
            last_open[step] = span
        else:
            span = last_open.get(step)
            if span is None:
                span = _Span(step)
                spans.append(span)
                last_open[step] = span
        span.events.append(event)
        if kind == "step.completed":
            last_open.pop(step, None)
    return job_events, spans


def _attach_reasons(spans: list[_Span], history: list[dict[str, Any]]) -> None:
    """Pair each finished span with the history row of the same step, in order."""
    finished: list[_Span] = [
        span for span in spans if any(event.get("event_type") == "step.completed" for event in span.events)
    ]
    cursor: int = 0
    for entry in history:
        if not isinstance(entry, dict):
            continue
        step: object = entry.get("step")
        while cursor < len(finished) and finished[cursor].step != step:
            cursor += 1
        if cursor >= len(finished):
            break
        reason: object = entry.get("reason")
        if isinstance(reason, str) and reason.strip():
            finished[cursor].reason = reason.strip().split("\n", 1)[0][:160]
        cursor += 1


def _place_runs(spans: list[_Span], runs: list[dict[str, Any]]) -> dict[int, list[dict[str, Any]]]:
    """Put each agent run on the span with the same step, round, and attempt."""
    placed: dict[int, list[dict[str, Any]]] = {}
    for run in runs:
        if not isinstance(run, dict):
            continue
        best: int | None = None
        best_score: tuple[int, float] | None = None
        for index, span in enumerate(spans):
            score: tuple[int, float] | None = _fit(span, run)
            if score is None:
                continue
            if best_score is None or score > best_score:
                best = index
                best_score = score
        if best is None:
            continue
        placed.setdefault(best, []).append(run)
    return placed


def _fit(span: _Span, run: dict[str, Any]) -> tuple[int, float] | None:
    if run.get("step") != span.step:
        return None
    span_round: int | None = _number(span, "round")
    span_attempt: int | None = _number(span, "attempt")
    run_round: object = run.get("round")
    run_attempt: object = run.get("attempt")
    round_mismatch: bool = (
        span_round is not None
        and isinstance(run_round, int)
        and not isinstance(run_round, bool)
        and span_round != run_round
    )
    attempt_mismatch: bool = (
        span_attempt is not None
        and isinstance(run_attempt, int)
        and not isinstance(run_attempt, bool)
        and span_attempt != run_attempt
    )
    if round_mismatch or attempt_mismatch:
        return None
    exact: int = int(span_round is not None and span_round == run_round)
    exact += int(span_attempt is not None and span_attempt == run_attempt)
    return exact, _closeness(span, run)


def _span_lines(span: _Span, runs: list[dict[str, Any]]) -> list[str]:
    lines: list[str] = ["  " + _header(span)]
    if span.reason:
        lines.append(f'    "{span.reason}"')
    for event in span.events:
        if event.get("event_type") in _CHILDREN:
            lines.append("    " + _child(event))
    for run in runs:
        lines.extend(_run_lines(run))
    noise: dict[str, int] = {}
    for event in span.events:
        kind: object = event.get("event_type")
        if isinstance(kind, str) and kind in _NOISE:
            noise[kind] = noise.get(kind, 0) + 1
    if noise:
        parts: list[str] = [f"{count} {name}" for name, count in noise.items()]
        lines.append("    + " + ", ".join(parts))
    return lines


def _header(span: _Span) -> str:
    completed: dict[str, Any] | None = _find(span, "step.completed")
    entered: dict[str, Any] | None = _find(span, "step.entered")
    source: dict[str, Any] = completed or entered or (span.events[0] if span.events else {})
    payload: dict[str, Any] = _payload(source)
    bits: list[str] = [span.step]
    round_n: object = source.get("round")
    attempt_n: object = source.get("attempt")
    if isinstance(round_n, int) and not isinstance(round_n, bool):
        bits.append(f"round {round_n}")
    if isinstance(attempt_n, int) and not isinstance(attempt_n, bool) and attempt_n > 1:
        bits.append(f"attempt {attempt_n}")
    outcome: object = payload.get("outcome") if completed is not None else None
    target: object = payload.get("to_step")
    if isinstance(outcome, str):
        bits.append(f"{outcome} -> {target}" if isinstance(target, str) else outcome)
    elif entered is not None:
        bits.append("open")
    duration: object = payload.get("duration_ms")
    if isinstance(duration, int) and not isinstance(duration, bool):
        bits.append(_clock(duration))
    model: object = payload.get("configured_model") or payload.get("tool")
    if isinstance(model, str) and model:
        bits.append(model)
    entered_payload: dict[str, Any] = _payload(entered) if entered is not None else {}
    origin: object = entered_payload.get("from_step")
    if isinstance(origin, str) and origin:
        bits.append(f"from {origin}")
    return "  ".join(bits)


def _child(event: dict[str, Any]) -> str:
    kind: str = str(event.get("event_type") or "event")
    payload: dict[str, Any] = _payload(event)
    bits: list[str] = [kind]
    if kind in {"agent.started", "agent.completed", "check.completed"}:
        label: object = payload.get("name")
        if isinstance(label, str) and label:
            bits.append(label)
    reviewer: object = payload.get("reviewer")
    verdict: object = payload.get("verdict")
    if isinstance(reviewer, str):
        bits.append(reviewer)
    if isinstance(verdict, str):
        bits.append(verdict)
    outcome: object = payload.get("outcome")
    if isinstance(outcome, str) and kind not in {"agent.started"}:
        bits.append(outcome)
    exit_code: object = payload.get("exit_code")
    if kind == "check.completed" and exit_code is not None:
        bits.append(f"exit {exit_code}")
    who: object = payload.get("who_kind")
    if isinstance(who, str):
        bits.append(who)
    code: object = payload.get("code") or payload.get("reason_code")
    if isinstance(code, str):
        bits.append(code)
    if kind == "step.dispatched":
        names: list[str] = _agent_names(payload.get("agents"))
        if names:
            bits.append(", ".join(names))
    if kind == "step.skipped":
        skipped: object = payload.get("skipped_step")
        if isinstance(skipped, str):
            bits.append(skipped)
    return "  ".join(bits)


def _run_lines(run: dict[str, Any]) -> list[str]:
    agent: object = run.get("agent")
    who: str = agent if isinstance(agent, str) and agent else "agent"
    tools: list[str] = _tools(run)
    waiting: bool = run.get("status") == "running" and not tools
    head: str = f"    agent  {who}"
    if waiting:
        head += "  waiting"
    lines: list[str] = [head]
    shown: list[str] = tools[:_TOOL_CAP]
    lines.extend(f"      {line}" for line in shown)
    extra: int = len(tools) - len(shown)
    if extra > 0:
        lines.append(f"      + {extra} more actions")
    return lines


def _tools(run: dict[str, Any]) -> list[str]:
    raw: object = run.get("events")
    if not isinstance(raw, list):
        return []
    lines: list[str] = []
    for event in raw:
        if not isinstance(event, dict) or event.get("kind") == "text":
            continue
        name: object = event.get("name") or event.get("kind") or "tool"
        summary: object = event.get("summary")
        line: str = str(name)
        if isinstance(summary, str) and summary.strip():
            line += "  " + summary.strip().split("\n", 1)[0][:120]
        lines.append(line)
    return lines


def _created(event: dict[str, Any]) -> str:
    payload: dict[str, Any] = _payload(event)
    bits: list[str] = ["job.created"]
    pipeline: object = payload.get("pipeline")
    issue: object = payload.get("issue_ref")
    if isinstance(pipeline, str) and pipeline:
        bits.append(pipeline)
    if isinstance(issue, str) and issue:
        bits.append(issue)
    return "  ".join(bits)


def _completed(event: dict[str, Any]) -> str:
    payload: dict[str, Any] = _payload(event)
    outcome: object = payload.get("outcome")
    if isinstance(outcome, str) and outcome:
        return f"job.completed  {outcome}"
    return "job.completed"


def _find(span: _Span, kind: str) -> dict[str, Any] | None:
    for event in span.events:
        if event.get("event_type") == kind:
            return event
    return None


def _payload(event: dict[str, Any] | None) -> dict[str, Any]:
    if event is None:
        return {}
    raw: object = event.get("payload")
    return raw if isinstance(raw, dict) else {}


def _number(span: _Span, key: str) -> int | None:
    for event in span.events:
        value: object = event.get(key)
        if isinstance(value, int) and not isinstance(value, bool):
            return value
    return None


def _agent_names(raw: object) -> list[str]:
    if not isinstance(raw, list):
        return []
    names: list[str] = []
    for item in raw:
        if isinstance(item, dict) and isinstance(item.get("name"), str):
            names.append(str(item["name"]))
    return names


def _clock(millis: int) -> str:
    seconds: int = max(0, round(millis / 1000))
    if seconds < 60:
        return f"{seconds}s"
    if seconds < 3600:
        return f"{round(seconds / 60)}m"
    text: str = f"{seconds / 3600:.1f}h"
    return text.replace(".0h", "h")


def _closeness(span: _Span, run: dict[str, Any]) -> float:
    started: object = run.get("started_at")
    stamp: str | None = None
    for event in span.events:
        found: object = event.get("timestamp")
        if isinstance(found, str):
            stamp = found
            break
    if not isinstance(started, str) or stamp is None:
        return 0.0
    try:
        left: datetime = parse_time(started)
        right: datetime = parse_time(stamp)
    except (TypeError, ValueError):
        return 0.0
    return -abs((left - right).total_seconds())
