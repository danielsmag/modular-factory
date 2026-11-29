# #230: Team labels, assignees and reviewers on what the factory creates

## Context

Issues and PRs the factory creates carry no owner. `GitHubTracker.create_issue` adds only the queue label. A job started from an unassigned issue leaves it unassigned. The build agent's `gh pr create --draft` sets no labels, assignees or reviewers. In a shared repo, nobody can filter "my team's factory work". The goal: every issue and PR the factory creates carries the configured labels, assignees and reviewers, and an issue a job starts from gets the operator as assignee when it has none.

Decided with the user:
- The config lives in **new `[issues]` and `[pr]` tables**, not in `[tracker.github]`. `assignees` already means "pick filter" in `[run]` and "dashboard tab" in `[tracker.jira]`.
- **The engine sets PR owners after the agent opens the PR**, not the agent via `gh pr create` flags. That way a missing label can't fail the build.
- **One PR** for the whole issue, with **one end-to-end test** (standing rule: one test per change).

## Approaches considered (for the design doc)
- PR owners: (A, chosen) the engine runs best-effort `gh pr edit --add-*` in `_build_done`; (B) `build.md` tells the agent to pass the flags. Rejected: `gh pr create --label missing` fails the whole command, so it depends on the agent and a config typo could block the build. (A+B was dropped: redundant.)
- Config: (chosen) `[issues]` + `[pr]`; the issue's literal `[tracker.github]`/`[tracker.jira]` (rejected: collides with `[tracker.jira].assignees`); a single `[owners]` (rejected: issues and PRs couldn't differ).

## Design

### Config (`core/defaults.toml`, `core/templates/factory.toml`, `core/lib/modfactory/config.py`)
```toml
[issues]
labels = []        # added to every issue the factory opens, next to the queue label
assignees = []     # "@me" is the operator; or { github = ["@me"], jira = ["712020:..."] }

[pr]
labels = []
assignees = []     # GitHub logins; "@me" is the operator
reviewers = []     # users or "org/team"

[run]
assign_on_start = true   # a job started from an unassigned issue assigns the operator
```
- `[issues].assignees` takes a list or a table per tracker, read with `config.people_for(value, kind)` (`config.py:778`). Validation reuses `_per_tracker_problems` / `PEOPLE_CHECKS`, the same as `[run].assignees` (`config.py:975-983`). People differ per tracker (logins vs account ids).
- **(My call)** `[issues].labels` is a **plain string list that applies to every tracker**, or optionally a per-tracker table. It's validated with a plain non-empty-string-list check, **not** the login checks: `team:data` isn't a valid login. Unlike people, a plain list stays valid with two trackers. Reader: list → same for every kind; dict → `people_for`.
- `[pr].*` are plain string lists (PRs are always on GitHub). `[run].assign_on_start` is a bool. Add both to `TABLES` (`config.py:826`).
- `"@me"` everywhere, matching `[run].assignees`.

