# Configuration reference

A project edits one folder at the root of the repository, `factory/`:

- **`factory/pipes/`**: the pipes, the project's pipelines, as YAML files. Each
  declares the steps a job goes through and where each outcome leads.
  `mfactory install` writes the default pipe to `factory/pipes/default.yaml`. A
  JSON Schema, `.factory/schema/pipe.schema.json`, says what a file may contain.
- **`factory/factory.toml`**: everything else: the project, the checks, the
  tools, the models, the tracker. It holds what your project changes; the rest
  comes from the factory's defaults in `.factory/defaults.toml` and from each
  tool's adapter in `.factory/adapters/`.

A project set up before `factory/` has `factory.toml` at its root. That still
works; `.factory/bin/mfactory migrate layout` moves it into `factory/` (with git
history), and `doctor` warns until then.

`factory.toml` merges over the defaults key by key, and a pipe that
`extends` another merges over it the same way. To change one value you write
only that value. The pipeline examples on this page show only the keys that
change: edit them in place in `factory/pipes/default.yaml`.

```yaml
pipes:
  default:
    steps:
      review:
        on: { CHANGES: { max: 3 } }   # the other edge of review, and its target, stay as they are
```

After a change:

```bash
.factory/bin/mfactory sync          # rewrite the generated agent files
.factory/bin/mfactory doctor        # check the result
```

To see what is in effect:

```bash
.factory/bin/mfactory config show   # every setting and which file set it
.factory/bin/mfactory graph         # the default pipeline; --pipe NAME for another
.factory/bin/mfactory pipes list   # every pipeline, its file and its steps
.factory/bin/mfactory models        # the model and effort of every agent, per tool
.factory/bin/mfactory skills        # project, user and plugin skills, and who reads them
```

A mistake is reported with the file and the key to fix, and nothing runs until it is fixed:

```text
mfactory: the configuration has 3 problem(s):
  - factory/pipes/hotfix.yaml: pipes.hotfix.steps.gate.on.FAIL.max must be at least 0 (got -1)
  - factory/pipes/default.yaml (pipe "default"): steps.review.on.CHANGES points at unknown step "biuld". Steps: intake, ask-author, spec, ...; end states: done, failed, rejected
  - [models.claude].build.effort = "extreme" is not an effort level claude documents. Known: low, medium, high, xhigh, max
```

## Contents

