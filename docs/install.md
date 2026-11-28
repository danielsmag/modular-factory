# Install guide

Install the `mfactory` command once, then put the factory in each repository.
Setup fills in `factory/factory.toml`. `mfactory doctor` checks that a run can start.

## Contents

- [What you need](#what-you-need)
- [1. Install](#1-install)
- [2. Set up](#2-set-up)
- [3. Check](#3-check)
- [4. Commit and run](#4-commit-and-run)
- [Several projects](#several-projects)
- [Permissions your tool will ask for](#permissions-your-tool-will-ask-for)
- [Using more than one tool](#using-more-than-one-tool)
- [Upgrade](#upgrade)
- [Remove](#remove)

## What you need

- A git repository with a GitHub remote named `origin`.
- Python 3.11 or later as `python3`.
- `git`, and the GitHub CLI `gh`, signed in (`gh auth login`) with write access
  to the repository.
- One of Claude Code, Cursor or Codex.

The factory adds nothing to your project's dependencies. It is a folder of
Python files that need one package besides the standard library: PyYAML, to
read the pipelines in `factory/pipes/*.yaml`. A `uv tool` or `pipx` install
brings PyYAML with the command. `install.sh`, when it copies the factory
instead of installing the package, installs PyYAML with `pip install --user
pyyaml` when it is missing. `mfactory doctor` checks it is there. Your OS
package (`python3-yaml`) works as well.

## 1. Install

Install the command once, for your user:

```bash
uv tool install modular-factory
```

`pipx install modular-factory` does the same. The command lives in its own
environment. `~/.mfactory` (`FACTORY_HOME` when set) holds your files only:
`workspace.toml`, `dashboard.json`, `dashboard.log`, and `plan-usage.json`.
The first `mfactory install` creates that directory. The dashboard is served
by this command.

On a machine with neither `uv` nor `pipx`:

```bash
curl -fsSL https://raw.githubusercontent.com/danielsmag/modular-factory/master/install.sh | bash -s -- --global
```

When `uv` or `pipx` is on `PATH`, that script installs the package. Otherwise
it copies the factory into `~/.mfactory` and links `~/.local/bin/mfactory`.

| Option | Meaning |
| --- | --- |
| `--global` | Install `mfactory` for your user. It must not be combined with `--tool`. |
| `--version v0.1.0` | Install that release. Default: the latest release. |
| `--source DIR` | Install from a local copy of this repository instead of PyPI. |

The workspace, the list of your projects, is `~/.mfactory/workspace.toml`. Then, in each repository:

```bash
mfactory install --tool claude
```

To install straight into the repository you are in, without a command on `PATH`:

```bash
curl -fsSL https://raw.githubusercontent.com/danielsmag/modular-factory/master/install.sh | bash -s -- --tool claude
```

| Option | Meaning |
| --- | --- |
| `--tool claude\|cursor\|codex` | The tool to generate agents for. Repeat it or separate names with commas for several. Default: `claude`. |
| `--personal` | Keep `factory/factory.toml`, `.factory/` and the generated files untracked in this checkout. Writes `.git/info/exclude` and does not touch `.gitignore`. |
| `--version v0.1.0` | Install that release. Default: the latest release, or the `master` branch before the first release. |
| `--source DIR` | Install from a local copy of this repository instead of downloading. |

To read the script before running it, download it first:

```bash
curl -fsSL -o install.sh https://raw.githubusercontent.com/danielsmag/modular-factory/master/install.sh
less install.sh
bash install.sh --tool cursor
```

It does five things and prints each:

```text
ok    .factory/ installed (version 0.36.1)
ok    factory/factory.toml written
ok    factory/pipes/default.yaml written: the default pipe, ready to edit
ok    .gitignore gained /.factory/jobs/, /.factory/telemetry/, /.worktrees/
ok    generated files for claude: 10 written
ok    GitHub labels created: factory, factory:needs-info, factory:needs-human
```

| Path | What it is | Commit it? |
| --- | --- | --- |
| `factory/factory.toml` | Your configuration. | Yes |
| `factory/pipes/*.yaml` | Your pipes: the pipelines, as YAML files. `install` writes `default.yaml`. | Yes |
| `.factory/` | The mfactory: its CLI, prompts and defaults. | Yes |
| `.factory/jobs/` | The state and files of each job. | No (ignored) |
| `.worktrees/` | One git worktree per running job. | No (ignored) |
| `.claude/agents/mfactory-*.md`, `.cursor/agents/mfactory-*.md`, `.codex/agents/mfactory-*.toml` | One small agent file per step, generated from `factory/factory.toml`. | Yes |
| `.claude/skills/mfactory/` or `.agents/skills/mfactory/` | The `/mfactory` skill. | Yes |

Running the installer again is safe: it never overwrites `factory/factory.toml`.

### Personal install

Use this when the factory is for you, not for everyone who clones the repository:

```bash
mfactory install --tool claude --personal
```

The same flag works from the installer script and from the Makefile:

```bash
curl -fsSL https://raw.githubusercontent.com/danielsmag/modular-factory/master/install.sh | bash -s -- --tool claude --personal
make install PERSONAL=1 TOOL=claude
```

`.gitignore` stays as it was. The installer appends this block to `.git/info/exclude` (patterns for every tool, so turning one on later does not show new files in `git status`):

```gitignore
# software factory, this checkout only
/factory/
/.factory/
/.worktrees/
/.claude/agents/mfactory-*
/.claude/agents/factory-*
/.claude/skills/mfactory/
/.cursor/agents/mfactory-*
/.cursor/agents/factory-*
/.agents/skills/mfactory/
/.codex/agents/mfactory-*
/.codex/agents/factory-*
```

```text
ok    .factory/ installed (version 0.36.1)
ok    factory/factory.toml written
ok    factory/pipes/default.yaml written: the default pipe, ready to edit
ok    .git/info/exclude gained /factory/, /.factory/, /.worktrees/, /.claude/agents/mfactory-*, /.claude/agents/factory-*, /.claude/skills/mfactory/, /.cursor/agents/mfactory-*, /.cursor/agents/factory-*, /.agents/skills/mfactory/, /.codex/agents/mfactory-*, /.codex/agents/factory-*
ok    generated files for claude: 10 written
ok    GitHub labels created: factory, factory:needs-info, factory:needs-human

Next:
  1. In your tool, run `/mfactory setup` to fill in factory/factory.toml (or edit it yourself).
  2. Run `.factory/bin/mfactory doctor`.
  3. Leave factory/, .factory/ and the generated files untracked. This checkout ignores them.
  4. Label an issue `factory` and run `/mfactory run`.
```

`git status` does not list `factory/factory.toml`, `.factory/` or `.claude/agents/mfactory-build.md`. `git check-ignore -v factory/factory.toml` names `.git/info/exclude`.

Running `mfactory install` again in that checkout, without `--personal`, does not touch `.gitignore`:

```text
ok    .git/info/exclude already ignores the factory (personal install)
```

`doctor` then reports:

```text
ok    factory/factory.toml and .factory/ are ignored in this checkout (.git/info/exclude). Worktrees built from origin/main do not contain them. A check that needs those files must use the main checkout.
```

Jobs build a worktree from `origin/<base>`. That worktree does not contain `factory/factory.toml` or `.factory/`. A check command that needs those files has to reach the main checkout itself. A checkout set up before `factory/` keeps `factory.toml` at its root; `mfactory migrate layout` moves it. Skip the commit step below.

To install for the team afterwards, delete that block from `.git/info/exclude`, then run `mfactory install`. That run appends `/.factory/jobs/` and `/.worktrees/` to `.gitignore` and tells you to commit.

`mfactory upgrade` in a personal checkout ends with:

```text
1 upgraded, 0 current
app  run `.factory/bin/mfactory doctor`. Leave factory/, .factory/ and the generated files untracked.
```

## 2. Set up

In your coding tool, in the repository:

```text
/mfactory setup
```

In Codex, mention the skill with `$factory setup`, or ask in words: "set up the
factory".

The agent reads your README, package manifest and CI workflows, then edits
`factory/factory.toml`:

- `[project] description`: what the project is for. Intake judges issues
  against this.
- `[checks] commands`: the commands that install dependencies and run lint,
  tests and the build. These decide whether a build may be reviewed and merged.
- `[skills]`: which of your project's skills agents read.

It asks before turning on any optional step. By default a maintainer merges
the pull request and the factory does not. Ask whether a merge to the base
branch publishes a release. Only when it does not, and the user wants the
factory to merge, turn the merge step on, point `approve` at it, and switch
`ready-to-merge` off. You can
also edit `factory/factory.toml` by hand; the [configuration reference](configuration.md)
lists every key.

After any change to `factory/factory.toml`:

```bash
.factory/bin/mfactory sync
```

This rewrites the generated agent files to match.

## 3. Check

```bash
.factory/bin/mfactory doctor
```

```text
ok    factory 0.36.1, Python 3.12.3
ok    git: git version 2.43.0
ok    gh: gh version 2.60.0
ok    gh is signed in
ok    factory/factory.toml is valid
ok    pipe "default" (factory/pipes/default.yaml) is valid: 9 steps on, off: spec-approval, debug, merge, ready-to-verify, verify
ok    Claude Code: claude 2.1.0
ok    generated agent and skill files match factory/factory.toml
ok    origin/main can be fetched
ok    .factory/jobs/ is ignored by git
ok    GitHub labels exist
...   running the checks on origin/main
ok    the checks pass on origin/main (41s)

Everything a run needs is in place.
```

The version numbers above are examples.

It runs your checks on a clean copy of the base branch, which can take as long
as your CI. Pass `--skip-checks` to leave that out.

| It reports | What to do |
| --- | --- |
| A problem in `factory/factory.toml`, naming the key | Fix that key. `mfactory graph` shows the pipeline in effect. |
| `[checks].commands is empty` | Run `/mfactory setup`, or list the commands yourself. |
| Generated files differ from `factory/factory.toml` | Run `.factory/bin/mfactory sync`. Edit `factory/factory.toml`, never the generated files. |
| `factory/factory.toml and .factory/ aren't on origin/<base> yet` | Commit and push them. Jobs build from that branch. A personal install does not report this: those files are listed in `.git/info/exclude`. |
| `factory/factory.toml and .factory/ are ignored in this checkout` | Expected after `mfactory install --personal`. Worktrees from `origin/<base>` do not contain the factory. |
| The checks fail on the base branch | Fix the base branch first. Otherwise every job fails for a reason it did not cause. |
| A label is missing | `mfactory install` creates them. It needs write access to the repository. |
| `<tool> isn't on PATH` | A warning only. It is fine if you run the tool as an app. |

## 4. Commit and run

```bash
git add factory .factory .gitignore .claude .cursor .codex .agents 2>/dev/null
git commit -m "Add the software factory"
git push
```

Then label an issue `factory` and, in your tool:

```text
/mfactory run
```

Only people with triage or write access can add a label, so the label decides
whose issues the factory builds.

To watch the jobs:

```bash
mfactory start dashboard
mfactory stop
mfactory dashboard
```

`start dashboard` serves the page in the background and returns. `stop` ends that process. `dashboard` serves the same page in the foreground until Ctrl C.

The page opens on Overview. A sidebar lists Overview, Jobs, Pipelines, Trackers, Planner, and Settings. The chevron in the header closes that sidebar to icons. The header says Online while the page can reach the server, Stale when a refresh fails and the last data is still shown, and Offline when nothing has loaded.

The page comes with the global install (`uv tool install modular-factory`), so there is one dashboard per machine and no copy in `.factory/`. `.factory/bin/mfactory dashboard`, `start` and `stop` hand off to the global `mfactory`. Without a global install they say to run `uv tool install modular-factory`.

## Several projects

The factory in a project only sees that project. Your workspace is `~/.mfactory/workspace.toml`, the list of projects the dashboard and the shared queue cover. `mfactory install` adds the repository it installs into. To add a project that was installed earlier, run this inside it:

```bash
cd /path/to/project-a
mfactory workspace add
mfactory workspace list
mfactory workspace queue
mfactory workspace remove
```

`add` and `remove` take a path when you are not standing in the repository. `remove` also takes the project's folder name. `mfactory dashboard` outside a repository, or in a checkout with no `factory/factory.toml`, uses this same list. `mfactory status` outside a repository does too. `mfactory upgrade` upgrades the global CLI and every project in the workspace, then prints the next step for each one. A project that fails does not stop the others, and each repository still needs its own commit.

A `workspace.toml` in the current directory or a parent still wins, and so does `FACTORY_WORKSPACE`. `mfactory workspace init` writes that local file. `workspace add` accepts a checkout only after the factory is installed there. An older `~/.mfactory/fleet.toml` is renamed to `workspace.toml` the first time it is read.

`workspace queue` runs each project's own `.factory/bin/mfactory queue`. A project that fails is reported, and the others still print. The dashboard has a filter for each project. Choose All for one board, one pipeline per project, one job list, and one config table per project. Choose one project for that project's board, pipeline, jobs, and config. Queue rows that are not jobs yet stay on the board. Queue cards link to the issue and open a drawer with the issue's body and comments, fetched when it opens. The choice is kept in the address bar as ?project=<name>, so a reload or a shared link opens the same project. The filter is a drop-down.

The global dashboard reads job files that each project's own factory wrote. When a project's files come from an older factory, the page says to run `mfactory upgrade` there, and still shows its jobs. When they come from a newer factory than the global one, the page says to run `mfactory upgrade --self` and hides that project's jobs until then.

Each project caps its own jobs with `[run].concurrency` (default 3). The workspace has a second cap, `[workspace].concurrency` in `defaults.toml` (also 3): that many `new` and `resume` rows across every project. `concurrency` in `workspace.toml`, or `mfactory workspace queue --concurrency N`, overrides that cap. Later rows print as `hold`. Projects earlier in the file get the slots. `wait`, `skip` and `hold` do not take a slot. A project's `factory/factory.toml` cannot set the cap across projects.

Building stays in the project. Open that project and run `/mfactory run`, or `/mfactory run 12` for one issue. Inside a project in the workspace, `mfactory dashboard` opens the page with that project selected. A project that is not listed still opens only its own page.

Two clones of one GitHub repository both appear if you add both paths. They do not share job files.

## Permissions your tool will ask for

The orchestrator runs `.factory/bin/mfactory`. The agents it starts run `git`,
`gh` and your project's check commands inside the job's worktree. If your tool
asks before each command, allow these for the repository, or a run stops at
every step waiting for you.

## Using more than one tool

```toml
[tools]
enabled = ["claude", "cursor"]
```

`mfactory sync` then writes agent files for each. Any one of the tools can run
`/mfactory run`; they share the same job state in `.factory/jobs/`, so do not
run two orchestrators on the same checkout at the same time.

Cursor also reads `.claude/skills`. With Claude Code and Cursor enabled, the
factory writes the skill only to `.claude/skills/mfactory`, so Cursor lists it
once. With all three tools enabled it also writes `.agents/skills/mfactory` for
Codex, and Cursor may list the skill twice; the copies are identical.

## Upgrade

```bash
mfactory upgrade                              # global CLI and every project in the workspace
mfactory upgrade --dry-run                    # print the plan and change nothing
mfactory upgrade --version v0.2.0
mfactory upgrade --self                       # global CLI only
mfactory upgrade --all                        # workspace projects only
```

`mfactory upgrade` updates the global command with `uv tool upgrade modular-factory`
(or `pipx upgrade modular-factory`) and copies that same tree into every project in the
workspace. Standing in an installed checkout that is not listed updates that checkout too.
It prints a plan first, then replaces `.factory/` (not `.factory/jobs/`), runs `sync`, and
leaves `factory/factory.toml` alone. A checkout already on that version is left as it is,
unless its `.factory/` is missing files (for example after an upgrade from an old CLI). The
plan then shows `repair, missing: ...`, and upgrade copies `.factory/` again and runs `sync`.
The copy takes its item list from the release it installs, not from the CLI that runs it.

`workspace.toml`, `dashboard.json`, `dashboard.log` and `plan-usage.json` stay in
`~/.mfactory`. A copied install from an older `install.sh --global` is left in place, and
upgrade prints `uv tool install modular-factory`. A package upgrade restarts a running
dashboard on the same port, because that process keeps the page it loaded at start.
Reload the open tab. The restart does not open a new browser window.

A project whose `schema` differs from the release is skipped. The others still upgrade.
The summary points to that version's [release notes](https://github.com/danielsmag/modular-factory/releases) and tells you to set
`schema`, then run `mfactory upgrade` again.

One project failing does not stop the others. The summary ends with the next step:
commit and push in a team checkout, or leave the files untracked in a personal checkout,
then run doctor.

`mfactory status --all` prints `run mfactory upgrade` when a project in the workspace is behind
the latest release.

## Remove

```bash
rm -rf .factory factory .worktrees
rm -rf .claude/agents/mfactory-*.md .cursor/agents/mfactory-*.md .codex/agents/mfactory-*.toml
rm -rf .claude/skills/mfactory .agents/skills/mfactory
git worktree prune
```

Then delete the three `factory` labels on GitHub if you no longer want them.
