"""A Jira kanban board as the tracker: the queue is a column, and each step's card sits in a status.

People reply in Jira comments. Code, branches and pull requests stay on GitHub. Which status a step
maps to is read from `[tracker.jira.columns]` each time it is needed, so editing that table is all a
changed board takes.
"""

import re
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from ... import board
from ...config import all_steps
from ...util import Refused
from .. import owners
from . import adf
from .base import JIRA_KEY, RELATION_TEXT, Key, OneTracker, Who
from .jira_api import Client

KEY = JIRA_KEY
# The last line of every comment the factory writes. The factory posts from the operator's own account,
# so this is what tells its comments from ones the operator typed. It is plain text, so it survives
# whichever way Jira is reached.
SIGNATURE = "— mfactory"
FIELDS = "summary,description,status,reporter,assignee,labels,priority,created,updated"
LIST_FIELDS = "summary,status,reporter,assignee,labels,priority,created,updated"
# Issue keys in one JQL `key in (...)`.
KEYS_PER_CALL = 50
# Cards read from the board to find one in each status, for checking the workflow's transitions.
SAMPLE_CARDS = 500


# What a card on the dashboard's Jira board shows.
CARD_FIELDS = "summary,status,assignee,priority,issuetype,labels,updated"


def boards(client: Client, limit: int = 500) -> list[dict[str, Any]]:
    """Every board the account may see, up to `limit`: its id, name, type and project key."""
    out: list[dict[str, Any]] = []
    for row in client.pages("GET", "/rest/agile/1.0/board", "values", limit=limit)[:limit]:
        ident: object = row.get("id") if isinstance(row, dict) else None
        if not isinstance(ident, int) or isinstance(ident, bool):
            continue
        location: object = row.get("location")
        project: object = location.get("projectKey") if isinstance(location, dict) else ""
        out.append({"id": ident, "name": str(row.get("name") or f"Board {ident}"), "type": str(row.get("type") or ""),
                    "project": str(project or "")})
    return out


def board_view(client: Client, board_id: int, days: int = 14, limit: int = 300) -> dict[str, Any]:
    """One board as Jira draws it: its columns left to right, each with its cards.

    A kanban board leaves out Done cards untouched for `days`, and a scrum board shows its open sprints,
    as Jira's own boards do. At most `limit` cards are read; `total` says how many the board has.
    """
    info: object = client.get(f"/rest/agile/1.0/board/{board_id}")
    about: dict[str, Any] = info if isinstance(info, dict) else {}
    kind: str = str(about.get("type") or "kanban")
    layout: object = client.get(f"/rest/agile/1.0/board/{board_id}/configuration")
    raw_columns: object = ((layout if isinstance(layout, dict) else {}).get("columnConfig") or {}).get("columns")
    columns: list[dict[str, Any]] = []
    column_of: dict[str, int] = {}
    for index, column in enumerate(raw_columns if isinstance(raw_columns, list) else []):
        columns.append({"name": str(column.get("name") or ""), "cards": []})
        for status in column.get("statuses") or []:
            column_of.setdefault(str(status.get("id")), index)
    # One clause, in parentheses, so it reads the same however Jira joins it to the board's own filter.
    jql: str = "sprint in openSprints()" if kind == "scrum" else f"(statusCategory != Done OR updated >= -{days}d)"
    rows, total = client.pages_with_total("GET", f"/rest/agile/1.0/board/{board_id}/issue", "issues",
                                          limit=limit, jql=jql, fields=CARD_FIELDS)
    read: list[Any] = rows[:limit]
    hidden: int = 0
    for row in read:
        fields: dict[str, Any] = row.get("fields") or {}
        status: object = fields.get("status")
        where: int | None = column_of.get(str(status.get("id"))) if isinstance(status, dict) else None
        if where is None:
            hidden += 1  # a status on no column: Jira leaves the card off the board too
            continue
        columns[where]["cards"].append(_card(client.site, row["key"], fields))
    count: int = total if total is not None else len(rows)
    return {"board": {"id": board_id, "name": str(about.get("name") or f"Board {board_id}"), "type": kind},
            "columns": columns, "shown": len(read) - hidden, "total": count, "hidden": hidden,
            "truncated": count > len(read)}


