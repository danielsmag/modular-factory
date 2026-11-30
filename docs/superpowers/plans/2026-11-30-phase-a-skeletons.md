# Phase A skeletons: Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Create every Phase A service from the [components plan](../../hub/components-plan.md) as a
skeleton: modules, interfaces, CLI commands, schema entries and tests, **with no logic yet**. Each
later PR then fills in one skeleton without moving files or renaming things.

**What "no logic" means here:**
- Interfaces, dataclasses, registries and constants exist and import cleanly.
- Every entry point (CLI command, function, pipe key, step type) exists and **refuses** with one
  message naming its plan item: `take is planned (components plan A3) and not built yet.`
- Nothing existing changes behaviour. No pipe, config or job that works today reaches new code.

**Architecture:**
- One shared module, `planned.py`, holds the `NotBuilt` error and the list of planned items. Every
  stub raises through it, so finding what is unbuilt is one `grep NotBuilt`.
- Stubs sit where the real code will sit: in `core/lib/modfactory/` next to the engine, with a
  section in `cli/parser.py` and a branch in `cli/__init__.py`'s dispatch.
- Pipe keys and the `python` step type go into `pipe.schema.json`, so editors and the schema know
  them, and `graph.problems` refuses them. A key that is accepted and silently ignored would be
  worse than one that is refused.

**Tech Stack:** Python 3.11+ standard library plus PyYAML (already present), pytest with the
existing `world` fixture (`tests/conftest.py`) and `tests/stub_gh.py`.

**Decisions this plan assumes** (components plan §5). If the maintainer decides otherwise, the
named task changes:
- D3: the MCP server is standard library (Task 5).
- D5: one `argparse` CLI, no Click (all tasks).
- D6: the dashboard gets no write route until D6 is decided (Task 8 adds none).
- D7: no executors in Phase A (no task).

## Global Constraints

- **No new dependency.** Standard library only.
- **No behaviour change.** All existing tests pass with unchanged assertions. `mfactory doctor`
  and `sync --check` give the same result on an existing project.
- **No config keys yet.** Do not add tables to `core/defaults.toml`. A config key arrives with the
  logic that reads it.
- **Refuse, don't pretend.** A stub never returns an empty or fake result. It raises `NotBuilt`.
- **Code style.** Type hints everywhere, including locals. Ruff with line length 120 and rules
  E, F, W, I, B, UP, SIM. Target py311. `make check` passes.
- **Help text is honest.** Each new command's help ends with `(planned, not built yet)`.
- **PRs.** One PR per task, branch `chore/<topic>`, title `chore: …`. A stub is not a feature, so
  it must not publish a minor release (`.claude/skills/open-pr/SKILL.md`).

## File map

| File | Task | New or changed |
| --- | --- | --- |
| `core/lib/modfactory/planned.py` | 1 | new |
| `core/lib/modfactory/contracts.py` | 2 | new |
| `core/lib/modfactory/rules.py` | 2 | new |
| `core/schema/pipe.schema.json` | 2, 3 | changed: planned keys and the `python` type |
| `core/lib/modfactory/graph.py` | 2, 3 | changed: refuse planned keys and the `python` type |
| `core/lib/modfactory/pysteps.py` | 3 | new |
| `core/lib/modfactory/coordinator.py` | 4 | new |
| `core/lib/modfactory/carrier.py` | 4 | new |
| `core/lib/modfactory/mcp.py` | 5 | new |
| `plugin/.claude-plugin/plugin.json`, `plugin/README.md` | 6 | new |
| `core/lib/modfactory/evals.py` | 7 | new |
| `core/lib/modfactory/workspace/assistant.py` | 8 | new |
| `core/lib/modfactory/cli/parser.py`, `cli/__init__.py` | 4, 5, 7 | changed: planned commands |
| `tests/test_planned.py` | 1–8 | new, grows with each task |
| `docs/hub/components-plan.md` | 9 | changed: state column |

---

## Task 1: The shared `NotBuilt` error

**Files:** create `core/lib/modfactory/planned.py`; create `tests/test_planned.py`.

- [ ] **Step 1: Write the failing test.**

