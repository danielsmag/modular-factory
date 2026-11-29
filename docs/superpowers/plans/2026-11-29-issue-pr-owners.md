# Issue and PR owners Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Issues and PRs the factory creates carry the configured team labels, assignees and reviewers. An issue a job starts from gets the operator as assignee when it has none.

**Architecture:** New `[issues]` and `[pr]` config tables plus `[run].assign_on_start`. Two best-effort `gh` helpers (`ensure_labels`, `add_to`) in `service/gh.py`. Small readers in a new `service/owners.py`. Trackers apply the issue defaults inside `create_issue`. `Queue.create` assigns on start. `_build_done` sets the PR owners once the PR is found. Doctor warns about owners that can't be set.

**Tech Stack:** Python 3, `gh` CLI, Jira REST (`JiraApi.request`) and `acli`, pytest with the `world` fixture and `tests/stub_gh.py`.

**Spec:** `docs/superpowers/specs/2026-11-29-owners-design.md`

## Global Constraints

- Every owner call is best-effort. A failing label, assignee or reviewer call is a warning, never an exception, and never blocks issue creation, job creation or a build (#225).
- `gh label create` is never run with `--force` (#35). Only labels named in `[issues].labels` / `[pr].labels` are created when missing. A `--label` flag value that's missing is skipped with a warning.
- `"@me"` means the operator everywhere. On GitHub it resolves through `GitHubTracker.operator()` (honours `FACTORY_OPERATOR`); on Jira through `JiraTracker.operator()` (an account id).
- `--label` / `--assignee` **add to** the `[issues]` defaults. Duplicates are dropped, order kept.
- `issue create` keeps printing only the URL (plus its existing `note:` line) on stdout. Owner warnings go to stderr as `warn  ...`.
- **One new test in the whole PR** (user rule). It's built up across Tasks 2–4 as a single test function. Other tasks are checked by the existing suite plus the manual checks named in their steps.
- Branch `feat/issue-pr-owners` in worktree `/Users/danielsmagarinsky/main/personal/projects/modular-factory-230`. Python: `../modular-factory/.venv/bin/python`. Check with `make check PYTHON=../modular-factory/.venv/bin/python`.

## Review Focus

The one-test rule means these get no tests of their own. The final reviewer checks each one by reading the code:

1. **Two trackers:** a plain `[issues].labels = ["team:data"]` is valid and applies to both. A plain non-empty `[issues].assignees` list is a config error that shows the `{ github = [...], jira = [...] }` example.
2. **A job from an issue that's already assigned:** no `issue edit --add-assignee` call is made.
3. **Operator can't be resolved** (`gh api user` fails, no `FACTORY_OPERATOR`): `create` still makes the job and says one `note:`. `issue create` with `"@me"` still prints the URL.
4. **Later build rounds:** when `job["pr"]` is already set, no owner calls repeat. A follow-up round's new PR gets the owners again (`engine.py` resets `job["pr"]` in `_start_follow_up`).
5. **Jira with two or more assignees:** the first is used and a warning names the rest. Jira labels go through the edit call, not the create body, so a bad label can't cost the issue.

---

### Task 1: Config tables and readers

**Files:**
- Modify: `core/defaults.toml` (`[run]` block ~line 30; new `[issues]` and `[pr]` blocks after `[labels]`)
- Modify: `core/templates/factory.toml` (commented examples next to the `[run]` people block ~line 52)
- Modify: `core/lib/modfactory/config.py` (`TABLES` ~826, the `run_people` / `_per_tracker_problems` block ~975-985)
- Create: `core/lib/modfactory/service/owners.py`

**Interfaces:**
- Produces, in `service/owners.py`:
  - `issue_labels(cfg: Config, kind: str) -> list[str]`: a plain list is the same for every kind; a dict is read with `config.people_for(value, kind)`.
  - `issue_assignees(cfg: Config, kind: str) -> list[str]`: `config.people_for(cfg["issues"]["assignees"], kind)`.
  - `pr_owners(cfg: Config) -> tuple[list[str], list[str], list[str]]`: `(labels, assignees, reviewers)` from `[pr]`.
  - `merged(*lists: Iterable[str]) -> list[str]`: concatenates them, drops duplicates and keeps order.
  - `resolve_me(names: list[str], operator: Callable[[], str]) -> tuple[list[str], list[str]]`: replaces `"@me"` with `operator()`. If `operator()` raises `Refused`, `"@me"` is dropped and one warning `could not tell who the operator is: <e>` comes back. Returns `(names, warnings)`.

- [ ] **Step 1:** Add to `core/defaults.toml`, with comments in the file's style:
  ```toml
  [run]
  assign_on_start = true    # a job started from an unassigned issue assigns the operator

  [issues]
  labels = []               # added to every issue the factory opens, next to the queue label
  assignees = []            # "@me" is the operator. With two trackers: { github = ["@me"], jira = ["712020:..."] }

  [pr]
  labels = []               # added to the build step's pull request
  assignees = []            # GitHub logins; "@me" is the operator
  reviewers = []            # GitHub users or "org/team"
  ```
- [ ] **Step 2:** In `config.py`, add `a_label_list(value) -> str | None`: OK for a list of non-empty strings, or a dict whose values are such lists; else `'must be a list of label names, or a table of them per tracker'`. Extend `TABLES`:
  `"run": … | {"assign_on_start": a_bool}`, `"issues": {"labels": a_label_list, "assignees": a_login_list}`, `"pr": {"labels": a_string_list, "assignees": a_login_list, "reviewers": a_string_list}`. `TOP` picks up the new tables because it's built from `TABLES`.
- [ ] **Step 3:** In the validation block, treat `issues.assignees` exactly like `run.assignees`: `skip` when there are two trackers (then check with `_per_tracker_problems("issues", "assignees", …, every=False)`), and `a_jira_account_list` when Jira is the only tracker. `pr.assignees` stays `a_login_list` (always GitHub). Reviewers are free strings (`org/team` contains a slash).
- [ ] **Step 4:** Write `service/owners.py` with the five functions above.
- [ ] **Step 5:** Run `make check PYTHON=../modular-factory/.venv/bin/python`. Expected: all pass (defaults are empty lists, so nothing changes yet). Also confirm by hand: `../modular-factory/.venv/bin/python core/bin/mfactory config` in a scratch project with `[issues] assignees = ["alice"]` and `kind = ["github","jira"]` prints the per-tracker error.
- [ ] **Step 6: Commit** `Add the [issues] and [pr] owner settings.`

### Task 2: Issue defaults and flags on GitHub (start of the one test)

**Files:**
- Modify: `core/lib/modfactory/service/gh.py` (new methods on `GitHub`)
- Modify: `core/lib/modfactory/service/tracker/base.py` (`create_issue` ~113; new `assign`)
- Modify: `core/lib/modfactory/service/tracker/github.py` (`__init__`, `from_config`, `issue`, `create_issue`; new `assign`)
- Modify: `core/lib/modfactory/service/tracker/routing.py` (pass-throughs)
- Modify: `core/lib/modfactory/cli/parser.py` (`issue create` args ~171, usage line ~23), `core/lib/modfactory/cli/__init__.py` (~335), `core/lib/modfactory/issues.py` (`create_issue` ~116)
- Modify: `tests/stub_gh.py`
- Test: `tests/test_owners.py` (new)

**Interfaces:**
- Consumes: Task 1's `owners.*`.
- Produces:
  - `GitHub.ensure_labels(names: list[str]) -> list[str]` (warnings).
  - `GitHub.add_to(kind: Literal["issue", "pr"], number: int | str, labels: list[str] = [], assignees: list[str] = [], reviewers: list[str] = [], create: list[str] = []) -> list[str]` (warnings). `create` ⊆ `labels`: these may be created. Any other label not in `gh label list` is skipped with `label <name> doesn't exist on the repo; not added`. One `gh <kind> edit <n> --add-label|--add-assignee|--add-reviewer <x>` per item, `check=False`, catching `Refused`. A failure becomes `could not add <what> <x> to #<n>: <gh's first line>`.
  - `Tracker.create_issue(title: str, body: str, queue: bool = False, labels: Sequence[str] = (), assignees: Sequence[str] = ()) -> str`
  - `Tracker.assign(key: Key, login: str) -> str | None` (a warning or None)

- [ ] **Step 1: Write the failing test** `tests/test_owners.py`:

```python
"""#230: what the factory creates carries the team's labels, assignees and reviewers. Failures are notes."""

OWNERS = """
[issues]
labels = ["team:data"]
assignees = ["@me"]

[pr]
labels = ["team:data"]
assignees = ["ghost"]
reviewers = ["acme/data"]
"""


def test_factory_issues_jobs_and_prs_carry_their_owners(world):
    world.configure(OWNERS)
    world.set_gh(lambda state: state.update(labels=["extra"]))
    made = world.cli("issue", "create", "--queue", "--label", "extra", "--label", "nope", "Build", "it",
                     input="Please.")
    assert made.returncode == 0, made.stderr
    number = made.stdout.strip().rsplit("/", 1)[1]
    assert world.labels(number) == ["factory", "team:data", "extra"]
    assert [a["login"] for a in world.gh["issues"][number]["assignees"]] == ["operator"]
    assert ["label", "create", "team:data"] == world.calls("label create")[0][:3]
    assert not [c for c in world.calls("label create") if "--force" in c or "nope" in c]
    assert "label nope doesn't exist" in made.stderr
```

- [ ] **Step 2:** Run `../modular-factory/.venv/bin/python -m pytest tests/test_owners.py -v`. Expected: FAIL (`unrecognized arguments: --label`).
- [ ] **Step 3:** Extend `tests/stub_gh.py`:
  - `issue edit` handles `--add-assignee` (`@me` → `state["user"]`) by appending `{"login": …}` to `assignees` once.
  - `pr` gets `action == "edit"` (inside the `find_pr` branch) for `--add-label` → `labels`, `--add-assignee` → `assignees`, `--add-reviewer` → `reviewRequests` (`{"login"|"slug": …}`; `org/team` is stored as `{"slug": "org/team"}`), with the lists created on demand.
  - `pick()` already defaults `assignees`. Default `labels`/`reviewRequests` the same way if a test reads them.
- [ ] **Step 4:** Implement `ensure_labels` and `add_to` in `gh.py`. Label colour `ededed`, description `Added by the software factory`.
- [ ] **Step 5:** `GitHubTracker`: `from_config` passes `owners.issue_labels(cfg, "github")` and `owners.issue_assignees(cfg, "github")` into `__init__` (new kwargs with `()` defaults, so other constructors still work). `issue()` adds `assignees` to its `--json` fields. `create_issue` creates the issue as today, takes the number from the URL's last segment, then calls `self.gh.add_to("issue", n, labels=merged(defaults, labels), assignees=resolve_me(merged(defaults, assignees), self.operator), create=default_labels)` and prints each warning to stderr as `warn  <text>`. `assign(key, login)` runs `gh issue edit <key> --add-assignee <login>` (`check=False`, catch `Refused`) and returns a warning on failure. `base.py`: add the new parameters and `assign` to the `Tracker` protocol. `routing.py`: pass-through for both (`assign` via `self.of(key)`).
- [ ] **Step 6:** CLI: `issue create` gets `--label` and `--assignee` (`action="append"`, `default=[]`, help: "added to [issues] labels/assignees; repeatable"). `issues.create_issue(factory, kind, title, body, queue, labels=(), assignees=())` passes them through. Update the usage line at `parser.py:23`.
- [ ] **Step 7:** Run the test. Expected: PASS.
- [ ] **Step 8:** Run `make check PYTHON=../modular-factory/.venv/bin/python`. Expected: all pass. (Existing `issue create` tests have no `[issues]`, so they make no extra calls.)
- [ ] **Step 9: Commit** `Add [issues] labels and assignees to the issues the factory opens.`

### Task 3: Assign on start

**Files:**
- Modify: `core/lib/modfactory/queue.py` (`Queue.create` ~72-130)
- Test: `tests/test_owners.py` (same test, extended)

**Interfaces:**
- Consumes: `Tracker.assign`, `Tracker.operator()`, `issue["assignees"]` (from Task 2 on GitHub; Jira already returns it).

- [ ] **Step 1:** Extend the test after the `issue create` part:

```python
    unassigned = world.issue(title="Second thing")
    job = world.create(unassigned)
    assert [a["login"] for a in world.gh["issues"][str(unassigned)]["assignees"]] == ["operator"]
```

- [ ] **Step 2:** Run it. Expected: FAIL (assignees `[]`).
- [ ] **Step 3:** In `Queue.create`, after `self._write_issue_md(job, issue)`: if `self.cfg["run"].get("assign_on_start", True)` and `not issue.get("assignees")`, resolve `tracker.operator()` (on `Refused`: `self.say(f"note: {ref} was not assigned: could not tell who the operator is ({e})")`), then `warning = tracker.assign(key, login)`, and if there is one, `self.say(f"note: {warning}")`. `tracker = self.tracker.of(key)`. `self.say` exists on the `Factory` host. Add `say` to `_QueueHost` if pyright asks.
- [ ] **Step 4:** Run the test. Expected: PASS.
- [ ] **Step 5:** Run `make check …`. Expected: all pass. If an existing test counts `gh` calls or reads `world.said` exactly after `create`, fix the test's expectation (the new call is intended), not the feature. Note any such change in the commit.
- [ ] **Step 6: Commit** `Assign the operator when a job starts from an unassigned issue.`

### Task 4: PR owners

**Files:**
- Modify: `core/lib/modfactory/engine.py` (`_build_done` ~787-802; a helper `_own_pr(job) -> None`)
- Modify: `core/lib/modfactory/scripted.py` (`_revert_pr`, after `gh pr create`)
- Test: `tests/test_owners.py` (same test, extended)

**Interfaces:**
- Consumes: `owners.pr_owners`, `owners.resolve_me`, `GitHub.add_to`.
- Produces: `Factory._own_pr(number: int) -> list[str]`, which returns warnings. The operator comes from the GitHub member tracker's `operator()` when the project has one, else `self.gh.json("api", "user")["login"]`.

- [ ] **Step 1:** Extend the test:

```python
    world.play(job, until="build")
    world.next(job)
    world.build(job)
    pr = next(iter(world.gh["prs"]))
    world.set_gh(lambda state: state.update(fail=f"pr edit {pr} --add-assignee ghost"))
    world.done(job)
    record = world.gh["prs"][pr]
    assert record["labels"] == [{"name": "team:data"}]
    assert record["reviewRequests"] == [{"slug": "acme/data"}]
    assert any("could not add assignee ghost" in line for line in world.said)
```
  (The stub fails any call whose argv starts with the `fail` prefix, so keep the prefix as narrow as shown: only the `ghost` assignee call fails.)
- [ ] **Step 2:** Run it. Expected: FAIL (`KeyError: 'labels'`, or no labels).
- [ ] **Step 3:** In `_build_done`, inside `if not job["pr"]:` right after `job["pr"], job["pr_url"] = …`, call `for w in self._own_pr(job["pr"]): self.say(f"note: {w}")`. `_own_pr` returns `[]` immediately when `[pr]` names nothing, so no `gh` calls happen by default. In `scripted._revert_pr`, take the number from the returned URL and apply `_own_pr` the same way (the URL is still returned unchanged).
- [ ] **Step 4:** Run the test. Expected: PASS.
- [ ] **Step 5:** Run `make check …`. Expected: all pass.
- [ ] **Step 6: Commit** `Set [pr] labels, assignees and reviewers on the job's pull request.`

### Task 5: Jira parity

**Files:**
- Modify: `core/lib/modfactory/service/tracker/jira.py` (`__init__`/`from_config`, `create_issue` ~285; new `assign`)
- Modify: `core/lib/modfactory/service/tracker/jira_acli.py` (`create_issue` ~182; new `assign`)

**Interfaces:**
- Consumes: `owners.issue_labels(cfg, "jira")`, `owners.issue_assignees(cfg, "jira")`, `owners.resolve_me`, `owners.merged`.
- Produces: `JiraTracker.assign(key, account_id) -> str | None`; the same on the acli tracker.

- [ ] **Step 1:** REST: after the create (and before the queue move), if there are labels, `self.api.request("PUT", f"/rest/api/3/issue/{key}", body={"update": {"labels": [{"add": x} for x in labels]}})`. Assignee: `resolve_me` the merged list. If it has more than one entry, warn `Jira takes one assignee; <rest> not assigned`, then `assign(key, first)`, which is `request("PUT", f"/rest/api/3/issue/{key}/assignee", body={"accountId": first})`. Every call is wrapped `except Refused` → `warn  …` on stderr. Jira labels never need creating.
- [ ] **Step 2:** acli: run `acli jira workitem edit --help` and `acli jira workitem assign --help`, then use the label-add and assign flags they show. If the installed acli lacks one, warn `acli can't <add labels|assign>; set it on <key> by hand` instead of failing.
- [ ] **Step 3:** Run `make check …`. Expected: all pass. By hand: in a Python shell, against the `stub_jira` server the tests start (`tests/stub_jira.py`), create an issue with `labels=["team-data"]` and check the stub saw the PUTs. If the stub doesn't support `PUT /issue/{key}` or `/assignee`, add the minimal handlers to `tests/stub_jira.py`.
- [ ] **Step 4: Commit** `Set [issues] labels and the assignee on Jira issues the factory files.`

### Task 6: Doctor checks

**Files:**
- Modify: `core/lib/modfactory/service/tracker/github.py` (`doctor` ~275 onward)
- Modify: `core/lib/modfactory/service/tracker/jira.py` (`doctor` ~581), `jira_acli.py` (`doctor` ~284)
- Modify: `core/lib/modfactory/service/owners.py` (`pr_doctor`)
- Modify: `core/lib/modfactory/install.py` (after `trackers.make(cfg).doctor(ok, warn, fail)` ~514)

**Interfaces:**
- Produces: `owners.pr_doctor(cfg: Config, gh: GitHub, operator: Callable[[], str], ok, warn) -> None`.

- [ ] **Step 1:** GitHub tracker doctor: for configured `[issues].labels` missing from the label list it already fetches → `warn("labels in [issues].labels don't exist yet and will be created on first use: …")`. For each resolved assignee: `gh api repos/{owner}/{repo}/assignees/<login>` with `check=False`; a non-zero exit → `warn("<login> can't be assigned issues in this repo ([issues].assignees)")`. If anything passes, one `ok`.
- [ ] **Step 2:** Jira doctor (REST): `GET /rest/api/3/user?accountId=<id>` for each `[issues]` assignee → warn when refused. acli: warn that assignees aren't checked through acli.
- [ ] **Step 3:** `pr_doctor`: returns at once when `[pr]` is empty. Missing labels → warn (created on first use). Assignees → the same assignable check. Reviewers: a user must have `admin|maintain|write` from `collaborators/<login>/permission`; for `org/team`, `gh api orgs/<org>/teams/<slug>` must succeed. If anything in `[issues]`/`[pr]` is set, the operator needs `admin|maintain|write|triage` on the repo; otherwise warn `the operator can't set labels or assignees here`. Every result is `warn` or `ok`, never `fail`. Call it from `install.doctor` after the tracker doctor. Use the GitHub tracker's `operator` when there is one, else `gh api user`.
- [ ] **Step 4:** Run `make check …`. Expected: all pass. By hand in the worktree's own repo: add `[pr] reviewers = ["nobody-xyz"]` to a scratch copy of `factory/factory.toml`, run `../modular-factory/.venv/bin/python core/bin/mfactory doctor`, and see the warning. Revert the scratch edit.
- [ ] **Step 5: Commit** `Check the configured owners in mfactory doctor.`

### Task 7: Skill, docs, design

**Files:**
- Modify: `core/skill/SKILL.md` (the `issue create` section ~317-380)
- Modify: `site/docs/configuration.html`, `site/docs/cli.html`, `site/docs/configuration-trackers.html`, `docs/configuration.md` (whichever of these already documents `[run]` / `issue create`; follow their existing style)
- Add: `docs/superpowers/specs/2026-11-29-owners-design.md`, `docs/superpowers/plans/2026-11-29-issue-pr-owners.md`

- [ ] **Step 1:** SKILL.md: when the user names a team or a person for a new issue, pass `--label` / `--assignee`. For a team, pick the matching label from `gh label list` (on Jira, the label they said). For a person, use the login or account id they gave, or one found among the repo's assignable users or through the Jira people search. If nothing clearly matches, ask instead of guessing. Add one example with both flags.
- [ ] **Step 2:** Docs: `[issues]`, `[pr]`, `[run].assign_on_start` (on by default; how to turn it off; that a workflow token without `FACTORY_OPERATOR` skips with a note), the `issue create` flags, and Jira's one-assignee and account-id rules.
- [ ] **Step 3:** Run `make check …`. Expected: all pass. Run `git diff --stat origin/master` and check it lists only the files named in this plan.
- [ ] **Step 4: Commit** `Document the owner settings and the issue create flags.`