def _card(site: str, key: str, fields: dict[str, Any]) -> dict[str, Any]:
    def name(value: object, field: str = "name") -> str | None:
        found: object = value.get(field) if isinstance(value, dict) else None
        return str(found) if found else None
    return {"key": key, "title": str(fields.get("summary") or ""), "url": f"{site}/browse/{key}",
            "status": _status_name(fields.get("status")), "type": name(fields.get("issuetype")),
            "priority": name(fields.get("priority")), "assignee": name(fields.get("assignee"), "displayName"),
            "labels": [str(label) for label in fields.get("labels") or []], "updated_at": fields.get("updated")}


def _same(a: str, b: str) -> bool:
    return a.casefold() == b.casefold()


def _text(value: object) -> str:
    """A description or comment body as text: a document, or text a tool already flattened."""
    return value if isinstance(value, str) else adf.to_text(value)


def _status_name(value: object) -> str:
    """A status as Jira gives it, an object with a name, or as a tool may flatten it, the name alone."""
    if isinstance(value, dict):
        return str(value.get("name") or "")
    return value if isinstance(value, str) else ""


# Jira's link type for each relation, and whether the issue it is made for is the outward one.
LINK_TYPES = {"duplicate": ("Duplicate", True), "blocks": ("Blocks", True), "blocked-by": ("Blocks", False),
              "relates": ("Relates", True)}


