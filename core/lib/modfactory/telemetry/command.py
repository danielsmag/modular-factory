"""``mfactory telemetry``: status, events, trace, validate, export, and prune."""

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from ..activity import job_activity
from ..store import Store
from ..util import Refused
from .export import Reader
from .settings import settings_from
from .trace import Trace


def run(cfg: Any, args: argparse.Namespace) -> int:
    """Run one telemetry subcommand. Returns the process status."""
    reader: Reader = Reader(Path(cfg.repo) / ".factory", settings_from(cfg))
    what: str | None = args.telemetry_what if isinstance(args.telemetry_what, str) else None
    if what == "status":
        sys.stdout.write(reader.status_text())
        return 0
    if what == "events":
        job_id: str = Store(cfg).find(args.job)
        rows, problems = reader.records(job_id, _optional(args, "event_type"))
        for problem in problems:
            print(f"note: {problem}", file=sys.stderr)
        sys.stdout.write("".join(json.dumps(row, sort_keys=True) + "\n" for row in rows))
        return 0
    if what == "trace":
        traced: str = Store(cfg).find(args.job)
        rows, problems = reader.records(traced, None)
        for problem in problems:
            print(f"note: {problem}", file=sys.stderr)
        job: dict[str, Any] = Store(cfg).open(traced)
        history: list[dict[str, Any]] = _rows(job.get("history"))
        runs: list[dict[str, Any]] = _activity(cfg, job, Store(cfg).path(traced))
        sys.stdout.write(Trace(traced, rows, history, runs).text())
        return 0
    if what == "validate":
        found: list[str] = reader.validate()
        if not found:
            print("telemetry validate: ok")
            return 0
        print(f"telemetry validate: {len(found)} problem(s)")
        for problem in found:
            print(f"  - {problem}")
        return 1
    if what == "export":
        chosen: str | None = Store(cfg).find(args.job) if _optional(args, "job") else None
        text: str = (
            reader.csv_text(chosen, _optional(args, "event_type"))
            if args.format == "csv"
            else reader.jsonl(chosen, _optional(args, "event_type"))
        )
        if _optional(args, "output"):
            Path(str(args.output)).write_text(text)
        else:
            sys.stdout.write(text)
        return 0
    if what == "prune":
        for note in reader.prune(dry_run=bool(args.dry_run)):
            print(note)
        return 0
    raise Refused(f"unknown telemetry command {what!r}")


def _rows(value: object) -> list[dict[str, Any]]:
    if not isinstance(value, list):
        return []
    return [item for item in value if isinstance(item, dict)]


def _activity(cfg: Any, job: dict[str, Any], folder: Path) -> list[dict[str, Any]]:
    """Agent runs for the trace. A bad transcript is a note, not a failed command."""
    try:
        payload: dict[str, Any] = job_activity(cfg, job, folder)
    except (OSError, ValueError, TypeError, KeyError) as err:
        print(f"note: agent activity unreadable ({err})", file=sys.stderr)
        return []
    return _rows(payload.get("runs"))


def _optional(args: argparse.Namespace, name: str) -> str | None:
    value: object = getattr(args, name, None)
    if isinstance(value, str) and value:
        return value
    return None
