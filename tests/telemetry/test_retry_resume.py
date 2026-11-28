"""A real retry stays distinct, and a resumed or crashed job never gets duplicate events.

This is the retry/resume scenario from the Modular Factory Hub plan (rev. 2, section 3).
It runs through the real script with Python standing in for the agents, like the rest of the
suite. It is not a recorded run in a real tool; docs/design.md lists that as untested.
"""

import shutil
from collections import Counter
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from conftest import World
from modfactory.telemetry.storage import read_jsonl


@pytest.fixture
def ticking(monkeypatch: pytest.MonkeyPatch) -> None:
    """Each timestamp the engine takes is one second after the last, as in a real job."""
    clock: list[datetime] = [datetime(2026, 1, 1, tzinfo=UTC)]

    def tick() -> str:
        clock[0] += timedelta(seconds=1)
        return clock[0].strftime("%Y-%m-%dT%H:%M:%SZ")

    monkeypatch.setattr("modfactory.engine.now", tick)


def fail_gate(world: World, job: str) -> None:
    """Build something that fails the checks, and let the gate run."""
    world.next(job)
    world.build(job, files={"FAIL": "x\n"})
    world.done(job)
    world.next(job)


def events(world: World, job: str) -> list[dict[str, object]]:
    rows, problems = read_jsonl(world.dir(job) / "telemetry" / "events.jsonl")
    assert problems == []
    return rows


def assert_no_duplicates(rows: list[dict[str, object]]) -> None:
    for field in ("event_id", "occurrence_key"):
        counts: Counter[object] = Counter(row[field] for row in rows)
        repeated: list[object] = [key for key, n in counts.items() if n > 1]
        assert repeated == [], f"{field} repeated: {repeated}"


def test_a_real_retry_is_a_distinct_step_execution(world: World, ticking: None) -> None:
    job: str = world.start(until="build")
    fail_gate(world, job)
    assert (world.job(job)["step"], world.job(job)["attempt"]) == ("build", 2)

    rows = events(world, job)
    assert_no_duplicates(rows)
    builds = [row for row in rows if row["event_type"] == "step.entered" and row["step"] == "build"]
    assert [row["attempt"] for row in builds] == [1, 2]
    assert len({row["step_execution_id"] for row in builds}) == 2
    assert any(row["event_type"] == "error.occurred" for row in rows)


def test_a_retry_within_one_second_is_still_distinct(world: World) -> None:
    """No clock patch: the whole retry happens inside one second, so only `entry_seq` tells the entries apart."""
    job: str = world.start(until="build")
    fail_gate(world, job)
    rows = events(world, job)
    assert_no_duplicates(rows)
    builds = [r for r in rows if r["event_type"] == "step.entered" and r["step"] == "build"]
    assert [row["attempt"] for row in builds] == [1, 2]
    assert len({row["step_execution_id"] for row in builds}) == 2


def test_a_job_from_before_entry_seq_keeps_its_time_only_identity(world: World, ticking: None) -> None:
    job: str = world.start(until="build")
    data = world.job(job)
    data.pop("entry_seq", None)
    for entry in data["history"]:
        entry.pop("entered_seq", None)
    world.factory().store.save(data)
    shutil.rmtree(world.dir(job) / "telemetry")

    world._factory = None
    world.next(job)  # rebuilds from history, as it would for a job that was in flight at upgrade
    keys = [str(row["occurrence_key"]) for row in events(world, job) if row["event_type"] == "step.entered"]
    assert keys and not any("#" in key for key in keys)


def test_a_fresh_process_repeating_a_command_adds_no_duplicates(world: World, ticking: None) -> None:
    job: str = world.start(until="build")
    fail_gate(world, job)
    before = events(world, job)

    world._factory = None  # a new process: no in-memory state survives
    world.next(job)
    world._factory = None
    world.next(job)

    after = events(world, job)
    assert_no_duplicates(after)
    kept = {row["event_id"] for row in before}
    assert kept <= {row["event_id"] for row in after}, "earlier events were lost"
    # A new process is a new run and re-dispatches the pending step. Nothing about the
    # step's history (entered, completed, transitioned, usage, artifacts) is recorded again.
    new = [row for row in after if row["event_id"] not in kept]
    assert {row["event_type"] for row in new} <= {"run.started", "run.ended", "step.dispatched"}


def test_events_lost_after_job_json_was_saved_are_rebuilt_once(world: World, ticking: None) -> None:
    job: str = world.start(until="build")
    fail_gate(world, job)
    path: Path = world.dir(job) / "telemetry" / "events.jsonl"
    manifest: Path = path.with_name("manifest.json")
    full = events(world, job)
    assert len(full) > 4

    # The process died after job.json was saved and before the JSONL append:
    # drop the tail of the log and the manifest that says those transitions were written.
    lines: list[str] = path.read_text().splitlines()
    path.write_text("\n".join(lines[: len(lines) // 2]) + "\n" + lines[-1][: len(lines[-1]) // 2])
    manifest.unlink()

    world._factory = None
    world.next(job)  # the next command repairs the tail and rebuilds from history

    rebuilt = events(world, job)
    assert_no_duplicates(rebuilt)
    types: set[object] = {row["event_type"] for row in rebuilt}
    assert {"job.created", "step.entered"} <= types
    # The job itself is unchanged by telemetry repair.
    assert (world.job(job)["step"], world.job(job)["attempt"]) == ("build", 2)

    # Running again records only the new process's own run and dispatch events.
    known = {row["event_id"] for row in rebuilt}
    world._factory = None
    world.next(job)
    again = events(world, job)
    assert_no_duplicates(again)
    new = [row for row in again if row["event_id"] not in known]
    assert {row["event_type"] for row in new} <= {"run.started", "run.ended", "step.dispatched"}