```python
# tests/test_planned.py
import pytest

from modfactory.planned import ITEMS, NotBuilt, not_built
from modfactory.util import FactoryError


def test_not_built_names_the_plan_item():
    with pytest.raises(NotBuilt, match=r"^take is planned \(components plan A3\) and not built yet\.$"):
        not_built("take", "A3")


def test_not_built_is_a_factory_error_so_the_cli_reports_it():
    assert issubclass(NotBuilt, FactoryError)


def test_every_item_is_in_the_components_plan():
    assert set(ITEMS) == {"A1", "A2", "A3", "A4", "A5", "A6", "A7"}
```

Check how the existing tests import Core (`tests/conftest.py`) and use the same import path.

- [ ] **Step 2: Run it and see it fail.** `make test ARGS="-k planned"`.

- [ ] **Step 3: Write the module.**

```python
# core/lib/modfactory/planned.py
"""Services from docs/hub/components-plan.md that exist as skeletons and are not built yet.

Every stub raises NotBuilt through not_built(), so `grep -rn not_built` lists what is left.
"""

from typing import NoReturn

from .util import FactoryError

ITEMS: dict[str, str] = {
    "A1": "contracts and rules",
    "A2": "python steps",
    "A3": "shared state and developer handoff",
    "A4": "MCP server over stdio",
    "A5": "Claude Code plugin",
    "A6": "evals from the CLI",
    "A7": "Ask Claude panel",
}


class NotBuilt(FactoryError):
    """A planned service was called before it was built."""


def not_built(what: str, item: str) -> NoReturn:
    raise NotBuilt(f"{what} is planned (components plan {item}) and not built yet.")
```

- [ ] **Step 4: Run the test and see it pass.** Then `make check`.
- [ ] **Step 5: Commit.** `Add the NotBuilt error for planned services.`

---

## Task 2: A1 contracts and rules

**Files:** create `contracts.py` and `rules.py`; change `pipe.schema.json` and `graph.py`.

- [ ] **Step 1: Write the failing tests** in `tests/test_planned.py`:
  - `contracts.CONTRACTS` and `rules.RULES` exist and are empty.
  - `contracts.check_output(...)` and `rules.run_rules(...)` raise `NotBuilt` naming A1.
  - A pipe whose agent step sets `output`, `input`, `requires`, `ensures` or `on_violation` passes
    the schema and is refused by `graph.problems` with, for `output` on `spec`:
    `[steps.spec].output is planned (components plan A1) and not built yet.`
    Use `world.pipeline_file(...)` and `world.cli("doctor")` to see the message the user sees.
  - The built-in `default` pipe still has no problems.

- [ ] **Step 2: Write `contracts.py`.**

```python
"""Typed hand-offs between steps (components plan A1). Not built yet."""

from dataclasses import dataclass, field
from pathlib import Path

from .planned import not_built


@dataclass(frozen=True)
class Field:
    """One `KEY: value` header line an output file must carry."""
    name: str
    allowed: tuple[str, ...] | None = None   # None: any value
    required: bool = True


@dataclass(frozen=True)
class Contract:
    """What a step's output file must contain. `outcome_field` holds the step's outcome."""
    name: str
    outcome_field: str
    fields: tuple[Field, ...] = field(default_factory=tuple)


CONTRACTS: dict[str, Contract] = {}


def check_output(contract: Contract, path: Path) -> list[str]:
    """Every way the file at `path` breaks `contract`, as messages an agent can act on."""
    not_built("contract checks", "A1")
```

- [ ] **Step 3: Write `rules.py`.**

```python
"""Checks before and after a step: `requires` and `ensures` (components plan A1). Not built yet."""

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .planned import not_built


@dataclass(frozen=True)
class RuleContext:
    job: dict[str, Any]
    step_name: str
    step: dict[str, Any]
    job_folder: Path
    worktree: Path | None


Rule = Callable[[RuleContext], str | None]   # None when the rule holds, else a message for the agent
RULES: dict[str, Rule] = {}


def rule(name: str) -> Callable[[Rule], Rule]:
    """Register a rule under `name`."""
    not_built("rule registration", "A1")


def run_rules(names: list[str], context: RuleContext) -> list[str]:
    """The messages of every rule in `names` that does not hold."""
    not_built("rules", "A1")
```

Leave `_intake_done` and `_require_clean` in `engine.py` untouched. Moving them is A1's real work.

