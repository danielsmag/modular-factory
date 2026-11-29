"""Who owns what the factory creates: `[issues]` and `[pr]` labels, assignees and reviewers.

Setting them is best effort. A label, assignee or reviewer that cannot be set is a warning, never a failure.
"""

import sys
from collections.abc import Callable, Iterable
from typing import Any

from ..config import people_for
from ..util import Refused

ME = "@me"


def issue_labels(cfg: Any, kind: str) -> list[str]:
    """`[issues].labels` for one tracker: a plain list is the same on every tracker."""
    value: object = cfg["issues"].get("labels", [])
    return people_for(value, kind) if isinstance(value, dict) else [str(name) for name in value or []]


def issue_assignees(cfg: Any, kind: str) -> list[str]:
    """`[issues].assignees` for one tracker: logins on GitHub, account ids on Jira, or "@me"."""
    return people_for(cfg["issues"].get("assignees", []), kind)


def pr_owners(cfg: Any) -> tuple[list[str], list[str], list[str]]:
    """`[pr]`: (labels, assignees, reviewers)."""
    table: dict[str, Any] = cfg["pr"]
    return ([str(x) for x in table.get("labels", [])], [str(x) for x in table.get("assignees", [])],
            [str(x) for x in table.get("reviewers", [])])


def merged(*lists: Iterable[str]) -> list[str]:
    """The lists one after another, each name once, in the order first seen."""
    return list(dict.fromkeys(name for names in lists for name in names))


def resolve_me(names: list[str], operator: Callable[[], str]) -> tuple[list[str], list[str]]:
    """`names` with "@me" replaced by the operator. Unknown operator: "@me" is dropped and a warning says why."""
    if ME not in names:
        return names, []
    try:
        me: str = operator()
    except Refused as e:
        return [name for name in names if name != ME], [f"could not tell who the operator is: {e}"]
    return merged(me if name == ME else name for name in names), []


def warn(warnings: list[str]) -> None:
    """Say what could not be set, on stderr, so standard output keeps only what a caller reads."""
    for line in warnings:
        print(f"warn  {line}", file=sys.stderr, flush=True)
