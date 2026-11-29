"""The job's status comment: a checklist of the pipe's main path, rebuilt on every move.

Pure text. The engine posts it through the tracker and edits it as the job moves.
"""

from typing import Any

from . import graph
from .service.human import STATUS_HEADING


def main_path(steps: dict[str, Any], start: str) -> list[str]:
    """The steps a job passes through when nothing goes wrong: from `start`, each step's first live edge.

    Disabled steps are passed over. It stops at an end state or at a step already on the path.
    """
    path: list[str] = []
    name: str = graph.resolve(steps, start)[0]
    while name not in graph.END_STATES and name not in path:
        path.append(name)
        edges: dict[str, Any] = graph.live_edges(steps[name])
        if not edges:
            break
        name = graph.resolve(steps, next(iter(edges.values()))["to"])[0]
    return path


def when(stamp: str | None) -> str:
    """`2026-11-29T13:03:00Z` as `2026-11-29 13:03 UTC`."""
    return f"{stamp[:10]} {stamp[11:16]} UTC" if stamp and len(stamp) >= 16 else str(stamp or "")


def _doing(name: str, job: dict[str, Any], who_line: str, outcomes: str = "") -> str:
    """What the job is doing at `name`: working, or waiting for a person."""
    waiting: str = f" waiting for {who_line}{outcomes}" if who_line else ""
    return f"**{name}** ⏳{waiting} since {when(job.get('entered_at'))}"


def render(job: dict[str, Any], steps: dict[str, Any], start: str, who_line: str = "") -> str:
    """The status comment's body. `who_line` says who a waiting human step waits for, and is empty otherwise."""
    path: list[str] = main_path(steps, start)
    current: str = job["step"]
    ended: bool = current in graph.END_STATES
    last: dict[str, str] = {entry["step"]: entry["outcome"] for entry in job["history"]}
    if ended:
        pos: int = len(path)
    elif current in path:
        pos = path.index(current)
    else:  # a side step: the checklist stays just past the last main-path step the job left
        left: list[int] = [path.index(entry["step"]) for entry in job["history"] if entry["step"] in path]
        pos = left[-1] + 1 if left else 0

    heading: str = f"{STATUS_HEADING} — {current}" + (f" (round {job['round']})" if job["round"] > 0 else "")
    lines: list[str] = [heading]
    for i, name in enumerate(path):
        if i < pos and name in last:
            lines.append(f"- [x] {name} — {last[name]}")
        elif i == pos and not ended and name == current:
            lines.append(f"- [ ] {_doing(name, job, who_line)}")
        else:
            lines.append(f"- [ ] {name}")
    if ended:
        if job.get("reason"):
            lines += ["", str(job["reason"])]
    elif current not in path:
        outcomes: str = f" ({' or '.join(steps[current].get('on', {}))})" if who_line else ""
        lines += ["", _doing(current, job, who_line, outcomes)]

    tail: list[str] = [f"Job: `{job['id']}`"]
    if job.get("pipeline"):
        tail.append(f"Pipe: `{job['pipeline']}`")
    if job.get("pr_url"):
        tail.append(f"Pull request: {job['pr_url']}")
    return "\n".join(lines + ["", " · ".join(tail)])