- [ ] **Step 4: Schema.** Under the step definition in `core/schema/pipe.schema.json`, add `output`
  and `input` (string), `requires` and `ensures` (list of strings), and `on_violation` (object with
  `retry`, a whole number). Start each `description` with `Planned (components plan A1); not built
  yet.` Run the schema's own tests (`tests/test_pipelines_yaml.py`).

- [ ] **Step 5: Refuse in `graph.problems`.** Add a module constant
  `PLANNED_KEYS: dict[str, str] = {"output": "A1", "input": "A1", "requires": "A1", "ensures": "A1",
  "on_violation": "A1"}` and, in the per-step loop, one problem per planned key the step sets. Build
  the message with the same words as `not_built`, without raising.

- [ ] **Step 6: Run the tests, then `make check`.**
- [ ] **Step 7: Commit.** `Add skeletons for step contracts and rules.`

---

## Task 3: A2 python steps

**Files:** create `pysteps.py`; change `pipe.schema.json` and `graph.py`.

- [ ] **Step 1: Write the failing tests:**
  - `pysteps.resolve_call(...)` and `pysteps.run_step(...)` raise `NotBuilt` naming A2.
  - A pipe with a step `type: python` passes the schema, and `graph.problems` refuses it with
    `[steps.<name>] type = "python" is planned (components plan A2) and not built yet.` That problem
    comes **before** any other check of that step, and the engine never sees the step.
  - `graph.TYPES` is unchanged.

- [ ] **Step 2: Write `pysteps.py`.**

```python
"""Steps that call a Python function (components plan A2). Not built yet.

When built, the function is imported from the base branch in the main checkout, never from the
job's branch, and runs in a subprocess with the context in and the result out as JSON.
"""

from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .planned import not_built


@dataclass(frozen=True)
class StepContext:
    job: str
    issue: str
    branch: str
    base: str
    worktree: Path
    job_folder: Path
    data: dict[str, Any] = field(default_factory=dict)     # earlier steps' outputs
    config: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class StepResult:
    outcome: str                                            # must be one of the step's `on` keys
    data: dict[str, Any] = field(default_factory=dict)


def resolve_call(main_checkout: Path, base: str, call: str) -> Callable[..., Any]:
    """The function `call` ("module:function") names, as it is on the base branch."""
    not_built("python steps", "A2")


def run_step(step: dict[str, Any], context: StepContext) -> StepResult:
    """Run a python step in a subprocess, with its timeout and retries."""
    not_built("python steps", "A2")
```

- [ ] **Step 3: Schema.** Add `python` to the step `type` enum, and `call`, `args`,
  `timeout_minutes` and `retries` to the step properties, each described as planned (A2).
- [ ] **Step 4: Refuse in `graph.problems`.** Before `valid` is built, report every step whose type
  is `python` and drop it from further checks. Do not add `python` to `TYPES`.
- [ ] **Step 5: Run the tests, then `make check`.**
- [ ] **Step 6: Commit.** `Add the skeleton for python steps.`

---

## Task 4: A3 shared state and developer handoff

**Files:** create `coordinator.py` and `carrier.py`; change `cli/parser.py` and `cli/__init__.py`.

The coordinator interface is the one the Hub plan already names (`implementation-plan.md` §5,
P0), so the git-branch version in A3 and a Hub version later implement the same protocol.

- [ ] **Step 1: Write the failing tests:**
  - `NullCoordinator` exists, every method is a no-op, and `Factory` is **not** changed to use it
    yet. Wiring it in is A3's real work.
  - `GitBranchCoordinator` and `GitBranchCarrier` methods raise `NotBuilt` naming A3.
  - `mfactory take 004`, `mfactory take 004 --force` and `mfactory release 004` exit 1 and print
    `mfactory: take is planned (components plan A3) and not built yet.` (and the same for release).
  - `mfactory --help` lists both, with help text ending `(planned, not built yet)`.

- [ ] **Step 2: Write `coordinator.py`.**