- [Project, tools and run](#project-tools-and-run)
- [Checks](#checks)
- [Pipes: YAML files](#pipes-yaml-files)
- [The pipeline: steps](#the-pipeline-steps)
- [Loop limits](#loop-limits)
- [Who merges](#who-merges)
- [Optional steps](#optional-steps)
- [Adding a step](#adding-a-step)
- [Human steps](#human-steps)
- [Validation after merge or deploy](#validation-after-merge-or-deploy)
- [Fixing after the merge](#fixing-after-the-merge)
- [Reviewers and surfaces](#reviewers-and-surfaces)
- [Models and effort](#models-and-effort)
- [Project skills](#project-skills)
- [Tracker: a Jira board](#tracker-a-jira-board)
- [Planner](#planner)
- [Telemetry](#telemetry)
- [Labels, paths and ports](#labels-paths-and-ports)

## Project, tools and run

```toml
schema = 1

[project]
description = "Invoicing app for small clinics. Not a general accounting tool."
base_branch = "main"
merge_method = "squash"

[tools]
enabled = ["claude", "cursor"]

[run]
concurrency = 3
```

| Key | Default | Meaning |
| --- | --- | --- |
| `schema` | `1` | The version of this file's format. A release that needs another schema is skipped until this number matches. |
| `[project] description` | `""` | What the project is for and what does not belong in it. Intake judges issues against it. |
| `[project] base_branch` | `"master"` | Jobs branch from `origin/<base_branch>` and merge into it. |
| `[project] merge_method` | `"squash"` | `merge`, `squash` or `rebase`. With `squash`, the pull request title becomes the commit on the base branch. |
| `[project] pr_title` | `""` | Example pull request title, such as `feat: add CSV export [ABC-123]`. The builder uses this shape instead of the spec title. Empty means the spec title. The script does not fill placeholders. |
| `[project] pr_title_pattern` | `""` | Regular expression the whole title must match (`fullmatch`). Empty means no check. `done` refuses a `READY` build whose title does not match. |
| `[project] issue_link` | `"refs"` | How the pull request body links the issue. `"refs"`: the first line is `Refs #<issue>`, and the issue stays open after the merge until someone runs `mfactory close issue`. `"closes"`: the first line is `Closes #<issue>`, and GitHub closes the issue when the pull request merges. |
| `[project] branch_prefix` | `"factory/"` | Concatenated with the job id. Include the slash: `feature/` names the branch `feature/001-add-dark-mode`. A revert branch is the prefix plus `revert-` and the job id. |
| `[project] branch_pattern` | `""` | Regular expression the whole branch name must match (`fullmatch`). Empty means no check. The factory checks the name when it chooses the branch, before creating it. A job already on disk keeps the branch stored in its `job.json`. |
| `[tools] enabled` | `["claude"]` | The tools to write agent files for: `claude`, `cursor`, `codex`. |
| `[tools.claude] stop_hook` | `false` | Run the checks when the build agent stops, and send it back to work if they fail. Claude Code only. |
| `[tools.claude] resume_builder` | `false` | In later rounds, wake the job's builder with SendMessage instead of starting a new one, so it keeps what it read. It is resumed only by the session that started it and only while its model and effort are unchanged. Claude Code only. |
| `[tools.claude] agent_tools` | `["all"]` | Claude Code tools every agent may use. `["all"]` gives every tool the session has, plugin and MCP tools included. See [Tools](#tools). |
| `[tools.claude] cost` | `true` | Work out each job's cost from Claude Code's transcripts. Other tools record no cost. |
| `[tools.claude] plan_usage` | `true` | Record the plan limits Claude Code's `/usage` shows (Session 5hr and Weekly 7 day). `sync` sets `statusLine` in `.claude/settings.local.json` to `.factory/bin/mfactory statusline`, which saves the limits to `~/.mfactory/plan-usage.json` and then runs your own status line, so the footer looks as before. A status line already in that file is kept and run with `--then`; `false` or `uninstall` puts it back. The dashboard then shows Session and Weekly cards, and Cost by step can switch to plan usage per step: the weekly and 5-hour points used between the start and end of each agent step, and the step's share of this machine's Claude Code usage over 7 days. Both are approximate: other sessions and jobs running at the same time count too, and the status line only refreshes while a session is open. With an API key there are no limits to record, and the panel shows dollars. |
| `[tools.codex] intake_shell` | `false` | Let the Codex intake agent run commands. See [Design notes](design.md#limiting-intake). |
| `[run] concurrency` | `3` | Jobs this project works on at once. A job waiting for a person, or being validated after merge, does not count. |
| `[workspace] concurrency` | `3` | `new` and `resume` rows kept across every project when this factory runs `workspace queue`. `workspace.toml` or `--concurrency` overrides it. A project's `factory.toml` cannot. |
| `[run] pipe` | `""` | The pipeline a job runs when it is started without `--pipe`. Empty: the only pipeline, or `/mfactory run` asks. See [Pipes: YAML files](#pipes-yaml-files). |
| `[run] pick` | `"all"` | Which labeled issues `queue` offers as new jobs. `"mine"` means the issues the operator (the `gh` user) opened or is assigned to. Issues it filters out are not listed. Jobs that already exist keep running, and `/mfactory run <n>` still runs any labeled issue. |
| `[run] report_problems` | `false` | Open a GitHub issue when a job escalates (a step's `max` is reached, or build, approve or verify hands it to a person). One issue per job, without the queue label so the factory does not pick it up. |
| `[run] authors` | `[]` | Also offer issues these logins opened. `"@me"` is the operator. Once `authors`, `assignees` or `pick = "mine"` names anyone, an issue is offered only if its author or one of its assignees is named. |
| `[run] assignees` | `[]` | Also offer issues assigned to these logins. `"@me"` is the operator. |
| `[run] assign_on_start` | `true` | A job started from an issue with no assignee assigns the operator to it. An issue that already has an assignee is left alone. A token whose user cannot be read (a workflow `GITHUB_TOKEN` without `FACTORY_OPERATOR`) skips it with a note. Set `false` to never assign. |

`pr_title` is what the agents are shown. `pr_title_pattern` is what the script
checks. Either may be set alone. The check runs for every merge method. When
the issue lacks a value the title needs, such as a ticket key, intake returns
`NEEDS-INFO` and asks. It does not invent one. After changing either key, run
`mfactory sync` so the build and intake agents see it.

```toml
[project]
pr_title = "feat: add CSV export [ABC-123]"
pr_title_pattern = '^(feat|fix|perf|refactor|chore|docs|test|ci|build|revert)(\(.+\))?!?: .+ \[[A-Z]+-\d+\]$'
```

`issue_link` decides who closes the issue. The factory never closes an issue
on its own. With `"refs"`, the issue stays open through every step after the
merge (verify, or a human step on the merge step's `MERGED` edge), and a person
closes it with `mfactory close issue <job>` (add `--not-planned` for a job that
will not ship). `done` refuses a `READY` build whose body does not start with
`Refs #<issue>`, or that puts a closing keyword (close, fix, resolve) next to the
issue number. With `"closes"`, GitHub closes the issue on merge, and `doctor`
warns when a step runs after the merge, because that step would see a closed
issue. `mfactory close job <job>` is separate: it ends the job as `done` from any
step and leaves the issue alone. When the work merged in a pull request the factory did not
open (say, from a renamed branch), `mfactory close job <job> --merged <pr>`
records that pull request and its merge on the job; it refuses a pull request
that is not merged. After changing `issue_link`, run `mfactory sync`.

`mfactory move <job> <step> [note]` puts an unfinished job at any enabled step,
whatever the edges say, and records `MOVED-BY-HAND` in its history. It clears
the counted repeats (so an edge `max` that escalated the job starts again) and
a failed gate, so a move to `build` starts a new round. A note is saved as
`feedback-<k>.md`, like the words of a reply, so every later agent reads it. It
refuses a finished job, an end state (`close job` ends a job as `done`), a step
that is switched off, and `merge` or `verify` without a pull request (and, for
`verify`, without its merge).

`branch_prefix` is concatenated with the job id, so the slash belongs in the
prefix. `branch_pattern` is checked when the factory chooses the name, before
it creates the branch. A job already on disk keeps the branch stored in its
`job.json`. A revert branch is the same prefix plus `revert-` and the job id,
and the pattern has to match that name too.

```toml
[project]
branch_prefix = "feature/"
branch_pattern = '^(feature|fix|chore|docs|test|hotfix)/[A-Za-z0-9._-]+$'
```

## Checks

```toml
[checks]
commands = ["npm ci --prefer-offline", "npm run lint", "npm test -- --run"]
timeout_minutes = 30
```

The commands run in order in the job's worktree with `bash -c`. The first one
that exits non-zero stops the run and fails the step. They run at the `gate`
step, and again in the `merge` step after the base branch is merged in, when
that step is on. The working directory stays that worktree. Each command gets
`FACTORY_CHECKOUT`, the main checkout where the factory is installed, and
`FACTORY_JOB`, the job id. `mfactory checks` runs in the current directory,
which may be a subdirectory or a job worktree. `FACTORY_CHECKOUT` is still
the main checkout. That command has no job, so `FACTORY_JOB` is unset.

A command must not rewrite files: use `prettier --check`, not
`prettier --write`.

The checks also fail any branch that touches a protected path, whatever the
commands say. See [Labels, paths and ports](#labels-paths-and-ports).

Run them yourself in any checkout with `.factory/bin/mfactory checks`.

## Pipes: YAML files

Each `.yaml` or `.yml` file in `factory/pipes/` (`[paths].pipes` names another
folder) declares one or more pipes under `pipes:`, by name:

```yaml
# yaml-language-server: $schema=../../.factory/schema/pipe.schema.json
pipes:
  hotfix:
    description: Small fixes, straight from intake to build
    extends: default          # start from another pipe; factory:default is the built-in one
    start: intake             # the step a new job starts in
    escalate_to: escalated    # the enabled human step a job goes to when an edge's max is reached
    steps:
      spec: { enabled: false, skip: DONE }
      approve: { enabled: false, skip: APPROVE }
```

| Key | Meaning |
| --- | --- |
| `description` | What the pipe is for. `/mfactory run` shows it when it asks which pipe to use. |
| `extends` | Another pipe of the project, or `factory:default`. Its steps, `start` and `escalate_to` come first; this pipe's keys merge over them, step by step and key by key. Without `extends` a pipe is complete as written. |
| `start` | The step a new job starts in. Required unless the pipe extends one that has it. |
| `escalate_to` | The enabled human step a job goes to when a loop limit is reached. Required unless inherited. |
| `steps` | The steps, by name. See [The pipe: steps](#the-pipe-steps). |

**The schema.** `.factory/schema/pipe.schema.json` (also
`mfactory pipes schema`) is a JSON Schema (draft 2020-12) of a pipe
file: every key, which keys each step type takes, and the shape of an edge. The
first line of `factory/pipes/default.yaml` points an editor's YAML language server
at it, so keys complete and typos are underlined as you type. The factory checks
every file against it before anything runs, then checks each pipe's graph:
every edge leads to a step, every step can be reached, and every loop has a
`max` or a person in it. A YAML key given twice in one mapping is an error.
Only `true` and `false` are booleans, so `on:` and `no` stay words.

**Which pipe a job runs.** A job keeps the pipe it was created with
(`pipeline` in its `job.json`; jobs from before pipes run `default`):

1. `/mfactory run <n> --pipe NAME`, or `mfactory create <n> --pipe NAME`.
2. Otherwise `[run].pipe` in `factory/factory.toml`.
3. Otherwise the only pipe, when there is one.
4. Otherwise `create` refuses and lists the pipes, and `/mfactory run` asks
   you which one the new jobs run. `mfactory pipes list --json` says
   whether it has to ask (`"ask": true`).

```toml
[run]
pipe = "default"   # the pipe a job runs when it is started without --pipe
```

**Agents.** A step of another pipe shares the default pipe's agent when
the two steps differ only in their edges. A step with its own instructions,
role, skills, rules, tools or models gets its own agent, `mfactory-<pipe>-<step>`.
Its model table key is `<pipe>-<step>`, which starts from the entry of the
plain step name. The step's own `models` wins over both.

**From `[steps.*]` in `factory.toml`.** Older projects changed the pipe in
`factory.toml`. Those `[steps.*]` tables, and `[run].start` and
`[run].escalate_to`, still override the default pipe, and `doctor` says so.
`.factory/bin/mfactory migrate pipes` writes the result to
`factory/pipes/default.yaml` and removes them from `factory.toml`.

```text
mfactory pipes list             every pipe, its file and its steps
mfactory pipes show NAME        one pipe after extends, as YAML
mfactory pipes validate         check every file against the schema and the graph rules
mfactory pipes schema           print the JSON Schema
mfactory graph --pipe NAME      one pipe, a line per step
mfactory migrate pipes          [steps.*] in factory.toml to factory/pipes/default.yaml
mfactory migrate layout         factory.toml at the root into factory/
```

**From 0.32.0.** 0.32.0 kept the pipes in `pipelines/` at the root, under a
`pipelines:` key, with `[run].pipeline` and `[paths].pipelines`. All of that
still loads, and `pipelines` and `--pipeline` still work as aliases on the
command line. `doctor` lists what still uses the old names, and
`.factory/bin/mfactory migrate layout` moves `factory.toml` and the pipe files
into `factory/` (with git history) and renames the keys.

## The pipeline: steps

Each step is a mapping under `steps:` with a `type` and an `on` mapping that says
where each outcome leads:

```yaml
pipes:
  default:
    steps:
      gate:
        type: checks
        on: { PASS: review, FAIL: { to: debug, max: 2 } }
```

An edge is a step name, or `{ to: <step>, max: <n> }`. The end states are
`done`, `rejected` and `failed`.

| Type | What happens | Outcomes |
| --- | --- | --- |
| `agent` | One agent does the step and writes one file. Its first line is the outcome. | Fixed for the built-in steps (below); yours for a step you add. |
| `checks` | The script runs `[checks].commands`. | `PASS`, `FAIL` |
| `review` | Every reviewer the job needs runs in parallel. | `PASS` if all pass, else `CHANGES` |
| `human` | The script asks a person and parks the job. | Whatever you name in `on` |
| `merge` | When the step is on, the script merges the base branch in, runs the checks, and merges the pull request. It ships off. | `MERGED`, `FAILED` |
| `verify` | The script, and optionally an agent, check the merged change. | `PASS`, `FAIL`, `BLOCKED` |

The built-in agent steps:

| Step | Writes | Outcomes |
| --- | --- | --- |
| `intake` | `intake.md`: is it worth building, at what scope, how risky, which surfaces | `ACCEPT`, `NEEDS-INFO`, `REJECT` |
| `spec` | `spec.md`: what to build and how to tell it works | `DONE` |
| `build` | Code on the job's branch, a draft pull request, `build.md` | `READY`, `BLOCKED` |
| `debug` | `round-N/debug-K.md`: why the checks fail | `FOUND`, `UNKNOWN` |
| `approve` | `decision.md`: ready to merge, or ask a maintainer | `APPROVE`, `ESCALATE` |

Keys every step takes:

| Key | Meaning |
| --- | --- |
| `type` | One of the types above. |
| `on` | The edges. Every outcome the step can return needs one. |
| `enabled` | `false` switches the step off. Jobs pass through it as if it had returned `skip`. |
| `skip` | The outcome a switched-off step counts as. |

`mfactory doctor` and every other command refuse a pipeline in which an edge
points at a step that does not exist, an outcome has no edge, a step cannot be
reached from the start, or a loop has no `max` on any of its edges and no
human step in it.

## Loop limits

A `max` on an edge is how many times in a row a step may send a job that way.
The count starts again when the step returns a different outcome.

```yaml
pipes:
  default:
    steps:
      intake:
        on: { NEEDS-INFO: { max: 2 } }   # times intake may ask the author
      gate:
        on: { FAIL: { max: 2 } }   # builder attempts to fix failing checks
      review:
        on: { CHANGES: { max: 2 } }   # review rounds that may ask for changes
      spec-approval:
        on: { CHANGES: { max: 3 } }   # spec revisions a person may ask for
```

Those are the defaults. When a limit is used up, the job goes to the
`escalated` step, a maintainer is asked, and the reason names the edge:

```text
[steps.gate].on.FAIL max = 2 reached
```

The script counts and enforces the limits; no prompt does. A maintainer's
feedback on an escalated job starts every count again.

Writing an edge as a bare step name changes only its target and keeps the
default `max`:

```yaml
pipes:
  default:
    steps:
      review:
        on: { CHANGES: rework }   # still max = 2
        # on = { CHANGES = { to = "rework", max = 5 } }   # to change both
```

## Who merges

By default the factory does not merge. `approve` leads to `ready-to-merge`,
which marks the pull request ready, labels the issue `needs_human`, and waits
without holding a slot. The merge step stays off. Its `MERGED` edge still says
what happens after a person merges, including when that step is off:

```yaml
pipes:
  default:
    steps:
      ready-to-merge:
        type: human
        who: maintainer
        ask: "approved: merge it yourself"
        shows: decision.md
        pr_ready: true
        on: { FEEDBACK: { to: build, max: 3 }, REJECT: rejected }
      merge:
        enabled: false
        skip: MERGED
```

That wait does not sync the base branch or run the checks again. Branch
protection is the gate before the person merges. The comment tells them that
merging continues the job.

To let the factory merge, turn the step on, point `approve` at it, and switch
`ready-to-merge` off. Enabling the merge step alone leaves it unreachable, and
leaving `ready-to-merge` on after retargeting `approve` does the same:

```yaml
pipes:
  default:
    steps:
      approve:
        on: { APPROVE: merge }
      ready-to-merge:
        enabled: false
        skip: REJECT
      merge:
        enabled: true
```

Do that only when a merge to the base branch does not publish a release. The
script then syncs the base branch, runs the checks again, and merges.

## Optional steps

`spec-approval`, `debug`, `ready-to-verify` and `verify` ship with
`enabled = false`. The merge step does too; turning that one on is the block
above, not a single key.

```yaml
pipes:
  default:
    steps:
      spec-approval:   # a maintainer approves spec.md before anything is built
        enabled: true
      debug:   # after failing checks, a debugger finds the cause before the builder retries
        enabled: true
      ready-to-verify:   # wait until a person says the deploy is live
        enabled: true
        who: operator
      verify:   # check the change after it is merged or deployed
        enabled: true
        commands: ["npm run test:smoke"]
```

The debugger changes no code. It writes what fails and why to
`round-N/debug-K.md`, and the next builder reads it. With the debugger off,
failing checks send the job straight back to the builder.

## Adding a step

Add a block and point one edge at it.

```yaml
pipes:
  default:
    steps:
      docs:
        type: agent
        instructions: Update docs/ for the change on this branch.
        on: { DONE: gate }
      build:
        on: { READY: docs }
```

`mfactory sync` writes a `mfactory-docs` agent. It works in the job's worktree,
commits what it changes to the job's branch, and writes `docs.md`, whose first
line is `STATUS: DONE`. The outcomes of your step are the names you give in
`on`.

A long task can live in a file instead of, or as well as, `instructions`.
`instructions_file` is a path from the repo root. The agent reads it after
`step.md`. A missing file, or a path that leaves the repo, fails `mfactory
sync`. Only a custom step can set it. This does not change `schema`.

```yaml
pipes:
  default:
    steps:
      docs:
        type: agent
        instructions_file: docs/docs-step.md
        on: { DONE: gate, SKIP: gate }
```

```yaml
pipes:
  default:
    steps:
      license-check:
        type: agent
        instructions: "List every new dependency and its licence. FLAG if any is not MIT, BSD or Apache-2.0."
        on: { CLEAR: review, FLAG: escalated }
```

Keys of an `agent` step:

| Key | Meaning |
| --- | --- |
| `instructions` | What the agent must do. A step you add needs this or `instructions_file`. |
| `instructions_file` | A file in the repo, read after `step.md`. Path from the repo root. The file must exist. Custom steps only. |
| `writes` | The file it writes in the job folder. Default: `<step>.md`. |
| `context` | Project facts added to the agent's prompt, such as where things live. Works on built-in steps too. |
| `skills` | Skills this agent reads: a project skill, `user:name`, `plugin:skill`, or `all`. |
| `rules` | Instruction files this agent reads: `AGENTS.md`, `CLAUDE.md`, a rule path, `user:CLAUDE.md`, or `all`. |
| `tools` | Claude Code tools this agent may use. Replaces `[tools.claude] agent_tools`. See [Tools](#tools). |
| `port` | `true` gives the agent a port number for a dev server. |
| `models` | Model and effort by tool, like one `[models.<tool>]` entry: `model`, `effort`, and `low`, `medium`, `high`. Wins over `factory.toml`. See [Models and effort](#models-and-effort). |
| `role` | Use a built-in step's prompt under another name: `intake`, `spec`, `build`, `debug` or `approve`. |

Give the step a model if the default does not suit it:

```toml
[models.claude]
docs = { model = "haiku", effort = "low" }
```

## Human steps

A human step posts a comment where the person will see it (the pull request if
there is one, otherwise the issue), labels the issue, and parks the job. It
holds no slot while it waits.

Adding a person's approval, then letting the factory merge. The merge step
has to be on, or the job skips it:

```yaml
pipes:
  default:
    steps:
      release-approval:
        type: human
        who: maintainer
        ask: approve the release
        shows: decision.md
        on: { APPROVE: merge, CHANGES: { to: build, max: 2 }, REJECT: rejected }
      approve:
        on: { APPROVE: release-approval }
      ready-to-merge:
        enabled: false
        skip: REJECT
      merge:
        enabled: true
```

| Key | Default | Meaning |
| --- | --- | --- |
| `who` | `"maintainer"` | Who may reply on GitHub. `author`: the issue's author (the operator may also reply). `maintainer`: anyone with write access. `operator`: only the signed-in user running the factory. A list of logins, such as `["ada", "grace"]`: only those accounts. The operator is not added to the list. |
| `replies` | `"any"` | `any`: a GitHub comment from someone `who` allows, or `mfactory answer`. A plain comment, one that is not a `/mfactory` command, gets an answer from the responder agent (see below). `commands`: the same, but plain comments are ignored, except as the answer on a step with `ANSWER`. `tool`: ignore GitHub comments. Only `mfactory answer` counts. |
| `ask` | | The heading of the comment. |
| `shows` | | A file from the job folder to include in the comment, such as `spec.md`. |
| `pr_ready` | `false` | Mark the draft pull request ready for review when asking. The comment then says that merging the pull request continues the job. |

The person replies in their coding tool:

```text
/mfactory approve 12
/mfactory changes 12 Use the existing Money type instead of a new one.
/mfactory reject 12 Out of scope for this quarter.
```

or with a comment on the issue or pull request, without the number:

```text
/mfactory changes Use the existing Money type instead of a new one.
```

`mfactory answer` is the person running the factory. `who` does not filter it.
With `replies = "tool"`, the question says a comment does not count, and the
commands in it include the issue number.

The word after `/mfactory` is the outcome's name in lower case, so a step with
`on = { SHIP = "merge", HOLD = "build" }` takes `/mfactory ship` and
`/mfactory hold <what to change>`.

- Words given with a reply are saved as `feedback-<k>.md` in the job folder.
  The next agent is told to act on them, and every later agent step is told to
  read all of them.
- `REJECT` ends the job as `rejected`. It needs a reason.
- On a step with an `ANSWER` outcome, such as `ask-author`, any comment from
  the author counts as the answer.
- Comments from anyone else are ignored, and so are comments from bot
  accounts (logins ending in `[bot]`). With `replies = "tool"`, every comment
  is ignored.
- Merging the job's pull request by hand continues the job from the merge
  step's `MERGED` edge, including when that step is off. On the default path
  this does not sync the base branch or run the checks again.

### Plain comments get an answer

On a step without `ANSWER`, a plain comment from someone `who` allows, such as
"why a weekly window?" or "please also handle empty input", starts the
`mfactory-responder` agent. It reads the comment, the job folder and the pull
request, and writes `respond-<k>.md`. The factory posts its reply on the same
thread, headed `### Factory: response`. The agent decides what the comment is:

- `ANSWERED`: a question or a remark. The job keeps waiting, so the person can
  comment again, and each new comment gets its own answer.
- `CHANGES` or `FEEDBACK`, when the step has that outcome: a change request.
  The person's words go to `feedback-<k>.md` as with `/mfactory changes`, and
  the job moves on that edge.

The responder never approves, rejects or merges: those still take
`/mfactory approve`, `/mfactory reject` or a merge. A comment that starts with
`/mfactory` but names no outcome of the step is ignored, not answered. Each
comment is kept as quoted data in `comment-<k>.md` in the job folder. The
responder's model is `[models.<tool>].responder`. For Claude Code the default
is Sonnet at medium effort. Set `replies = "commands"` on a step to switch
the responder off there. With a Jira board, a comment followed by a card
moved to the wrong column waits for the right move instead of being answered.

### Watching for comments

Comments are read when the factory runs. To have them picked up while you do
something else, type `/mfactory watch` in your coding tool. It runs
`mfactory watch` in the background, which checks the queue every 60 seconds
(`--every SECONDS`, at least 15) and stops as soon as there is work: a reply or
plain comment on a waiting job, a pull request merged by hand, or a new issue.
The orchestrator then runs `/mfactory run` and starts watching again. Waiting
costs no model calls. Each check is one queue call to the tracker, plus the
comments of each waiting job.

Every reply is recorded where the question was asked, whether it came from the
coding tool, a comment or a card move. The factory posts a short comment
before the job moves on, so the issue or pull request tells the whole story:

```text
### 🤖 Factory: reply recorded

Changes requested by @ada at `spec-approval`:

> Check only the last 7 days.

Next step: `spec`.

Posted by modular-factory 0.47.0 for @ada · job `007-some-title`, step `spec-approval`
```

A comment the factory writes about a job starts with `### 🤖 Factory:` and ends with a
footer like that one. The footer names the factory version, the person running
the factory and the job, so a comment posted under their own login is still
plainly the factory's.

The person's words are quoted only when they came from the coding tool. Words
from a comment are already on the thread. A rejection is not recorded twice:
the `rejected` comment already names who rejected the job and why.

### Status comment

On GitHub each job also gets one status comment on its issue. The factory edits
it at every move instead of posting a new one, so the issue always shows where
the job is. It is a checklist of the pipe's main path, with the step the job is
at in bold, since when, and who it waits for when it is a human step:

```text
### 🤖 Factory: status — spec-approval
- [x] intake — ACCEPT
- [x] spec — DONE
- [ ] **spec-approval** ⏳ waiting for a maintainer since 2026-11-29 13:03 UTC
- [ ] build
- [ ] gate
- [ ] review
- [ ] approve
- [ ] ready-to-merge

Job: `007-add-export` · Pipe: `default`
```

A job in a side step such as `ask-author` or `debug` gets a line under the list
naming it. A finished job shows `done`, `rejected` or `failed`, with the reason.
The comment is made when the job starts. If someone deletes it, the next move
posts a new one. It is never taken for a question, and agents do not read it in
`issue.md`. Jira shows the step as the card's column, so it gets no status comment.

## Validation after merge or deploy

`ready-to-verify` sits between merge and verify. It ships off, so a merge still
lands on verify. Turn it on when a person has to say the deploy is live and
nothing the factory runs can tell. `who` and `replies` are the same keys as any
human step. `/mfactory verify` then runs verify. `/mfactory reject` ends the job.

```yaml
pipes:
  default:
    steps:
      ready-to-verify:
        enabled: true
        who: operator
      verify:
        enabled: true
        after: merge
        agent: true
        url: "https://app.example.com"
        commands: ["test \"$(curl -fsS \"$FACTORY_DEPLOY_URL/health\")\" = ok"]
```

A script that can see the deploy leaves `ready-to-verify` off and uses `wait`:

```yaml
pipes:
  default:
    steps:
      verify:
        enabled: true
        after: deploy
        wait: scripts/wait-for-deploy.sh
        commands: ["npm run test:smoke"]
        agent: true
        url: "https://staging.example.com"
        on_failure: revert-pr
```

| Key | Default | Meaning |
| --- | --- | --- |
| `after` | `"merge"` | `merge`: validate the merge commit straight away. `deploy`: first run `wait` until it exits 0. |
| `wait` | `""` | For `after = "deploy"`: a command that exits 0 once the merge commit is live. It is run again every 15 seconds until `timeout_minutes`. |
| `timeout_minutes` | `20` | How long to wait for the deploy before the step fails. |
| `commands` | `[]` | Commands run in a clean checkout of the merge commit. All must exit 0. `[checks] timeout_minutes` limits them. |
| `agent` | `false` | After the commands pass, a verifier agent checks the spec's acceptance criteria and its `## Verify after deploy` section against the running result and writes `verify.md`. |
| `url` | `""` | Where the deployed result is, passed to the commands and the agent. |
| `retries` | `1` | How many times to run failing commands again before the step fails. |
| `on_failure` | `"comment"` | What to do when validation fails, below. |

The commands and `wait` get `FACTORY_CHECKOUT`, `FACTORY_JOB`,
`FACTORY_MERGE_SHA`, `FACTORY_PR` and `FACTORY_DEPLOY_URL`. The working
directory is a clean checkout of the merge commit. `FACTORY_CHECKOUT` is the
main checkout, so a command can read a job file that the worktree does not
contain:

```toml
[checks]
commands = [
  "npm test",
  "test -s \"$FACTORY_CHECKOUT/.factory/jobs/$FACTORY_JOB/spec.md\"",
]
```

The same variable is set for `wait`. A token that is not on the merge commit
stays in the main checkout:

```bash
test "$(curl -fsS -H "Authorization: Bearer $(cat "$FACTORY_CHECKOUT/.factory/smoke-token")" \
  "$FACTORY_DEPLOY_URL/version")" = "$FACTORY_MERGE_SHA"
```

A minimal `wait` script:

```bash
#!/usr/bin/env bash
# Exits 0 once the deployed version is the merge commit.
test "$(curl -fsS "$FACTORY_DEPLOY_URL/version")" = "$FACTORY_MERGE_SHA"
```

When verify is on, the spec must include `## Verify after deploy`: what to run
or look at once the change is live. The verifier reads that section. The script
does not turn those lines into commands.

`VERIFY: PASS` ends the job at `done`. `VERIFY: FAIL` ends it as `failed` after
`retries`. `VERIFY: BLOCKED` means the environment could not be reached. The
job goes back to `ready-to-verify` and waits for `/mfactory verify` again. The
fourth `BLOCKED` in a row goes to `escalated`. `BLOCKED` does not comment as a
failure, open an issue, or open a revert pull request. If `ready-to-verify` is
off, there is nobody to ask, so `BLOCKED` fails the job through `on_failure`
instead of running verify again.

A project that replaces `steps.verify.on` must keep an edge for `BLOCKED`.
The default is `{ to = "ready-to-verify", max = 3 }`.

When validation fails the job ends as `failed`, and:

| `on_failure` | What the factory does |
| --- | --- |
| `comment` | Comments on the pull request with what failed. |
| `issue` | Also opens a new `factory` issue that links the job and the output, so the factory fixes it in a new job. |
| `revert-pr` | Also opens a draft pull request that reverts the merge, for a person to merge. The factory never merges a revert. |

The factory never deploys. A job being validated holds no slot, so a slow
deploy does not block the queue.

## Fixing after the merge

The built-in `debug` step is for failing checks before the merge: it sends
the job back to `build` on the job branch. After the merge that branch is
gone. The `post-debug` role handles problems found after the merge instead,
and the fix stays inside the same job.

A typical setup puts a human step on the merge step's `MERGED` edge, so a
maintainer decides what happens after each merge:

```toml
[project]
issue_link = "refs"   # the default: the issue stays open, so the follow-up PR links it
```

```yaml
pipes:
  default:
    steps:
      merge:
        on: { MERGED: after-merge, FAILED: escalated }
      after-merge:
        type: human
        who: maintainer
        ask: "merged: close the job, run the post-merge tests, or debug"
        on: { CLOSE: done, TEST: verify, DEBUG: post-debug }
      verify:
        enabled: true
        after: merge
        commands: [pytest -q]
        on: { PASS: after-merge, FAIL: post-debug, BLOCKED: { to: after-merge, max: 3 } }
      post-debug:
        type: agent
        on: { FOUND: { to: build, max: 2 }, UNKNOWN: after-merge }
```

**post-debug.** An agent step whose role is `post-debug`. A step with that
name gets the role on its own; a step with another name sets
`role = "post-debug"`. Its outcomes are `FOUND` and `UNKNOWN`. The agent gets
the merged pull request, its merge commit and a detached checkout of the
current base branch at `.worktrees/<job>-investigate`. It reads
`feedback-*.md`, `verify.md`, CI runs for the merge commit and the merged
diff, and writes `round-N/post-debug.md`. `done` refuses the file if the
agent left changes in the checkout or moved its `HEAD`.

**The follow-up build.** Any entry to a `build` step after the job's pull
request merged starts a follow-up. That includes `post-debug`'s `FOUND`, and
`FEEDBACK` from `escalated` after the merge. The factory:

- moves the merged pull request into `prs` in `job.json`
- starts branch `<branch_prefix><job>-fix-N` from the current base branch
- starts a new round, and tells the builder to open a new pull request that
  starts with `Refs #<issue>`

The new pull request then goes through the gate, review, approval and merge
like the first one, and the merge step's `MERGED` edge applies again.

**Limits.** The `max` on `FOUND` counts follow-ups, like any other loop
limit. When it is used up, the job goes to `escalated`. A reply there clears
the count, as it does for every loop.

**The issue must stay open.** With `issue_link = "closes"`, GitHub closes the
issue on the first merge. `post-debug` then refuses `FOUND` until someone
reopens the issue, and `doctor` warns about the setup. With a `branch_pattern`
set, `mfactory config` checks that it also accepts `-fix-N` branches when a
`post-debug` step is on.

**Follow-up or new issue.** `on_failure: issue` on the verify step opens a new
issue, which the factory picks up as a new job with its own history. A
follow-up keeps the fix in the same job, with the same issue and one history,
and its pull requests are listed one after another.

## Reviewers and surfaces

The `review` step runs every reviewer the job needs, in parallel. Four ship:
`code` runs on every job; `security` runs on jobs intake marks with the
`security` surface. `ux` and `ui` run on jobs with the `ui` surface, but they
and the surface ship switched off. A project with a user interface switches
them on:

```toml
[reviewers.ux]
enabled = true

[reviewers.ui]
enabled = true

[surfaces.ui]
enabled = true
```

A new reviewer is a table with a `focus`, a `prompt` file, or both. `focus`
alone needs no file:

```toml
[reviewers.migrations]
focus = "Database migrations: reversibility, locks on large tables, data loss."

[surfaces.database]
when = "it adds or changes a migration or a table"
reviewers = ["migrations"]
```

A long checklist can live in a markdown file in the repo. `prompt` is a path
from the repo root. The agent reads that file after `reviewer.md`, and after
`reviewer-<name>.md` when the reviewer is built in. A missing file, or a path
that leaves the repo, fails `mfactory sync`. This does not change `schema`.

```toml
[reviewers.data]
prompt = "docs/review-data.md"

[surfaces.pipelines]
when = "it changes a pipeline, a model, or a warehouse query"
reviewers = ["data"]
```

A surface is something a change can touch. Intake reads each `when` and names
the surfaces a job touches; the job then gets those surfaces' reviewers. A
reviewer that no surface lists runs on every job.

To add a reviewer to a surface that exists, restate the list. The `ui`
surface must be switched on, as above:

```toml
[reviewers.a11y]
focus = "Keyboard access, focus order, labels and contrast of anything a user sees."
port = true

[surfaces.ui]
reviewers = ["ux", "ui", "a11y"]
```

Any reviewer or surface can be switched off with `enabled = false`. A
switched-off reviewer gets no agent file and no row in `mfactory models`. A
switched-off surface is not offered to intake. A switched-on surface that lists
a switched-off reviewer fails validation, so switch the surface off too, or
restate its list.

| Key | Meaning |
| --- | --- |
| `[reviewers.<name>] enabled` | `false` switches the reviewer off. `ux` and `ui` default to `false`; the others to `true`. |
| `[reviewers.<name>] focus` | What this reviewer looks for. A reviewer you add needs this or `prompt`. |
| `[reviewers.<name>] prompt` | A file in the repo, read after the reviewer role. Path from the repo root. The file must exist. |
| `[reviewers.<name>] context` | Project facts added to its prompt. |
| `[reviewers.<name>] skills` | Skills it reads: a project skill, `user:name`, `plugin:skill`, or `all`. |
| `[reviewers.<name>] rules` | Instruction files it reads: `AGENTS.md`, `CLAUDE.md`, a rule path, `user:CLAUDE.md`, or `all`. |
| `[reviewers.<name>] tools` | Claude Code tools it may use. Replaces `[tools.claude] agent_tools`. See [Tools](#tools). |
| `[reviewers.<name>] port` | `true` gives it a port for a dev server, for reviewers that look at the running app. |
| `[surfaces.<name>] enabled` | `false` hides the surface from intake. Its reviewers do not run on every job. `ui` defaults to `false`. |
| `[surfaces.<name>] when` | One line telling intake when a change touches this surface. |
| `[surfaces.<name>] reviewers` | The reviewers that run on jobs with this surface. |

Each reviewer writes `round-N/review-<name>.md` with `VERDICT: PASS` or
`VERDICT: CHANGES` on its first line.

## Models and effort

Each tool has its own table, because model names differ between tools:

```toml
[models.claude]
build = { model = "opus", effort = "high" }
spec = { effort = "high" }                        # keeps the default model
reviewer-code = { model = "sonnet", effort = "medium", low = { model = "haiku", effort = "low" } }

[models.cursor]
default = { model = "gpt-5.6-sol", effort = "medium" }
build = { model = "claude-opus-5-5", effort = "high" }

[models.codex]
default = { model = "gpt-5.6-sol" }
```

- The key is the step's name, or `reviewer-<name>` for a reviewer.
- `default` applies to every agent of that tool that names no value of its
  own. A step's entry sits on top of it, key by key.
- A step in a pipe file can set its own, in `models`, a table by tool:

  ```yaml
  pipes:
    basic:
      extends: default
      steps:
        build:
          models:
            claude: { model: opus, effort: medium, low: { model: haiku } }
            cursor: { model: inherit }
  ```

  For one agent, `model` and `effort` each come from the first of these that
  sets them: the step's `models.<tool>`, `[models.<tool>].<pipe>-<step>`,
  `[models.<tool>].<step>`, `[models.<tool>].default`. A risk variant applies
  on top, in the same order. `default`'s own variants are not used. A
  step in another pipe whose `models` differ from the default pipe's step gets
  its own agent, `mfactory-<pipe>-<step>`. `extends` merges `models` per tool
  and field. Reviewers, `planner-scan` and `default` stay in `factory.toml`.
- `low`, `medium` and `high` inside an entry apply to jobs of that risk, which
  intake decides. The factory writes one extra agent file per variant, such as
  `mfactory-reviewer-code-low`, and starts the right one.
- `model = "inherit"` uses the model of the session that runs `/mfactory run`.

Defaults:

| Tool | Models | Effort |
| --- | --- | --- |
| Claude Code | `opus` for spec, build, debug, approve and the security reviewer; `sonnet` for the code and UX reviewers and verify; `haiku` for the UI reviewer and low-risk code review; `fable` for intake | Set per step |
| Cursor | `inherit` for every step | Not set |
| Codex | `inherit` for every step | Set per step |

Cursor and Codex default to `inherit` because the model names you can use
depend on your plan. Cursor takes an effort only together with a named model;
`mfactory sync` says so when an effort would be ignored.

`.factory/bin/mfactory models` prints the result:

```text
agent                      claude           cursor                  codex
mfactory-intake             fable / high     gpt-5.6-sol / medium    gpt-5.6-sol / high
mfactory-spec               opus / high      gpt-5.6-sol / medium    gpt-5.6-sol / medium
mfactory-build              opus / high      claude-opus-5-5 / high  gpt-5.6-sol / high
...

set in project files (anything else is the built-in default):
mfactory-basic-build  claude  effort  factory/pipes/basic.yaml steps.build.models.claude
```

The second block appears only when a project file sets a value. It names the
file and key each one came from.

Effort levels the factory accepts: `low`, `medium`, `high`, `xhigh`, `max` for
Claude Code; those and `none`, `minimal` for Cursor and Codex. The factory
does not check model names: a name your tool does not know fails when the
agent starts.

## Project skills

`.factory/bin/mfactory skills` lists every skill the factory can attach, in
three groups, and the exact string to put in `skills`. Nothing is read unless
you list it. The same list works on `[skills].all` (every agent), a step, and
a reviewer.

```toml
[skills]
all = ["code-style"]                 # every agent

[reviewers.security]
skills = ["auth-rules"]
```

```yaml
pipes:
  default:
    steps:
      build:
        skills: [testing, "user:python-best-practices", "superpowers:test-driven-development"]
      spec:
        skills: [all]   # every project, user and plugin skill on this machine
```

| Entry | Where it comes from | What the agent does |
| --- | --- | --- |
| `testing` | `.agents/skills`, `.claude/skills`, `.cursor/skills`, `.codex/skills` in the repo, first folder wins | Reads that `SKILL.md` in the main checkout. Claude Code also preloads a skill that lives in `.claude/skills`. |
| `user:python-best-practices` | `~/.agents/skills`, `~/.claude/skills`, `~/.cursor/skills`, `~/.codex/skills`, first folder wins | Reads the `~/.../SKILL.md` path written at sync time. |
| `superpowers:test-driven-development` | An installed plugin. The text before the first colon is the plugin. | Claude Code invokes it with the Skill tool. Cursor uses it by name. Codex follows `$superpowers:test-driven-development`. When that tool has the plugin's files, the prompt also gives their `~/` path. |
| `all` | Every project skill, user skill, and plugin skill the enabled tools can see right now | Same as listing each of them. A plugin skill is written into a tool's agent only when that tool has it. |

A project skill that matches no file fails `mfactory sync`, and the error names
the key. A user skill or plugin skill is per machine: sync still writes the
agent files and prints a note, and `mfactory doctor` warns, naming the tool
that cannot see a plugin skill. Run sync again on a machine that has the skill
and the prompt gains its path.

Codex counts a plugin when `~/.codex/config.toml` enables `plugins."<plugin>@..."`.
Claude prefers the install recorded in `~/.claude/plugins/installed_plugins.json`
when that file names the plugin, and skips a plugin that `~/.claude/settings.json`
sets to `false` in `enabledPlugins`. Cursor uses its plugin cache.

### Skills and rules for managing issues

When you ask the orchestrator to create, comment on, move or close an issue or
a Jira card (`mfactory issue ...`, or plain words in `/mfactory plan`), it first
runs `mfactory issue guide` and follows what it lists: your ticket templates,
title formats, labels, team rules and Jira plugins. Two keys choose the list,
with the same entries as above:

```toml
[skills]
issues = ["all"]   # the default: every project, user and plugin skill on this machine

[rules]
issues = ["all"]   # the default: every AGENTS.md, CLAUDE.md and rule file
```

With `all`, the orchestrator uses only the skills whose description fits the
request. Narrow the list to name exactly the ones about issues:

```toml
[skills]
issues = ["jira-tickets", "user:bug-reports", "atlassian:triage"]
```

`[skills].all` and `[rules].all` are always included, as for every agent.
`issues` changes no agent file, so it needs no `mfactory sync`. When a skill
calls for something `mfactory issue` cannot set, such as labels, an issue type
or an epic, the orchestrator does that part with the tool the skill names.

## Tools

A plugin can add skills and MCP tools. Its skills go in `skills`, and its MCP
tools need the agent to be allowed to call them. By default every Claude Code
agent may use every tool the session has, so plugins work with no setup:

```toml
[tools.claude]
agent_tools = ["all"]                # the default
```

To narrow an agent, give it a list. `default` stands for that agent's built-in
list (intake: `Read, Grep, Glob, Write`; build: `Read, Grep, Glob, Bash, Edit, Write, Skill`).
A list on a step or reviewer replaces `agent_tools` for that agent.

```toml
[reviewers.security]
tools = ["default", "mcp__plugin_semgrep_semgrep__*"]
```

```yaml
pipes:
  default:
    steps:
      intake:
        tools: [default]   # read and write, no shell
      build:
        tools: [default, WebFetch, "mcp__github__*"]
```

Use Claude Code's tool names. `mcp__<server>__*` allows every tool of one MCP
server. A plugin's MCP server is named `plugin_<plugin>_<server>`. `["all"]` must be on
its own. When an agent lists a plugin skill, `Skill` is added to its list.
Codex and Cursor agent files have no tool list, so `tools` changes only Claude
Code agents, and sync notes this when another tool is enabled.

## Instruction files

`skills = ["all"]` does not attach rules, `AGENTS.md`, or `CLAUDE.md`. Those
go in `rules`. `[rules].all` is read by every agent. A step's or reviewer's
`rules` is extra. `.factory/bin/mfactory skills` lists them under
`instructions`.

This is the default. Every agent reads every instruction file found. The builder
also names `AGENTS.md` (or `CLAUDE.md` when `AGENTS.md` is missing) and
`~/.claude/CLAUDE.md`. A project file you list yourself must exist or sync
fails; a missing user file is a doctor warning.

```toml
[rules]
all = ["all"]
```

```yaml
pipes:
  default:
    steps:
      # build:
        # rules: [AGENTS.md, "user:CLAUDE.md"]
```

| Entry | Where it comes from |
| --- | --- |
| `all` | Every file below that exists now. |
| `AGENTS.md`, `CLAUDE.md`, `CLAUDE.local.md` | That file at the repository root. |
| `.claude/CLAUDE.md` | That file. |
| `.claude/rules/...md`, `.cursor/rules/...md` or `.mdc`, `.agents/rules/...md` | That rule file. |
| `user:CLAUDE.md` | `~/.claude/CLAUDE.md`. |
| `user:.codex/AGENTS.md`, `user:.agents/AGENTS.md` | That home file. |
| `user:.claude/rules/...`, `user:.cursor/rules/...` | That home rule file. |

`all` looks in the repository first: `AGENTS.md`, `CLAUDE.md`, `CLAUDE.local.md`,
`.claude/CLAUDE.md`, then `.claude/rules`, `.cursor/rules`, and `.agents/rules`.
Then the home directory: `~/.claude/CLAUDE.md`, `~/.codex/AGENTS.md`,
`~/.agents/AGENTS.md`, `~/.claude/rules`, and `~/.cursor/rules`.

The agent's prompt lists each path. When that section is present, it is the
set to follow, so a repository with both `AGENTS.md` and `CLAUDE.md` follows
both. When `rules` is empty, the agent still reads `AGENTS.md`, or `CLAUDE.md`
when `AGENTS.md` is missing.

A missing project file you list yourself fails `mfactory sync`. A missing user file syncs, and
`mfactory doctor` warns. `SKILL.md` files and plugin caches are not rule files.

## Tracker: a Jira board

By default the tracker is GitHub issues: jobs come from open issues with the queue label, and people reply in
issue and pull request comments. With `kind = "jira"`, a Jira kanban board is the tracker. New jobs are the cards
in its queue column, each step's card sits in a column of the board, and people reply in Jira comments or by
moving the card. Code, branches and pull requests stay on GitHub. A project can also take jobs from both: see
[GitHub issues and a Jira board together](#github-issues-and-a-jira-board-together).

```toml
[tracker]
kind = "jira"

[tracker.jira]
site = "https://acme.atlassian.net"
board = 1234
jql = "assignee = currentUser()"

[tracker.jira.columns]
queue = "Ready for factory"
intake = "Intake"
ask-author = "Needs info"
spec = "Spec"
build = "Build"
gate = "Build"
review = "Review"
approve = "Review"
ready-to-merge = "Ready to merge"
escalated = "Escalated"
done = "Done"
rejected = "Rejected"
failed = "Failed"
```

The account email may be set in `factory.toml`. The API token never is. It comes from a file, the process environment, or `.env` at the root of the repository.

```toml
[tracker.jira]
email = "you@example.com"       # optional. Empty: read email_env
token_file = ".secrets/jira"    # optional. One line, the token only
```

```bash
export JIRA_API_TOKEN="..."
# export JIRA_EMAIL="you@example.com"   # used when email above is empty
```

When `token_file` is empty, the token is the variable named by `token_env` (default `JIRA_API_TOKEN`) in the process environment. If that variable is unset, the same key is read from `.env`. `.env` is read for that one key. It is not loaded into the environment. `export JIRA_API_TOKEN="..."` and matching quotes are accepted. `$` inside the value is not expanded.

`token_file` is a path relative to the repository, an absolute path, or a path starting with `~`. The file holds the token on one line. A missing, empty, or multi-line file is an error. When `token_file` is set, the environment and `.env` are not read for the token.

A `factory.toml` committed for a team leaves `email` and `token_file` empty, so each operator uses `JIRA_EMAIL` and `JIRA_API_TOKEN`, or a private `.env`. Do not commit `.env` or the token file.

| Key | Default | Meaning |
| --- | --- | --- |
| `[tracker] kind` | `github` | `github`, `jira`, or both as a list: `["github", "jira"]`. |
| `[tracker.jira] site` | | The Jira Cloud site. `https://` only. |
| `[tracker.jira] board` | | The kanban board's id: the number in its address. Its saved filter scopes the queue. |
| `[tracker.jira] jql` | `""` | Narrows the queue further, ANDed with the board's filter. A filter only: no `ORDER BY`. `assignee = currentUser()` keeps the queue to cards assigned to the operator. |
| `[tracker.jira] assignees` | `[]` | Who the dashboard's second Jira tab shows. `me` is the account that loads the board. Any other entry is the name on the card. Empty, or only `me`: the tab is Assigned to me and the board starts on All. A longer list starts on that list. A click on All in the browser stays on All. This does not change the queue. |
| `[tracker.jira] email` | `""` | The account email. Empty: read `email_env`. |
| `[tracker.jira] email_env`, `token_env` | `JIRA_EMAIL`, `JIRA_API_TOKEN` | Names of the environment variables. `email_env` is read when `email` is empty. `token_env` is read when `token_file` is empty, and then in `.env`. Sent only to `site`. |
| `[tracker.jira] token_file` | `""` | Path to a file that holds the token on one line. When set, this file is the token, and the environment and `.env` are not read. |
| `[tracker.jira] issue_type` | `Task` | The type of an issue the factory files itself (`mfactory file`, `report_problems`, a failed verify). |
| `[tracker.jira] maintainers` | `[]` | Jira account ids that may answer a `maintainer` step. Empty: anyone who can be assigned the issue. |
| `[tracker.jira] via` | `auto` | `rest`, `acli`, or `auto`. See [Reaching Jira](#reaching-jira-rest-or-acli). |
| `[tracker.jira] project` | `""` | The project's key. Required with acli; with REST the board says it. |

### Columns

`[tracker.jira.columns]` maps a step, an end state (`done`, `rejected`, `failed`) or `queue` to a Jira
**status**. The factory moves the card when the job enters the step.

- `queue` is required. It is the status new jobs are picked from, and it may be a list.
- `watch` is optional: a status, or a list of them, whose cards the dashboard shows in a **Watching** lane
  before the queue, with the same link and drawer. They are never built: `queue`, `create` and
  `/mfactory run` skip them, and `/mfactory run <KEY>` on one says to move it to the queue first. The board's
  filter and `jql` scope them like the queue. A watched status cannot also be `queue`, a step's or an end
  state's status. `tracker show` and `doctor` check that each one is on the board.

  ```toml
  [tracker.jira.columns]
  queue = "Pending Development"
  watch = ["Pending Design", "Pending US Approval"]
  ```
- A key is a step's name, so a step you add, rename or switch off needs no other change. A step of any pipeline with that name sits in that column.
  A key that is not a step fails `mfactory sync`, with the steps listed.
- Steps may share a status, for a smaller board.
- A step with no status leaves the card where it is.
- The status is looked up each time it is used and is not stored on the job. Change one line and the next
  command uses it.

A card Jira will not move (the workflow has no such transition) is reported as a `note:` line and does not
stop the job.

### A board that works well

Give each place where a person acts a column of its own, and let the factory's steps share a few:

```
Backlog | Ready for factory | Intake | Needs info* | Spec | Build | Review | Ready to merge* | Escalated* | Done | Rejected
```

`*` marks the columns where you act. The factory moves cards through the others.

1. Keep `Backlog` apart from the queue column. Moving a card to `Ready for factory` is the decision to build it.
   With REST the top card is built first, so rank the column.
2. Give every step that waits for a person its own column, distinct from the columns its outcomes lead to.
   Otherwise moving the card cannot say which outcome is meant, and the step is answered by comment only.
3. Let the factory's steps share: `build`, `gate` and `debug` in `Build`; `review` and `approve` in `Review`.
4. Put only the end columns (`Done`, `Rejected`, and `Failed` when verify is on) in Jira's Done category. A card
   in a Done-category status counts as a closed issue, and no job starts from one.
5. Let every status move to every other in the workflow.

`mfactory tracker suggest` prints this board for your pipeline, steps you added and switched on included, with
the `[tracker.jira.columns]` to paste. Run it again after changing the steps. Jira's API cannot set a board's
columns, so create them in the board's settings, then check with `mfactory tracker show`.

### Answering by moving the card

A person answers a human step with a Jira comment, as on GitHub: `/mfactory approve`, or plain words on a
step with an `ANSWER` outcome. They can also move the card. Moving it to the status of one of the step's
edge targets is that outcome:

| Step | Move the card to | Outcome |
| --- | --- | --- |
| `spec-approval` | the status of `build` | `APPROVE` |
| `spec-approval` | the status of `spec`, after a comment saying what to change | `CHANGES` |
| any human step | the status of `rejected` | `REJECT` |
| `escalated` | the status of `build` | `FEEDBACK` |

These come from the graph, not from a list: an edge through a step that is switched off counts as the step
the job lands in. Words for the move are the mover's newest comment. `REJECT` needs none, and neither does
`FEEDBACK` at the pipeline's `escalate_to`.

Any other move by a person is moved back, with one comment that says why and names the statuses that are
answers: a status two outcomes share, a status that is no edge target, a move by someone the step's `who`
does not allow, or a move while an agent works on the job. To put a job at another step, use
`mfactory move <job> <step>`.

`who` works as on GitHub, with Jira accounts: `author` is the reporter, `operator` is the account the token
belongs to, `maintainer` is anyone who can be assigned the issue (or `maintainers`), and a list holds account ids.

### When the board changes

```bash
.factory/bin/mfactory tracker show      # each step, its status and its column, and what is wrong
.factory/bin/mfactory tracker sync      # put every unfinished job's card in its step's status
.factory/bin/mfactory tracker suggest   # the board that works well for the steps you have now
```

`tracker show` names a status Jira does not have, a status on no column of the board, statuses no step
uses, and a move the pipeline needs that the workflow does not allow. Jira lists transitions for an issue,
not for a workflow, so a status is checked through a card that is in it now; the rest are listed as not
checked. `mfactory doctor` runs the same checks.

After renaming a column or editing `[tracker.jira.columns]`, run `tracker sync`. `mfactory queue` also moves
a card that is where the factory left it and no longer where the mapping says.

### Reaching Jira: REST or acli

The factory reaches Jira through its REST API. The email comes from `email` or `email_env`. The token comes
from `token_file`, or from `token_env` in the environment, or from that key in `.env`. When either is missing,
it falls back to the Atlassian CLI, [`acli`](https://developer.atlassian.com/cloud/acli/),
which signs in on its own:

```bash
acli jira auth login --web
```

| `via` | Meaning |
| --- | --- |
| `auto` (default) | REST while the email and the token are both found. Otherwise acli, when it is installed. A `token_file` that is missing or unusable is an error, not a fallback. |
| `rest` | REST only. Missing credentials are an error. |
| `acli` | acli only, also when the credentials are set. |

acli reaches less of Jira than REST does, so with it:

- `[tracker.jira] project` is required. acli cannot read a board, so the project's key scopes the queue, which
  is then every card of the project in the queue status (and `jql`), oldest first.
- A moved card is not an answer: acli shows no issue history, so nobody can be named for the move. The card
  is moved back with a comment, and people reply in comments.
- A `maintainer` step is answered by the operator or an account in `maintainers`. acli cannot say who can be
  assigned an issue.
- `tracker show` and `doctor` list the mapping without comparing it to the board or the workflow.
- The operator's account is read from an issue assigned to it or reported by it, so the account needs one.

`mfactory doctor` says which of the two is in use.

Every comment the factory writes ends with the line `— mfactory`. The factory posts from the operator's own
account, and that line is how it tells its comments from ones the operator typed, whichever way Jira is reached.

### What else differs from GitHub issues

- A job's issue is its Jira key, such as `PROJ-123`: `/mfactory run PROJ-123`, `mfactory answer PROJ-123 approve`.
- The branch is `<branch_prefix>PROJ-123-<job id>`, the pull request title must contain the key, and its body
  starts with `Refs PROJ-123`, so Jira's development panel links them. `branch_pattern` must accept that branch.
- `[project] issue_link = "closes"` is refused when Jira is the only tracker: a pull request cannot close a Jira
  issue. With both trackers it applies to the GitHub issues.
- `[issues]` sets labels and the assignee on a card the factory files: `labels` as Jira labels, and one assignee by account id (an `--assignee` given to `issue create` wins over the default). A call that fails is reported as a warning and skipped, and acli does not check the account in `doctor`.
- `[labels]` is not used. The queue column and the step columns say what the labels said.
- Asks are posted on the Jira issue only, and comments on the pull request are not read as replies. A pull
  request merged by hand still continues the job.
- `mfactory close issue` moves the card to the status of `done`, or of `rejected` with `--not-planned`.

### GitHub issues and a Jira board together

```toml
[tracker]
kind = ["github", "jira"]

[tracker.jira]
site = "https://acme.atlassian.net"
board = 1234

[tracker.jira.columns]
queue = "Ready for factory"
# ... a status for each step, as above
```

- Both queues feed the project: open issues with the queue label, and the cards in the queue column. The queue
  takes one from each in turn, starting with the first tracker in `kind`, so neither waits for the other to
  empty. `[run].concurrency` caps them together.
- Each job asks and listens on its own tracker. A job from a GitHub issue is asked on the issue or its pull
  request, with the factory's labels. A job from a Jira card is asked in Jira, and its card follows the job.
  `/mfactory approve 12` and `/mfactory approve PROJ-123` both work.
- Pull requests follow the issue. A GitHub issue's starts with `Refs #12`, or `Closes #12` with
  `issue_link = "closes"`. A Jira issue's starts with `Refs PROJ-123` and carries the key in its title.
- `mfactory file` opens the issue on the first tracker in `kind`. `mfactory file --tracker jira "<title>"`
  chooses.
- `[project] pr_title` and `pr_title_pattern` apply to every job's pull request, so with both trackers the
  pattern must also accept a title without a Jira key.
- People are named per tracker, because a GitHub login and a Jira account id can look the same:

```toml
  [run]
  authors = { github = ["alice"], jira = ["712020:8a7d2c6e-1f6b-4c8e-9d1a-2b3c4d5e6f70"] }
```

```yaml
pipes:
  default:
    steps:
      spec-approval:
        who: { github: [alice], jira: ["712020:8a7d2c6e-1f6b-4c8e-9d1a-2b3c4d5e6f70"] }
```

  In `authors` and `assignees`, a tracker left out is not filtered. A `who` table names every tracker. The words
  `author`, `maintainer` and `operator` stay plain strings.
- When one tracker cannot be reached, the other's jobs carry on. `mfactory queue` prints
  `problem: Jira: <reason>`, a job waiting on that tracker shows `could not read Jira`, and the dashboard shows
  the problem. When neither can be reached, the command fails as before.
- A job keeps the tracker it came from, so adding a second tracker leaves jobs in flight running. A job whose
  tracker is taken out of `kind` gets a `skip` row until the tracker is back.
- `mfactory doctor` checks both. `mfactory tracker show` and `tracker sync` work on the Jira board.

## Planner

The planner reads the queue of every project in the workspace and suggests
duplicates, dependencies, overlap, conflicts and priority inversions. It only
suggests: `mfactory plan approve` and `plan release` are the only things that
change a tracker or a job. A project without a `[planner]` table uses these
defaults.

```toml
[planner]
enabled = true
frequency = "medium"
alert_at = "high"
max_pairs = 40
max_extra = 10
priority = { labels = { urgent = "critical" }, jira = { Showstopper = "critical" } }
# priority = { github_project = { owner = "acme", number = 3, field = "Priority" } }
```

| Key | Default | Meaning |
| --- | --- | --- |
| `[planner] enabled` | `true` | Scan open tickets across projects. `false` turns the `plan` commands that read or change findings off. |
| `[planner] frequency` | `"medium"` | How often a scan is due: `high`, `medium`, `low` or `manual`. See below. |
| `[planner] alert_at` | `"high"` | Findings at this severity or above count on the dashboard badge and under `Needs attention`: `low`, `medium` or `high`. |
| `[planner] max_pairs` | `40` | Ticket pairs a scan may look at. |
| `[planner] max_extra` | `10` | Extra pairs the scan agent may add beyond those it was given. The rest of its draft is dropped. |
| `[planner] priority` | `{ labels = {}, jira = {}, github_project = {} }` | Extra names for priority levels, and a GitHub Projects field to read. See below. |

**Frequencies.** `high` is every 5 minutes, `medium` every 30, `low` every 240.
A scan is due when the tickets changed since the last one and the interval has
passed; unchanged tickets are never rescanned. `manual` never scans by itself:
run `mfactory plan scan --force`, or `/mfactory plan summary`, which scans when
the tickets changed.

**Priority.** A ticket's priority is one of `critical`, `high`, `normal` or `low`.
Matching ignores case, and your entries win over these defaults:

| Source | Mapped to `critical` | `high` | `low` |
| --- | --- | --- | --- |
| Labels (`priority.labels`) | `p0`, `priority:critical`, `priority/critical`, `critical` | `p1`, `priority:high`, `priority/high`, `high` | `p3`, `priority:low`, `priority/low`, `low` |
| Jira priority (`priority.jira`) | `Blocker`, `Highest`, `Critical` | `High` | `Low`, `Lowest`, `Minor`, `Trivial` |

Jira's `Medium` is `normal`, and so is anything nobody mapped. A Jira ticket uses
its priority field; a GitHub issue uses its labels, and the highest level wins.
`priority.github_project = { owner, number, field }` reads that field of a GitHub
Projects board for each issue and runs the value through the label map first;
when `gh` cannot read the board, labels are used.

Severity is the kind's base level (`conflict` high, `duplicate`, `dependency` and
`priority-inversion` medium, `overlap` low), one higher when a ticket is
`critical` or `high`, and one more when every ticket already has a running job.

## Telemetry

Local execution records for a later comparison of models, reviewers, and
pipeline settings. Telemetry does not choose the next step, and a write failure
does not fail the job. Nothing is sent off the machine. The record shape,
privacy rules, and provider limits are in [Telemetry](telemetry.md).

```toml
[telemetry]
enabled = true
storage = "jsonl"
retention_days = 90
fail_open = true
```

| Key | Default | Meaning |
| --- | --- | --- |
| `[telemetry] enabled` | `true` | `false` writes no telemetry files. |
| `[telemetry] storage` | `"jsonl"` | The only store in this version. |
| `[telemetry] retention_days` | `90` | Used by `mfactory telemetry prune`. Prune is explicit. |
| `[telemetry] fail_open` | `true` | A telemetry error is recorded locally and the job continues. `false` makes that error fail the command. |
| `[telemetry.collect] *` | `true` | Turn off `lifecycle`, `performance`, `usage`, `cost`, `checks`, `reviews`, `human_feedback`, `git_metrics`, `config_fingerprints`, or `artifact_metadata`. |
| `[telemetry.privacy] store_*` | `false` | This version has no field for prompts, transcripts, tool arguments, tool outputs, or feedback text. Setting one of these true does not start capturing them. |
| `[telemetry.privacy] redact_secrets` | `true` | Replace credential-shaped strings. Absolute paths are dropped either way. |
| `[telemetry.privacy] store_config_content` | `false` | When true, write a sanitized config snapshot next to the hash. Secrets and absolute paths are still removed. |

`mfactory install` ignores `/.factory/telemetry/`. Job events live under
`.factory/jobs/<id>/telemetry/`, which is already ignored with the job folder.
An install from before this version needs that ignore line, or a fresh `mfactory install`.

```bash
mfactory telemetry status
mfactory telemetry events 004
mfactory telemetry events 004 --type step.completed
mfactory telemetry trace 004
mfactory telemetry validate
mfactory telemetry export --format jsonl
mfactory telemetry export --type step.completed --format csv
mfactory telemetry prune
```

## Labels, paths and ports

```toml
[tracker]
kind = "github"

[labels]
queue = "factory"
needs_info = "factory:needs-info"
needs_human = "factory:needs-human"

[paths]
worktrees = ".worktrees"
protected = [".github/workflows/*", "infra/*"]

[ports]
base = 5100
step = 10
```

| Key | Meaning |
| --- | --- |
| `[tracker] kind` | Where jobs come from and where people reply to the factory: `github` (GitHub issues) or `jira`. See [Tracker: a Jira board](#tracker-a-jira-board). Pull requests are always on GitHub. |
| `[labels] queue` | Issues with this label are built. `[labels]` is for GitHub issues; a Jira board uses its columns. |
| `[labels] needs_info` | Put on an issue while its author is being asked. |
| `[labels] needs_human` | Put on an issue while a maintainer, the operator, or a named login is being asked. |
| `[issues] labels` | Added to every issue the factory opens, next to the queue label. A label that does not exist is created (never with `--force`). A list for every tracker, or a table per tracker. On Jira they are the card's labels. |
| `[issues] assignees` | Assigned to every issue the factory opens. `"@me"` is the operator. With two trackers, name people per tracker: `{ github = ["@me"], jira = ["712020:..."] }`. Jira takes one assignee and an account id: an `issue create --assignee` comes first, else the first one here. |
| `[pr] labels`, `assignees`, `reviewers` | Set on the job's pull request, and on a revert pull request, right after it opens. `assignees` are GitHub logins (`"@me"` is the operator); `reviewers` are users or `"org/team"`. A call that fails is reported as a note and skipped: it never fails the build. |
| `[paths] worktrees` | Where each job's worktree goes, relative to the repository. Keep it ignored by git. |
| `[paths] pipes` | The folder of the pipe YAML files, relative to the repository. Default `factory/pipes`. |
| `[paths] protected` | Patterns of files no job may change or delete. `*` also matches `/`. A job may add new files that match. |
| `[ports] base`, `step` | Job number `n` gets ports from `base + step * (n % 100)`, so dev servers of parallel jobs do not collide. |

No job may add, change or delete anything in `factory/` (`factory.toml` and the
pipes; also a `factory.toml` at the root, and the folder `[paths].pipes` names
when it is elsewhere), anything under `.factory/`, or a
generated `mfactory-*` agent or skill file, whatever `protected` says. This
stops a job from rewriting the pipeline, the checks, or the agents that judge
it.