class JiraTracker(OneTracker):
    kind = "jira"
    links_both_ways = True
    label = "Jira"
    has_board = True
    # How Jira is reached: its REST API here, the Atlassian CLI in `jira_acli.py`.
    via = "rest"
    # True when the tracker can tell who moved a card, so a move can answer a human step.
    drag_answers = True
    # Asks and replies are in Jira. A comment on the pull request does not count.
    pr_threads = False
    comment_limit = 30000
    # Jira's development panel finds a pull request by the issue key in its title.
    links_by_title = True

    def __init__(self, settings: dict[str, Any], client: Client | None = None,
                 steps: dict[str, Any] | None = None, start: str = "", escalate: str = "",
                 repo: Path | None = None, issue_labels: Sequence[str] = (), issue_assignees: Sequence[str] = ()):
        # `[issues]`: what every issue the factory files carries. Jira labels need no creating.
        self.issue_labels: list[str] = list(issue_labels)
        self.issue_assignees: list[str] = list(issue_assignees)
        # The pipeline, for reports that compare the board with it.
        self.steps: dict[str, Any] = steps or {}
        self.start: str = start
        self.escalate: str = escalate
        self.board: int = settings["board"]
        self.jql: str = str(settings.get("jql") or "").strip()
        self.columns: dict[str, Any] = settings.get("columns") or {}
        self.issue_type: str = settings.get("issue_type") or "Task"
        self.maintainers: list[str] = list(settings.get("maintainers") or [])
        self.project: str = str(settings.get("project") or "")
        self.site: str = str(settings["site"]).rstrip("/")
        self.api = client or Client(
            self.site, str(settings["email_env"]), str(settings["token_env"]), repo or Path("."),
            email=str(settings.get("email") or ""), token_file=str(settings.get("token_file") or ""))
        self._operator: str | None = None
        self._names: dict[str, str] = {}
        self._writers: dict[str, bool] = {}
        self._project: str | None = None

    @classmethod
    def from_config(cls, cfg, gh=None) -> "JiraTracker":
        return cls(cfg["tracker"]["jira"], steps=all_steps(cfg), start=cfg["run"]["start"],
                   escalate=cfg["run"]["escalate_to"], repo=cfg.repo,
                   issue_labels=owners.issue_labels(cfg, "jira"), issue_assignees=owners.issue_assignees(cfg, "jira"))

    # -- keys

    def key(self, ref: object) -> Key:
        text: str = str(ref).strip()
        if not KEY.fullmatch(text):
            raise Refused(f"{text!r} is not a Jira issue key, such as PROJ-123")
        return text.upper()

    def ref(self, key: Key) -> str:
        return str(key)

    def _url(self, key: Key) -> str:
        return f"{self.site}/browse/{key}"

    # -- reading Jira's shapes

    def _person(self, user: object) -> dict[str, str]:
        """An account as `{"login": account id, "name": shown name}`. The id is what jobs store and compare."""
        if not isinstance(user, dict):
            return {"login": "", "name": user if isinstance(user, str) else ""}
        login: str = str(user.get("accountId") or "")
        name: str = str(user.get("displayName") or login)
        if login:
            self._names[login] = name
        return {"login": login, "name": name}

    def _issue(self, raw: dict[str, Any]) -> dict[str, Any]:
        fields: dict[str, Any] = raw.get("fields") or {}
        status: object = fields.get("status")
        category: object = (status.get("statusCategory") or {}).get("key") if isinstance(status, dict) else None
        assignee: object = fields.get("assignee")
        rank: object = fields.get("priority")
        return {
            "number": raw["key"], "title": fields.get("summary") or "", "url": self._url(raw["key"]),
            "body": _text(fields.get("description")), "state": "CLOSED" if category == "done" else "OPEN",
            "status": _status_name(status), "author": self._person(fields.get("reporter")),
            "assignees": [self._person(assignee)] if assignee else [],
            "labels": [{"name": str(name)} for name in fields.get("labels") or []],
            "createdAt": fields.get("created"), "updatedAt": fields.get("updated"),
            "priority": rank.get("name") if isinstance(rank, dict) else None,
        }

    # -- issues and the queue

    def issue(self, key: Key) -> dict[str, Any]:
        found: dict[str, Any] = self._issue(self.api.get(f"/rest/api/3/issue/{key}", fields=FIELDS))
        found["comments"] = self.comments(key)
        return found

    def issue_details(self, key: Key) -> object:
        return self.issue(key)

    def _in_queue(self) -> str:
        return self._in_statuses(board.queue_statuses(self.columns))

    @staticmethod
    def _in_statuses(names: list[str]) -> str:
        quoted: str = ", ".join('"' + name.replace("\\", "\\\\").replace('"', '\\"') + '"' for name in names)
        return f"status in ({quoted})"

    def _board_issues(self, clause: str) -> list[dict[str, Any]]:
        """The board's cards that match `clause` and the project's own `jql`. The board adds its saved filter."""
        jql: str = f"{clause} AND ({self.jql})" if self.jql else clause
        rows: list[Any] = self.api.pages("GET", f"/rest/agile/1.0/board/{self.board}/issue", "issues",
                                         jql=jql, fields=LIST_FIELDS)
        return [self._issue(row) for row in rows]

    def queue(self) -> list[dict[str, Any]]:
        """The cards in the queue column, in the board's order: the top card is built first."""
        return self._board_issues(self._in_queue())

    def watched(self) -> list[dict[str, Any]]:
        """The cards in the `watch` statuses, for the dashboard only. No job is ever made from them."""
        names: list[str] = board.watch_statuses(self.columns)
        return self._board_issues(self._in_statuses(names)) if names else []

    def queue_gate(self, issue: dict[str, Any]) -> str | None:
        key: Key = issue["number"]
        names: list[str] = board.queue_statuses(self.columns)
        shown: str = ", ".join(f"`{name}`" for name in names)
        status: str = issue.get("status") or ""
        if any(_same(status, name) for name in board.watch_statuses(self.columns)):
            return (f"{key} is in `{status}`, which is only watched, not built. "
                    f"Move it to `{names[0]}` first" + (f" (or {shown})" if len(names) > 1 else "") + ".")
        if not any(_same(issue.get("status") or "", name) for name in names):
            return (f"{key} is in `{issue.get('status')}`, not in the queue column ({shown}). "
                    "Only cards there run.")
        if not self._board_issues(f'key = "{key}" AND {self._in_queue()}'):
            scope: str = f"board {self.board}" + (f" with `{self.jql}`" if self.jql else "")
            return f"{key} is in the queue column, but {scope} does not show it. Only the board's cards run."
        return None

    def withdrawn(self, key: Key, queued: set[Key]) -> str | None:
        """A running job's card has left the queue column for its step's column, which is no reason to stop."""
        return None

    def queue_note(self) -> str:
        shown: str = ", ".join(f"`{name}`" for name in board.queue_statuses(self.columns))
        return f"the queue is {shown} on board {self.board}"

    def empty_note(self) -> str:
        shown: str = ", ".join(f"`{name}`" for name in board.queue_statuses(self.columns))
        return f"no card is in {shown} on board {self.board}"

    def enqueue_hint(self) -> str:
        return f"Move a card to `{board.queue_statuses(self.columns)[0]}` on board {self.board}"

    def requeue_hint(self) -> str:
        return f"move its card to `{board.queue_statuses(self.columns)[0]}` to run it again"

    def dequeue(self, key: Key) -> None:
        """Nothing to do: a rejected job's card has left the queue column."""

    def _project_key(self) -> str:
        if self.project:
            return self.project
        if self._project is None:
            found: object = self.api.get(f"/rest/agile/1.0/board/{self.board}")
            location: object = found.get("location") if isinstance(found, dict) else None
            project: object = location.get("projectKey") if isinstance(location, dict) else None
            if not isinstance(project, str) or not project:
                raise Refused(f"board {self.board} is not in a Jira project, so the factory cannot file an issue")
            self._project = project
        return self._project

    def create_issue(self, title: str, body: str, queue: bool = False, labels: Sequence[str] = (),
                     assignees: Sequence[str] = ()) -> str:
        created: dict[str, Any] = self.api.post("/rest/api/3/issue", {"fields": {
            "project": {"key": self._project_key()}, "summary": title,
            "description": adf.from_markdown(body), "issuetype": {"name": self.issue_type}}})
        key: str = created["key"]
        # Jira takes one assignee, so a person named for this issue comes before the [issues] default.
        owners.warn(self._own(key, owners.merged(self.issue_labels, labels),
                              owners.merged(assignees, self.issue_assignees)))
        if queue:
            target: str = board.queue_statuses(self.columns)[0]
            try:
                self._to_status(key, target, f"[tracker.jira.columns].{board.QUEUE}")
            except Refused as error:
                raise Refused(f"{key} was created, but its card is not in the queue: {error}") from None
        return self._url(key)

    def _own(self, key: str, labels: list[str], assignees: list[str]) -> list[str]:
        """Labels and the assignee on an issue the factory just filed. Best effort: returns what was not set.

        They are set after the issue exists, so a bad label or account never costs the issue itself.
        """
        people, warnings = owners.resolve_me(assignees, self.operator)
        if labels:
            problem: str | None = self._add_labels(key, labels)
            if problem:
                warnings.append(f"could not add labels {', '.join(labels)} to {key}: {problem}")
        if len(people) > 1:
            warnings.append(f"Jira takes one assignee; {', '.join(people[1:])} not assigned to {key}")
        if people:
            problem = self.assign(key, people[0])
            if problem:
                warnings.append(problem)
        return warnings

    def _add_labels(self, key: str, labels: list[str]) -> str | None:
        try:
            self.api.request("PUT", f"/rest/api/3/issue/{key}", body={"update": {"labels": [
                {"add": label} for label in labels]}})
        except Refused as e:
            return str(e)
        return None

    def assign(self, key: Key, login: str) -> str | None:
        """Assign the issue to the account id `login`."""
        try:
            self.api.request("PUT", f"/rest/api/3/issue/{key}/assignee", body={"accountId": login})
        except Refused as e:
            return f"could not assign {key} to {login}: {e}"
        return None

    def open_issues(self, mine: bool = False) -> list[dict[str, Any]]:
        """The board's cards that are not done, in any column."""
        return self._board_issues("statusCategory != Done" + (" AND assignee = currentUser()" if mine else ""))

    def transitions(self, key: Key) -> list[str] | None:
        found: object = self.api.get(f"/rest/api/3/issue/{key}/transitions")
        rows: object = found.get("transitions") if isinstance(found, dict) else None
        names: list[str] = []
        for row in rows if isinstance(rows, list) else []:
            name: object = (row.get("to") or {}).get("name") if isinstance(row, dict) else None
            if isinstance(name, str) and name and name not in names:
                names.append(name)
        return names

    def set_status(self, key: Key, status: str) -> bool:
        try:
            return self._to_status(key, status, "issue move")
        except Refused:
            names: list[str] | None = self.transitions(key)
            can: str = f"; it can move to: {', '.join(names)}" if names else ""
            raise Refused(f"Jira has no transition for {key} to `{status}`{can}") from None

    def close_issue(self, key: Key, reason: str = "completed") -> bool:
        """Move the card to the status of `done`, or of `rejected` for `not planned`. False when it is there."""
        state: str = "rejected" if reason == "not planned" else "done"
        status: str | None = board.status_for(self.columns, state)
        if status is None:
            raise Refused(f"[tracker.jira.columns] has no status for `{state}`, so move {key} on the board yourself")
        return self._to_status(key, status, f"[tracker.jira.columns].{state}")

    # -- comments

    def comments(self, key: Key) -> list[dict[str, Any]]:
        return self._comments_from(
            self.api.pages("GET", f"/rest/api/3/issue/{key}/comment", "comments", orderBy="created"))

    def _comments_from(self, rows: list[Any]) -> list[dict[str, Any]]:
        """Comments as Jira lists them, each saying whether the factory wrote it.

        A factory comment is one the operator's account posted that ends with SIGNATURE. The account
        is looked up only when a comment is signed.
        """
        out: list[dict[str, Any]] = []
        signed: list[dict[str, Any]] = []
        for row in rows:
            if not isinstance(row, dict):
                continue
            comment: dict[str, Any] = {
                "id": str(row.get("id")), "author": self._person(row.get("author")),
                "body": _text(row.get("body")), "createdAt": row.get("created"), "factory": False}
            out.append(comment)
            if comment["body"].rstrip().endswith(SIGNATURE):
                signed.append(comment)
        operator: str = self.operator() if signed else ""
        for comment in signed:
            if comment["author"]["login"] == operator:
                comment["factory"] = True
                comment["body"] = comment["body"].rstrip()[:-len(SIGNATURE)].rstrip()
        return out

    def _document(self, body: str, factory: bool) -> dict[str, Any]:
        """A comment's body as Jira stores it. A factory comment ends with SIGNATURE."""
        return adf.from_markdown(f"{body.rstrip()}\n\n{SIGNATURE}" if factory else body)

    def comment(self, key: Key, body: str, factory: bool = True) -> None:
        self.api.post(f"/rest/api/3/issue/{key}/comment", {"body": self._document(body, factory)})

    def status_comment(self, key: Key, body: str, handle: str | None) -> str | None:
        return None  # the card's column shows the step

    def link(self, key: Key, other: str, relation: str) -> None:
        """An issue link when `other` is a key on this site (it then shows on both issues), else a comment."""
        if not JIRA_KEY.fullmatch(other):
            self.comment(key, f"{RELATION_TEXT[relation]} {other}")
            return
        name, outward = LINK_TYPES[relation]
        mine, theirs = {"key": str(key)}, {"key": other}
        self.api.post("/rest/api/3/issueLink", {"type": {"name": name}, "outwardIssue": mine if outward else theirs,
                                                "inwardIssue": theirs if outward else mine})

    # -- people

    def operator(self) -> str:
        """The Jira account the token belongs to."""
        if self._operator is None:
            self._operator = self._person(self.api.get("/rest/api/3/myself"))["login"]
        return self._operator

    def mention(self, login: str, name: str | None = None) -> str:
        """A person as readers know them: by name. An account Jira will not show keeps its id."""
        if name:
            return name
        if login not in self._names:
            try:
                self._person(self.api.get("/rest/api/3/user", accountId=login))
            except Refused:
                self._names[login] = login
        return self._names.get(login, login)

    def can_write(self, login: str, key: Key) -> bool:
        """True for the operator, and for `maintainers` when set, else for anyone the issue can be assigned to."""
        if login == self.operator():
            return True
        if self.maintainers:
            return login in self.maintainers
        if login not in self._writers:
            found: object = self.api.get("/rest/api/3/user/assignable/search", issueKey=key, accountId=login)
            self._writers[login] = isinstance(found, list) and any(
                isinstance(user, dict) and user.get("accountId") == login for user in found)
        return self._writers[login]

    # -- waiting for a person: the card's column says it

    def waiting_on(self, key: Key, who: Who) -> str | None:
        return None

    def waiting_off(self, key: Key, flag: str | None) -> None:
        return None

    # -- the card

    def move(self, key: Key, step: str) -> None:
        """Put the card in the status of `step`. A step with no status leaves the card where it is."""
        status: str | None = board.status_for(self.columns, step)
        if status is not None:
            self._to_status(key, status, f"[tracker.jira.columns].{step}")

    def status_for(self, step: str) -> str | None:
        return board.status_for(self.columns, step)

    def statuses(self, keys: list[Key]) -> dict[Key, str]:
        """Where each card is. Several cards are read from the board in one call; one is read on its own."""
        wanted: list[Key] = list(dict.fromkeys(keys))
        found: dict[Key, str] = {}
        for start in range(0, len(wanted) if len(wanted) > 1 else 0, KEYS_PER_CALL):
            quoted: str = ", ".join(f'"{key}"' for key in wanted[start:start + KEYS_PER_CALL])
            for row in self.api.pages("GET", f"/rest/agile/1.0/board/{self.board}/issue", "issues",
                                      jql=f"key in ({quoted})", fields="status"):
                found[row["key"]] = ((row.get("fields") or {}).get("status") or {}).get("name") or ""
        for key in wanted:
            if key in found:
                continue
            try:  # a card in a status that is on no column of the board, or the only card asked for
                raw: dict[str, Any] = self.api.get(f"/rest/api/3/issue/{key}", fields="status")
            except Refused:
                continue  # deleted, or hidden from this account: unknown
            found[key] = ((raw.get("fields") or {}).get("status") or {}).get("name") or ""
        return {key: status for key, status in found.items() if status}

    def last_move(self, key: Key, status: str) -> dict[str, Any] | None:
        """The newest status change into `status`, from the issue's history."""
        entries: list[Any] = self.api.pages("GET", f"/rest/api/3/issue/{key}/changelog", "values")
        for entry in reversed(entries):
            for item in entry.get("items") or []:
                if item.get("field") == "status" and _same(item.get("toString") or "", status):
                    return {"id": str(entry.get("id")), "by": self._person(entry.get("author")),
                            "from": item.get("fromString") or "", "to": item.get("toString") or status}
        return None

    def _to_status(self, key: Key, status: str, setting: str) -> bool:
        """Transition the issue to `status`. False when it is already there."""
        found: dict[str, Any] = self.api.get(f"/rest/api/3/issue/{key}", fields="status", expand="transitions")
        current: str = ((found.get("fields") or {}).get("status") or {}).get("name") or ""
        if _same(current, status):
            return False
        for transition in found.get("transitions") or []:
            if _same((transition.get("to") or {}).get("name") or "", status):
                self.api.post(f"/rest/api/3/issue/{key}/transitions", {"transition": {"id": transition["id"]}})
                return True
        raise Refused(f"Jira has no transition for {key} from `{current}` to `{status}` ({setting}). "
                      "Allow it in the Jira workflow, or map the step to another status.")

    # -- the pull request's link to the issue

    def branch_tag(self, key: Key) -> str:
        """What a job's branch name starts with, so Jira's development panel finds the branch."""
        return f"{key}-"

    def pr_link_rule(self) -> str:
        return ("The first line is `Refs <issue key>`, with the key from `Issue:` in your prompt, such as "
                "`Refs PROJ-123`. The issue is in Jira, so do not write `#` before it. "
                "Put the same key in the pull request title, such as `Add dark mode [PROJ-123]`: "
                "Jira links the pull request by it.")

    def pr_link_problem(self, body: str, key: Key) -> str | None:
        lines: list[str] = body.strip().splitlines()
        if not lines or lines[0].strip() != f"Refs {key}":
            return f"body must start with `Refs {key}`, the Jira issue this job builds."
        return None

    def pr_title_problem(self, title: str, key: Key) -> str | None:
        if re.search(rf"(?<![A-Za-z0-9_]){re.escape(str(key))}(?![0-9])", title):
            return None
        return f"title must contain {key}, so Jira links the pull request to the issue."

    # -- install, doctor and remove

    def install(self, say) -> None:
        """Jira needs nothing created: the board's columns are the queue and the steps."""

    def board_report(self) -> dict[str, Any]:
        """The mapping against the live board: a row per step, what is wrong, and what could not be checked."""
        layout: dict[str, Any] = self.api.get(f"/rest/agile/1.0/board/{self.board}/configuration")
        statuses: list[Any] = [s for s in self.api.get("/rest/api/3/status") if isinstance(s, dict)]
        names: dict[str, str] = {str(s.get("id")): str(s.get("name")) for s in statuses}
        finished: set[str] = {str(s.get("name")).casefold() for s in statuses
                              if (s.get("statusCategory") or {}).get("key") == "done"}
        warnings: list[str] = []
        column_of: dict[str, str] = {}
        on_board: list[str] = []
        for column in (layout.get("columnConfig") or {}).get("columns") or []:
            for status in column.get("statuses") or []:
                name: str | None = names.get(str(status.get("id")))
                if name and name.casefold() not in column_of:
                    column_of[name.casefold()] = str(column.get("name"))
                    on_board.append(name)
        known: set[str] = {name.casefold() for name in names.values()}
        used: set[str] = set()

        def row(step: str, kind: str, enabled: bool, status: str | None) -> dict[str, Any]:
            column: str | None = None
            problem: str | None = None
            if status is not None:
                used.add(status.casefold())
                column = column_of.get(status.casefold())
                if status.casefold() not in known:
                    problem = f"Jira has no status `{status}`"
                elif column is None:
                    problem = f"`{status}` is on no column of board {self.board}, so the card leaves the board"
                elif status.casefold() in finished and step == board.QUEUE:
                    problem = (f"`{status}` is in Jira's Done category, so a card there counts as a closed issue "
                               "and no job starts from it")
                elif status.casefold() in finished and kind not in ("end", "watch"):
                    warnings.append(f"[tracker.jira.columns].{step}: `{status}` is in Jira's Done category, so Jira "
                                    f"counts the issue as finished while the job is at {step}")
            return {"step": step, "type": kind, "enabled": enabled, "status": status, "column": column,
                    "problem": problem}

        queue: list[str] = board.queue_statuses(self.columns)
        rows: list[dict[str, Any]] = [row(board.QUEUE, "-", True, status) for status in queue]
        rows += [row(board.WATCH, "watch", True, status) for status in board.watch_statuses(self.columns)]
        rows += [row(name, step["type"], step.get("enabled", True), self.status_for(name))
                 for name, step in self.steps.items()]
        rows += [row(state, "end", True, self.status_for(state)) for state in ("done", "rejected", "failed")]
        sound: set[str] = {r["status"].casefold() for r in rows
                           if r["status"] and not r["problem"] and r["step"] != board.WATCH}
        problems, unchecked = self._workflow_gaps(queue, sound)
        email_from: str
        token_from: str
        email_from, token_from = self.api.credential_sources()
        return {"tracker": self.kind, "via": self.via, "site": self.site, "board": self.board, "rows": rows,
                "unused": [name for name in on_board if name.casefold() not in used],
                "problems": problems, "unchecked": unchecked, "warnings": warnings, "note": None,
                "email_from": email_from, "token_from": token_from}

    def _workflow_gaps(self, queue: list[str], sound: set[str]) -> tuple[list[str], list[str]]:
        """Moves the pipeline needs and the workflow lacks, and the statuses no card could show them for.

        Jira lists an issue's transitions, not a workflow's, so each status is checked through one card
        that is in it now.
        """
        needed: dict[str, list[tuple[str, str, str]]] = {}
        for a, b, why in board.transitions(self.steps, self.status_for, queue, self.start, self.escalate):
            if a.casefold() in sound and b.casefold() in sound:
                needed.setdefault(a, []).append((a, b, why))
        if not needed:
            return [], []
        sample: dict[str, str] = {}
        for card in self.api.pages("GET", f"/rest/agile/1.0/board/{self.board}/issue", "issues",
                                   limit=SAMPLE_CARDS, fields="status"):
            where: str = ((card.get("fields") or {}).get("status") or {}).get("name") or ""
            sample.setdefault(where.casefold(), card["key"])
        problems: list[str] = []
        unchecked: list[str] = []
        for status, moves in needed.items():
            key: str | None = sample.get(status.casefold())
            if key is None:
                unchecked.append(status)
                continue
            found: dict[str, Any] = self.api.get(f"/rest/api/3/issue/{key}", fields="status", expand="transitions")
            allowed: set[str] = {str((t.get("to") or {}).get("name") or "").casefold()
                                 for t in found.get("transitions") or []}
            problems += [f"the workflow has no transition from `{a}` to `{b}` ({why})"
                         for a, b, why in moves if b.casefold() not in allowed]
        return problems, unchecked

    def doctor(self, ok, warn, fail) -> None:
        try:
            who: str = self.mention(self.operator())
            email_from: str
            token_from: str
            email_from, token_from = self.api.credential_sources()
            ok(f"Jira: signed in to {self.site} as {who} (email from {email_from}, token from {token_from})")
            report: dict[str, Any] = self.board_report()
        except Refused as error:
            fail(str(error))
            return
        bad: list[dict[str, Any]] = [r for r in report["rows"] if r["problem"]]
        for found in bad:
            fail(f"[tracker.jira.columns].{found['step']}: {found['problem']}")
        if not bad:
            ok(f"Jira board {self.board}: every mapped status is on the board")
        for problem in report["problems"]:
            fail(f"Jira: {problem}")
        for warning in report["warnings"]:
            warn(warning)
        if report["unchecked"]:
            warn(f"Jira: transitions not checked from {', '.join(report['unchecked'])}: "
                 "no card is in those statuses now")
        for name, step in self.steps.items():
            if step.get("type") != "human" or not step.get("enabled", True):
                continue
            if self.status_for(name) is None:
                warn(f"[steps.{name}] has no status in [tracker.jira.columns], so it is answered by comment only")
            for status, outcomes in board.drags(self.steps, self.status_for, name).items():
                if len(outcomes) > 1:
                    warn(f"[steps.{name}]: moving the card to `{status}` could mean {' or '.join(outcomes)}, "
                         "so it is answered by comment only")
        self._check_assignees(ok, warn)

    def _check_assignees(self, ok, warn) -> None:
        """`[issues].assignees` on Jira: each account must exist. A warning, as assigning is best effort."""
        people, why = owners.resolve_me(self.issue_assignees, self.operator)
        for line in why:
            warn(f"[issues].assignees: {line}")
        for account in people:
            try:
                self.api.get("/rest/api/3/user", accountId=account)
            except Refused as error:
                warn(f"[issues].assignees: {account} is not a Jira account here ({error})")
                continue
            ok(f"[issues].assignees: {account} is a Jira account")

    def uninstall(self, say) -> None:
        """Nothing was created in Jira, so nothing is deleted."""