```python
"""Who may work on a job now (components plan A3; Hub plan §5 P0). Only the no-op default is built."""

from dataclasses import dataclass
from typing import Protocol

from .planned import not_built


@dataclass(frozen=True)
class Claim:
    job: str
    holder: str        # person or runner
    machine: str
    epoch: int         # rises on every take; a stale epoch is refused


class Coordinator(Protocol):
    def claim(self, job: str, holder: str, force: bool = False) -> Claim: ...
    def renew(self, claim: Claim) -> Claim: ...
    def release(self, claim: Claim) -> None: ...
    def assert_active(self, claim: Claim) -> None: ...


class NullCoordinator:
    """Local Mode: one checkout, nothing to coordinate. Every call succeeds and changes nothing."""

    def claim(self, job: str, holder: str, force: bool = False) -> Claim:
        return Claim(job=job, holder=holder, machine="", epoch=0)

    def renew(self, claim: Claim) -> Claim:
        return claim

    def release(self, claim: Claim) -> None:
        return None

    def assert_active(self, claim: Claim) -> None:
        return None


class GitBranchCoordinator:
    """Claims recorded on the state branch, saved with compare-and-swap pushes."""

    def claim(self, job: str, holder: str, force: bool = False) -> Claim:
        not_built("take", "A3")

    def renew(self, claim: Claim) -> Claim:
        not_built("heartbeat", "A3")

    def release(self, claim: Claim) -> None:
        not_built("release", "A3")

    def assert_active(self, claim: Claim) -> None:
        not_built("claims", "A3")
```

The Hub plan's `reserve_slot` and `release_slot` belong to P4 (compute slots). Leave them out until
then; adding them later only extends the protocol.

- [ ] **Step 3: Write `carrier.py`.**

```python
"""Where job state lives so another machine can resume it (components plan A3). Not built yet."""

from dataclasses import dataclass
from typing import Any, Protocol

from .planned import not_built


@dataclass(frozen=True)
class Saved:
    state: dict[str, Any]          # job.json
    files: dict[str, bytes]        # the job folder's files, by relative path
    version: str                   # what a save must name to succeed (a commit on the state branch)


class Carrier(Protocol):
    def load(self, job: str) -> Saved: ...
    def save(self, job: str, saved: Saved, expected_version: str) -> str: ...
    def next_number(self) -> int: ...


class GitBranchCarrier:
    """Job state on the `factory-state` branch, as the walking skeleton keeps it (ADR 0006)."""

    def load(self, job: str) -> Saved:
        not_built("loading shared job state", "A3")

    def save(self, job: str, saved: Saved, expected_version: str) -> str:
        not_built("saving shared job state", "A3")

    def next_number(self) -> int:
        not_built("atomic job numbers", "A3")
```

- [ ] **Step 4: CLI.** In `cli/parser.py` add `take` (`job`, `--force`) and `release` (`job`), with
  help `claim a job so you can work on it (planned, not built yet)` and `give a job back (planned,
  not built yet)`. In `cli/__init__.py`'s dispatch add one branch that calls `not_built(command,
  "A3")`. Keep the branch out of any path that opens the store, so a missing job never hides the
  message.
- [ ] **Step 5: Run the tests, then `make check`.**
- [ ] **Step 6: Commit.** `Add skeletons for job claims, the state carrier, take and release.`

---

## Task 5: A4 MCP server over stdio

**Files:** create `mcp.py`; change `cli/parser.py` and `cli/__init__.py`.

- [ ] **Step 1: Write the failing tests:**
  - `mcp.TOOLS` lists exactly `list_jobs`, `job_status`, `read_job_file`, `take`, `release` and
    `answer`, each with a description and an input schema that `jsonschema_lite` accepts as a schema.
  - `mcp.serve(...)` raises `NotBuilt` naming A4.
  - `mfactory mcp` exits 1 with the not-built message and **writes nothing to stdout**. An MCP client
    reads stdout as protocol, so the message goes to stderr only.

- [ ] **Step 2: Write `mcp.py`.**

```python
"""The factory as MCP tools over stdin and stdout, standard library only (components plan A4).

Only the tool list is built. Job and issue text will go out as quoted data, and `answer` will run
the same `who` checks as `mfactory answer`.
"""

from dataclasses import dataclass
from typing import Any, TextIO

from .planned import not_built


@dataclass(frozen=True)
class ToolSpec:
    name: str
    description: str
    input_schema: dict[str, Any]


