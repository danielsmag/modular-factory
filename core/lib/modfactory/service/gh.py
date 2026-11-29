"""Pull requests on GitHub, through the `gh` CLI. Issues go through a tracker."""

import json
import subprocess
from collections.abc import Sequence
from typing import Any

from ..util import MARKER, Refused, run

# What the dashboard's GitHub block shows of each open issue.
ISSUE_FIELDS = "number,title,url,author,assignees,labels,createdAt,updatedAt"


def marked(comment: dict[str, Any]) -> dict[str, Any]:
    """A comment as `gh` returned it, with `factory` saying whether the factory wrote it.

    The factory's comments start with MARKER. It is taken off the body here, so nothing else looks for it.
    """
    text: str = comment.get("body") or ""
    return dict(comment, factory=text.startswith(MARKER), body=text.removeprefix(MARKER))


def _first_line(res: subprocess.CompletedProcess[str]) -> str:
    lines: list[str] = (res.stderr or res.stdout or "").strip().splitlines()
    return lines[0] if lines else f"gh exited with code {res.returncode}"


class GitHub:
    def __init__(self, repo, timeout: float | None = None):
        self.repo = repo
        # Seconds any one `gh` command may take; None waits as long as it takes, as the factory always has.
        self.timeout = timeout

    def call(self, *args, input=None, check=True, timeout=None):
        timeout = timeout if timeout is not None else self.timeout
        try:
            return run(["gh", *map(str, args)], cwd=self.repo, input=input, check=check, timeout=timeout)
        except FileNotFoundError:
            raise Refused("the GitHub CLI `gh` isn't installed: https://cli.github.com") from None
        except subprocess.TimeoutExpired:
            said: str = " ".join(str(arg) for arg in args[:2])
            raise Refused(f"`gh {said}` did not answer within {timeout} s") from None

    def json(self, *args, timeout=None):
        return json.loads(self.call(*args, timeout=timeout).stdout)

    def open_issues(self, limit: int = 200, timeout: float | None = None,
                    assignee: str | None = None) -> list[dict[str, Any]]:
        """The repository's open issues, most recently updated first, at most `limit`. `assignee` such as `@me`."""
        mine: list[str] = ["--assignee", assignee] if assignee else []
        found: object = self.json("issue", "list", "--state", "open", "--limit", limit, *mine, "--search",
                                  "sort:updated-desc", "--json", ISSUE_FIELDS, timeout=timeout)
        return [row for row in found if isinstance(row, dict)] if isinstance(found, list) else []

    def repo_url(self, timeout: float | None = None) -> str | None:
        """The repository's address on GitHub."""
        found: object = self.json("repo", "view", "--json", "url", timeout=timeout)
        url: object = found.get("url") if isinstance(found, dict) else None
        return url if isinstance(url, str) else None

    def pr(self, ref, fields="number,url,state,isDraft,mergeCommit"):
        res = self.call("pr", "view", ref, "--json", fields, check=False)
        return json.loads(res.stdout) if res.returncode == 0 else None

    def open_prs(self, branch):
        return self.json("pr", "list", "--head", branch, "--state", "open", "--json", "number,url")

    # -- owners: best effort, so each returns warnings and never raises

    def label_names(self) -> tuple[set[str] | None, str | None]:
        """The repository's label names, or None and why they could not be listed."""
        try:
            res = self.call("label", "list", "--limit", "300", "--json", "name", check=False)
            if res.returncode != 0:
                return None, _first_line(res)
            return {label["name"] for label in json.loads(res.stdout or "[]")}, None
        except (Refused, ValueError, KeyError, TypeError) as e:
            return None, str(e)

    def ensure_labels(self, names: list[str], have: set[str] | None = None) -> list[str]:
        """Create the labels in `names` that the repository lacks. Never `--force`: an existing label stays as it is."""
        if not names:
            return []
        if have is None:
            have, why = self.label_names()
            if have is None:
                return [f"could not list the repository's labels: {why}"]
        warnings: list[str] = []
        for name in [n for n in names if n not in have]:
            try:
                made = self.call("label", "create", name, "--color", "ededed", "--description",
                                 "Added by the software factory", check=False)
                failed: str | None = _first_line(made) if made.returncode != 0 else None
            except Refused as e:
                failed = str(e)
            if failed and "already exists" not in failed:  # listed past the cap, or made meanwhile: it is there
                warnings.append(f"could not create label {name}: {failed}")
            else:
                have.add(name)
        return warnings

    def add_to(self, kind: str, number: object, labels: Sequence[str] = (), assignees: Sequence[str] = (),
               reviewers: Sequence[str] = (), create: Sequence[str] = ()) -> list[str]:
        """Add labels, assignees and reviewers to issue or pr `number`, one `gh` call each.

        Only the labels in `create` (the configured ones) may be created. Any other label the repository lacks
        is skipped, so a guessed name never becomes a new label on a shared repository.
        """
        warnings: list[str] = []
        if labels:
            have, why = self.label_names()
            if have is None:
                warnings.append(f"could not list the repository's labels: {why}")
            else:
                warnings += self.ensure_labels([n for n in labels if n in create], have)
                for name in [n for n in labels if n not in have and n not in create]:
                    warnings.append(f"label {name} doesn't exist on the repo; not added")
                labels = [n for n in labels if n in have]
        for flag, what, names in (("--add-label", "label", labels), ("--add-assignee", "assignee", assignees),
                                  ("--add-reviewer", "reviewer", reviewers)):
            for name in names:
                try:
                    res = self.call(kind, "edit", number, flag, name, check=False)
                    failed: str | None = _first_line(res) if res.returncode != 0 else None
                except Refused as e:
                    failed = str(e)
                if failed:
                    warnings.append(f"could not add {what} {name} to #{number}: {failed}")
        return warnings

    def comments(self, number) -> list[dict[str, Any]]:
        """The pull request's comments, each saying whether the factory wrote it."""
        return [marked(c) for c in self.json("pr", "view", number, "--json", "comments")["comments"]]

    def comment(self, number, body) -> None:
        """A factory comment on the pull request."""
        self.call("pr", "comment", number, "--body-file", "-", input=f"{MARKER}\n{body}")
