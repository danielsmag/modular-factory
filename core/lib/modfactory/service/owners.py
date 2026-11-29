"""Who owns what the factory creates: `[issues]` and `[pr]` labels, assignees and reviewers.

Setting them is best effort. A label, assignee or reviewer that cannot be set is a warning, never a failure.
"""

import json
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


# -- doctor: every finding is a warning, since setting owners is best effort

WRITERS = {"admin", "maintain", "write"}


def _api_ok(gh: Any, path: str) -> bool:
    try:
        return gh.call("api", path, check=False).returncode == 0
    except Refused:
        return False


def _permission(gh: Any, login: str) -> str | None:
    try:
        res = gh.call("api", f"repos/{{owner}}/{{repo}}/collaborators/{login}/permission", check=False)
        found: object = json.loads(res.stdout) if res.returncode == 0 else None
    except (Refused, ValueError):
        return None
    if not isinstance(found, dict):
        return None
    # `permission` folds triage into read and maintain into write; `role_name` keeps them.
    level: object = found.get("role_name") or found.get("permission")
    return level if isinstance(level, str) else None


def check_github(gh: Any, section: str, labels: list[str], assignees: list[str], reviewers: list[str],
                 have: set[str] | None, operator: Callable[[], str], ok, warn) -> None:
    """Warn about `section`'s labels, assignees and reviewers that the factory could not set on GitHub."""
    if not (labels or assignees or reviewers):
        return
    problems: int = 0
    missing: list[str] = [name for name in labels if have is not None and name not in have]
    if missing:
        problems += 1
        warn(f"{section}.labels don't exist yet and will be created on first use: {', '.join(missing)}")
    people, why = resolve_me(assignees, operator)
    for line in why:
        problems += 1
        warn(f"{section}.assignees: {line}")
    for login in people:
        if not _api_ok(gh, f"repos/{{owner}}/{{repo}}/assignees/{login}"):
            problems += 1
            warn(f"{section}.assignees: {login} can't be assigned in this repository")
    for name in reviewers:
        org, _, slug = name.partition("/")
        found: bool = (_api_ok(gh, f"orgs/{org}/teams/{slug}") if slug
                       else _permission(gh, name) in WRITERS)
        if not found:
            problems += 1
            warn(f"{section}.reviewers: {name} is not a team, or a person with write access, here")
    if not problems:
        ok(f"{section} labels, assignees and reviewers can be set")


def check_operator(gh: Any, operator: Callable[[], str], warn) -> None:
    """Labels and assignees need at least triage access to the repository."""
    try:
        login: str = operator()
    except Refused as e:
        warn(f"could not tell who the operator is, so [issues] and [pr] owners were not checked: {e}")
        return
    if _permission(gh, login) not in WRITERS | {"triage"}:
        warn(f"{login} can't set labels or assignees in this repository ([issues], [pr]): it needs triage access")