def _job_arg(extra: dict[str, Any] | None = None) -> dict[str, Any]:
    props: dict[str, Any] = {"job": {"type": "string", "description": "Job id, number or issue."}}
    props.update(extra or {})
    return {"type": "object", "properties": props, "required": ["job"], "additionalProperties": False}


TOOLS: tuple[ToolSpec, ...] = (
    ToolSpec("list_jobs", "Jobs in this project with their step, status and holder.",
             {"type": "object", "properties": {"status": {"type": "string"}}, "additionalProperties": False}),
    ToolSpec("job_status", "One job's step, history and what it waits for.", _job_arg()),
    ToolSpec("read_job_file", "A .md or .log file from a job folder, as quoted data.",
             _job_arg({"file": {"type": "string"}})),
    ToolSpec("take", "Claim a job to work on it.", _job_arg({"force": {"type": "boolean"}})),
    ToolSpec("release", "Give a job back.", _job_arg()),
    ToolSpec("answer", "Answer a step that waits for a person, if `who` allows you.",
             _job_arg({"outcome": {"type": "string"}, "text": {"type": "string"}})),
)


def serve(stdin: TextIO, stdout: TextIO) -> None:
    """Answer MCP requests until stdin closes."""
    not_built("mfactory mcp", "A4")
```

- [ ] **Step 3: CLI.** Add `mcp` with help `serve the factory as MCP tools over stdio (planned, not
  built yet)`, dispatching to `mcp.serve(sys.stdin, sys.stdout)`. The existing `FactoryError`
  handler already prints to stderr.
- [ ] **Step 4: Run the tests, then `make check`.**
- [ ] **Step 5: Commit.** `Add the skeleton for the MCP server.`

---

## Task 6: A5 Claude Code plugin

**Files:** create `plugin/.claude-plugin/plugin.json` and `plugin/README.md`.

- [ ] **Step 1: Check the current plugin manifest format** in the Claude Code plugin docs before
  writing it. Field names change; do not write them from memory.
- [ ] **Step 2: Write the manifest** with the name `mfactory`, a description that says it is not
  usable yet, and the version read from `core/VERSION` by the release job, or a placeholder the
  release job replaces. No skills, agents, hooks or MCP entries yet.
- [ ] **Step 3: Write `plugin/README.md`:** what the plugin will ship (the skill, agents, the
  heartbeat hook, `.mcp.json` pointing at `mfactory mcp`), the open question about `sync`'s generated
  files (components plan §9 question 4), and a line saying it is not installable yet.
- [ ] **Step 4: Do not add a marketplace entry.** An entry would make an empty plugin installable.
  It comes with A5's real work.
- [ ] **Step 5: Test.** In `tests/test_planned.py`: the manifest is valid JSON and has a name. Make sure
  the wheel build (`tests/test_wheel_install.py`) does not pick `plugin/` up; it is not part of the
  Python package.
- [ ] **Step 6: Commit.** `Add the skeleton for the Claude Code plugin.`

---

## Task 7: A6 evals from the CLI

**Files:** create `evals.py`; change `cli/parser.py` and `cli/__init__.py`.

- [ ] **Step 1: Write the failing tests:**
  - `dataset_from_jobs`, `run`, `compare` and `gate` raise `NotBuilt` naming A6.
  - `LocalResults` exists and its methods raise `NotBuilt`. There is no MLflow code (D2): an exporter
    comes later as an optional extra.
  - `mfactory eval dataset create --from-jobs --name x`, `mfactory eval run --role spec --dataset x`,
    `mfactory eval compare 1 2` and `mfactory eval gate --baseline master` each exit 1 with the
    not-built message.

- [ ] **Step 2: Write `evals.py`.**

```python
"""Evaluating roles, steps and pipes from the CLI (components plan A6). Not built yet."""

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Protocol

from .planned import not_built


@dataclass(frozen=True)
class Case:
    inputs: dict[str, Any]       # what the step saw: issue, earlier files
    label: str | None = None     # the human decision, when one exists (APPROVE, CHANGES, REJECT …)


@dataclass(frozen=True)
class Dataset:
    name: str
    role: str
    cases: tuple[Case, ...] = field(default_factory=tuple)


@dataclass(frozen=True)
class Score:
    scorer: str
    value: float
    note: str = ""