### Shared GitHub helpers (`core/lib/modfactory/service/gh.py`)
- `ensure_labels(names) -> list[str]`: one `gh label list --json name`, then `gh label create <name> --color ededed --description "..."` **without `--force`** for each missing one (#35). Returns warnings and never raises.
- `add_to(kind, number, labels, assignees, reviewers, create=()) -> list[str]`: `kind` is `issue` or `pr`. Calls `ensure_labels(create)`, **only for labels that come from `[issues]`/`[pr]` config** (the issue: "create a configured label only if it doesn't exist"). **(My call)** A `--label` flag value that doesn't exist is **not** created: it's skipped with `warn  label X doesn't exist on the repo; not added`, so a guessed team name never litters a shared repo. Then **one `gh <kind> edit N --add-label X` per item** (likewise `--add-assignee`, and `--add-reviewer` for PRs). Uses `check=False` and catches `Refused` (timeout). Each failure becomes a `warn  could not add label X to #N: <gh's first line>` entry. Separate calls mean one bad login doesn't drop the rest.
- Callers print the warnings to **stderr**, so stdout keeps only what the skill parses (the issue URL).

### Issues: defaults and flags
- `Tracker.create_issue(title, body, queue=False, labels=(), assignees=())` in `service/tracker/base.py`. Pass-through in `routing.py:170`.
- **GitHub** (`service/tracker/github.py`): `from_config` also keeps `people_for(cfg["issues"]["labels"/"assignees"], "github")`. `create_issue` creates the issue as today (queue label only), parses the number from the URL, then calls `gh.add_to("issue", n, defaults+labels, resolve(defaults+assignees))`. `"@me"` resolves via `self.operator()`, which handles `FACTORY_OPERATOR`. Duplicates are dropped.
- **Jira REST** (`jira.py:285`): after the create, add labels with `PUT /rest/api/3/issue/{key}` `{"update":{"labels":[{"add":x},...]}}` and the assignee with `PUT /rest/api/3/issue/{key}/assignee {"accountId": ...}`. `"@me"` resolves to `operator()`. Jira takes **one assignee**: use the first and warn if more are given. Both calls are best-effort and warn on failure.
- **Jira acli** (`jira_acli.py:182`): same semantics using acli's edit/assign subcommands. The builder checks `acli jira workitem edit --help` and `assign --help` for the exact flags. If acli can't do one, warn rather than fail.
- **CLI** (`cli/parser.py:171`, `cli/__init__.py:335`, `issues.py:116`): `issue create <title> --label L --assignee A`, both `action="append"`. Flags **add to** the `[issues]` defaults. Update the usage line at `parser.py:23`.
- Every existing caller (`scripted.py:176` verify follow-up, engine `report_problems` at `engine.py:330`, the `file` command at `cli/__init__.py:771`) keeps its signature and picks up the defaults automatically.
- **Skill** (`core/skill/SKILL.md` ~317-380): when the user names a team or a person for a new issue, pass `--label` / `--assignee`. **(My call)** Don't invent strings. For a team, pick the matching label from `gh label list` (on Jira, use the label they said). For a person, use the login or account id they gave, or one found in the repo's assignable users or the Jira people search. If nothing clearly matches, ask the user instead of guessing.

### Assign on start (`core/lib/modfactory/queue.py:70` `Queue.create`)
- After the gates pass and the job is saved: if `cfg["run"]["assign_on_start"]` and `not issue.get("assignees")`, call `tracker.of(key).assign(key, operator)`. Best-effort; a warning goes through `self.say("note: ...")`.
- **(My call)** If the operator can't be resolved (e.g. a workflow `GITHUB_TOKEN` without `FACTORY_OPERATOR`, where `gh api user` is refused), skip with one note. Job creation never fails because of this. When `FACTORY_OPERATOR` names a bot, the bot is assigned: that's what was configured. The docs say the default is on and how to turn it off.
- New `Tracker.assign(key, login) -> str | None` (returns a warning or None). GitHub: `gh issue edit N --add-assignee <login>`. Jira: the assignee PUT (REST) or acli assign.
- `GitHubTracker.issue()` (`github.py:62`) adds `assignees` to its `--json` fields. Jira's `issue()` already returns `assignees` (`jira.py:196`).

### PR owners (`core/lib/modfactory/engine.py` `_build_done`, ~line 747-771)
- In the `if not job["pr"]:` branch, right after the PR number is set, call `self.gh.add_to("pr", job["pr"], pr.labels, resolve(pr.assignees), pr.reviewers)` and `self.say` each warning as `note: ...`. This runs once per PR. A follow-up round resets `job["pr"]` (`engine.py:193`), so its new PR gets the owners too.
- `"@me"` resolves to the operator's GitHub login. Use the GitHub tracker's `operator()` when there is one, else `gh api user`.
- The revert PR (`scripted.py` `_revert_pr`): after `gh pr create`, apply the same owners to the number parsed from the URL.
- `build.md` is unchanged. The agent doesn't need to know.

### Doctor
- **GitHub tracker `doctor`** (`github.py:275`): for `[issues].labels`, `warn` on any that are missing ("created on first use"). For each assignee login (with `@me` resolved), `gh api repos/{owner}/{repo}/assignees/<login>` (204 means OK, 404 means `warn` not assignable).
- **Jira `doctor`** (`jira.py:581`, `jira_acli.py:284`): check that each `[issues]` assignee account id resolves (`GET /rest/api/3/user?accountId=`); warn if not.
- **PR checks** go where `install.doctor` (`install.py:366`) runs GitHub checks: missing `[pr].labels` → warn; assignees → same assignable check; reviewers: a user must have write permission (`collaborators/<login>/permission`), and `org/team` must resolve (`gh api orgs/<org>/teams/<slug>`). If anything is configured, check that the operator has at least `triage` on the repo; otherwise warn that labels and assignees can't be set.
- Every new doctor result is `warn`, never `fail`: setting owners is best-effort.

### Docs
- `site/docs/configuration.html` (`[issues]`, `[pr]`, `[run].assign_on_start`), `site/docs/cli.html` (`--label`, `--assignee`), `site/docs/configuration-trackers.html` (Jira: one assignee, account ids).

## The one test (`tests/test_issue_commands.py` or a new `tests/test_owners.py`)
An end-to-end test with the `world` fixture and the stub gh. Config: `[issues] labels=["team:data"] assignees=["@me"]`, `[pr] labels=["team:data"] reviewers=["acme/data"] assignees=["ghost"]`.
1. `mfactory issue create "X" --queue --label extra` (with `extra` already on the repo) → the issue has `factory`, `team:data` and `extra`, and is assigned to the stub user. `team:data` was created through `label create` **without `--force`**.
2. `create` a job for an unassigned queued issue → the issue is now assigned to the operator.
3. Drive the build to `done` → the PR has label `team:data` and reviewer `acme/data`. The stub is told to fail `pr edit <n> --add-assignee ghost`, and the build still lands; the failure shows up as a note.

Stub changes (`tests/stub_gh.py`): `issue edit --add-assignee`, `pr edit --add-label/--add-assignee/--add-reviewer` (store `assignees` and `reviewRequests` on the record), and `issue create` without `--label` keeps working. `fail` already supports a prefix match for the skipped-call path.

## Branch & shipping
- Branch from `master` (we're on `fix/doctor-skip-checks` now) using the `open-pr` skill. Title: `feat: set team labels, assignees and reviewers on factory issues and PRs`. Body links #230.
- Save this design to `docs/superpowers/specs/2026-11-29-owners-design.md` in the same PR.

## Verification
- `make test` (or `pytest tests/`), plus the new test.
- `pyright` (the repo has `pyrightconfig.json`).
- Manually in a scratch repo: set `[issues]` and `[pr]`, run `.factory/bin/mfactory doctor` to see the new warnings, then `mfactory issue create "probe" --label team:x --assignee @me` and confirm in `gh issue view`. Close the probe issue afterwards.