class Scorer(Protocol):
    name: str
    def __call__(self, case: Case, output: dict[str, Any]) -> Score: ...


@dataclass(frozen=True)
class RunResult:
    run_id: str
    dataset: str
    role: str
    scores: tuple[Score, ...]
    cost_usd: float | None       # unknown is None, never zero (Hub plan Principle 7)


class LocalResults:
    """Eval runs as files under the user's factory directory."""

    def __init__(self, root: Path) -> None:
        self.root = root

    def save(self, result: RunResult) -> None:
        not_built("saving eval results", "A6")

    def load(self, run_id: str) -> RunResult:
        not_built("reading eval results", "A6")


def dataset_from_jobs(repo: Path, role: str, name: str, since_days: int | None = None) -> Dataset:
    not_built("eval datasets", "A6")


def run(dataset: Dataset, scorers: list[Scorer], trials: int = 1) -> RunResult:
    not_built("eval runs", "A6")


def compare(a: RunResult, b: RunResult) -> dict[str, float]:
    not_built("eval compare", "A6")


def gate(candidate: RunResult, baseline: RunResult, max_drop: float) -> bool:
    not_built("eval gate", "A6")
```

- [ ] **Step 3: CLI.** Add `eval` with subcommands `dataset create`, `run`, `compare` and `gate`,
  using the arguments above. Each dispatches to `not_built(f"eval {sub}", "A6")`.
- [ ] **Step 4: Run the tests, then `make check`.**
- [ ] **Step 5: Commit.** `Add skeletons for evals and the eval commands.`

---

## Task 8: A7 Ask Claude panel

**Files:** create `core/lib/modfactory/workspace/assistant.py`.

The dashboard has no route that writes (`docs/design.md`), and D6 is not decided. So this task adds
the server-side interface only: **no route, no page change.**

- [ ] **Step 1: Write the failing tests:**
  - `assistant.answer(...)` raises `NotBuilt` naming A7.
  - The dashboard's route table (`workspace/service.py`, `_routes`) is unchanged, and the server
    still has no `do_POST`.

- [ ] **Step 2: Write `assistant.py`.**

```python
"""Questions about jobs from the dashboard (components plan A7). Not built yet.

When built: read-only tools (list jobs, read job files, read activity), the API key held by the
server like the Jira token, and replies rendered with el() on the page, never as markup.
"""

from collections.abc import Iterator
from dataclasses import dataclass, field

from ..planned import not_built


@dataclass(frozen=True)
class PageContext:
    project: str
    job: str | None = None
    file: str | None = None


@dataclass(frozen=True)
class Turn:
    role: str                    # "user" or "assistant"
    text: str


@dataclass(frozen=True)
class Question:
    text: str
    context: PageContext
    history: tuple[Turn, ...] = field(default_factory=tuple)


def answer(question: Question) -> Iterator[str]:
    """The answer, in pieces, as the model writes it."""
    not_built("the Ask Claude panel", "A7")
```

- [ ] **Step 3: Run the tests, then `make check`.**
- [ ] **Step 4: Commit.** `Add the skeleton for the dashboard's Ask Claude panel.`

---

## Task 9: Record the skeletons

- [ ] In `docs/hub/components-plan.md` §4, change the state of components 2, 3, 5, 7, 8, 9 and 11 to
  **skeleton** and name the module each lives in.
- [ ] Add a short "Skeletons" paragraph to §6 Phase A: every stub raises `NotBuilt`, and
  `grep -rn not_built core/lib/modfactory` lists what is left.
- [ ] Commit. `Record the Phase A skeletons in the components plan.`

## Order and size

Task 1 first, since every other task imports it. Tasks 2 to 8 are independent of each other and can
run in parallel or in any order. Each is a small PR: one or two new modules, a few schema or CLI
lines, and tests.

## Done when

- `grep -rn not_built core/lib/modfactory` shows one call site per planned entry point.
- `mfactory --help` lists `take`, `release`, `mcp` and `eval`, each marked planned.
- A pipe that uses a planned key or `type: python` fails `doctor` with a message naming its plan item.
- All existing tests pass unchanged, and `make check` is green.
- Nothing in `core/defaults.toml`, the dashboard's routes or `engine.py` changed.
