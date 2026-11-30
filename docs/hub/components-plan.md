# Components plan

Status: Proposed | Baseline: `master` @ `e4cd91b` (v0.53.0), written 2026-11-30 | Extends the
[Hub implementation plan](implementation-plan.md) (rev. 2). It does not replace it.

## 1. Purpose

This plan collects every component proposed for the factory's next stage and places each one
against what already exists, the Hub plan's roadmap and the ADRs:

- declarative contracts and rules between steps
- custom steps that run Python code
- executors that run agent steps (Claude Code and others)
- a handoff between developers (shared job state, `take` / `release`)
- an MCP server, a Claude Code plugin, and later a VS Code extension
- an "Ask Claude" panel in the dashboard
- access for non-engineers (remote MCP, roles)
- a Hub: FastAPI, PostgreSQL, workers, queue, sandbox, webhooks, auth
- evaluation from the CLI, with MLflow as an optional backend
- LangGraph, Click and a new frontend stack, which were also proposed

Each component gets its state today, where it lands, what triggers it, and how it is accepted.
Several proposals conflict with binding principles. §5 lists those as decisions for the
maintainer, with a recommendation each.

## 2. Ground rules

The Hub plan's principles (§2 there) bind every component here. Four of them shape this plan
most:

1. **Core stays standard library plus PyYAML** (Principle 8). A component that needs a
   third-party package lives outside Core, as a separate package or an optional extra.
2. **No second workflow engine** (Principle 8). The engine in `engine.py` owns routing, `max`
   limits and human steps.
3. **Enforcement lives in trusted CI and provider controls** (Principle 3). A new surface (MCP,
   panel, extension) never becomes a way around a human step's `who` rules.
4. **Untrusted input is data** (Principle 4). Issue text, job files and model output reach every
   new surface as quoted data. Nothing reached through them gets authority.

[ADR 0007](../adr/0007-g1-decision-record.md) is accepted: **do not build the Hub yet.** So this
plan has two halves. Phase A works on Core and the walking skeleton, with no new service.
Phase C (the Hub) starts only when a G1 trigger fires, and then only with the part that trigger
needs.

## 3. Architecture

One Core and several ways in. All rules live in Core. A surface only calls it.

```text
                  ┌──────────────────────── Core (stdlib + PyYAML) ───────────────────────┐
                  │ pipes · engine · contracts · rules · python steps · state · telemetry │
                  └──────────────┬─────────────────────────────────────────┬──────────────┘
                                 │ CLI (`mfactory …`)                      │ EventSink
      ┌──────────────┬───────────┼──────────────┬───────────────┐          │
 Claude Code    MCP (stdio)   Dashboard     GitHub Actions   Hub (Phase C) │
 Cursor, Codex  plugin        + Ask panel   (skeleton)       FastAPI, PG,  ├─► local JSONL
 (skill)                                                     workers, MCP  └─► exporters
                                                             over HTTP         (Hub, MLflow)
```

## 4. Component inventory

State: **exists**, **partial**, **planned** (in the Hub plan), **new** (proposed here).

| # | Component | What it is for | State today | Lands in | Trigger or gate |
| --- | --- | --- | --- | --- | --- |
| 1 | Pipes and engine | Steps, edges, `max`, human steps | **exists** (`engine.py`, `pipelines.py`, `graph.py`, `pipe.schema.json`) | none | none |
| 2 | Contracts and rules | Typed hand-offs between steps; `requires` / `ensures` checks | **partial**: hard-coded in `engine.py` (`_intake_done`, `_require_clean`) | A1 | none |
| 3 | Python steps | A step that calls a Python function and returns an outcome | **new** (`checks` runs shell commands, PASS/FAIL only) | A2 | none |
| 4 | Shared job state | Job state that survives a human wait and moves between machines | **partial**: `factory-state` branch in the skeleton ([ADR 0006](../adr/0006-build-vs-buy.md)) | A3 | none |
| 5 | Developer handoff | `take` / `release`, holder shown, progress pushed | **new** | A3 | none |
| 6 | Atomic job numbers | No two jobs get the same number | **gap** (ADR 0006, cost 5) | A3 | none |
| 7 | MCP server (stdio) | Claude Code, Cursor and Codex call the factory as tools | **new** | A4 | D3 |
| 8 | Claude Code plugin | Skill, agents, hooks and MCP in one install | **partial**: `sync` generates `.claude/` files | A5 | none |
| 9 | Evals from the CLI | `mfactory eval`: datasets from job history, contract and decision scorers | **new** | A6 | none |
| 10 | MLflow exporter | Optional backend for traces, eval runs and prompt versions | **new** | A6 | D2 |
| 11 | Ask Claude panel, read-only | Questions about jobs in the dashboard | **new** | A7 | D6 |
| 12 | Executors | Core or a driver starts agents itself, per step | **new**: approach B in the [S1 inventory](s1-adapter-headless-inventory.md) | B1 | D7 |
| 13 | Headless runner | Jobs run with no laptop on | **exists**: skeleton S2 on GitHub Actions | B | none |
| 14 | Hub API | FastAPI, `/api/v1`, OIDC, roles | **planned** (Hub plan P1) | C1 | G1 trigger |
| 15 | Database | PostgreSQL + SQLAlchemy + Alembic | **planned** (P1) | C1 | G1 trigger |
| 16 | Event ingestion and team views | Exporter, `/events/batch`, team dashboard | **planned** (P2) | C2 | G1 trigger |
| 17 | Team policies | Pinned, approved profiles | **planned** (P3) | C3 | G1 trigger |
| 18 | Claims, leases, quotas | Atomic coordination with server-clock leases | **planned** (P4) | C4 | G1 trigger |
| 19 | Remote MCP + office roles | Non-engineers use the factory from Claude, Slack or Teams | **new** | C5 | G1 trigger, D3 |
| 20 | Webhooks / GitHub App | Events into the factory, bot identity | **partial**: Actions triggers in the skeleton | C6 | G1 trigger |
| 21 | Workers, queue, sandbox | Durable headless execution with isolation | **planned** (P5) | C7 | ADR 0006 "not decided", D4 |
| 22 | Notifications | "Spec waits for you", "job escalated" | **partial**: GitHub comments | C8 | G1 trigger |
| 23 | Ask panel, confirmed actions | Claude proposes, a person confirms | **new** | C9 | D6 |
| 24 | VS Code extension | Board and buttons in the editor | **new** | D | demand |
| 25 | LangGraph | Graph runtime with checkpoints | **new** | not planned | D1 |
| 26 | Click | CLI framework | **new** | not planned | D5 |
| 27 | New frontend stack | React/TS for the Hub UI | **new** | only if reuse fails | Hub plan P2 |

## 5. Decisions for the maintainer

Each decision needs an ADR before its component starts.

**D1: LangGraph.** It conflicts with "no second workflow engine". The engine already does
routing, edge limits, skipping and human steps, and the skeleton already resumes jobs across
runners. LangGraph would add a Postgres checkpointer and graph tooling, at the cost of a second
source of truth for a job's step. *Recommendation:* do not adopt it. If it is ever wanted,
prototype it outside Core as a compiler from pipe YAML to a graph, and keep `engine.py` as the
authority.

**D2: MLflow.** Telemetry v1 already records structured events (`telemetry/`, `docs/telemetry.md`).
A second tracing system would split the evidence. *Recommendation:* add MLflow only as an
exporter behind `EventSink`, in an optional extra, off by default. Eval results are written
locally first; MLflow, Langfuse or LangSmith can then read them. Telemetry stays fail-open
(Principle 2).

**D3: Third-party packages for MCP, FastAPI and others.** Core must stay standard library.
*Recommendation:* implement the stdio MCP server in Core with the standard library. It is
JSON-RPC over stdin and stdout with a small set of methods, so it needs no SDK. The Hub (FastAPI,
SQLAlchemy, the `mcp` SDK for HTTP) is a separate `hub/` package, as the Hub plan already says.

**D4: Durable execution.** ADR 0006 leaves this open on purpose. *Recommendation:* keep it open.
When a measured need appears, compare Temporal, DBOS and Hatchet with a Postgres `SKIP LOCKED`
queue, as ADR 0006 says. No Redis or Celery without a measured need.

**D5: Click.** The `mfactory` CLI is standard-library `argparse` today (`cli/`). *Recommendation:*
keep one CLI with one framework. Add new commands (`take`, `release`, `mcp`, `eval`) to it. If the
Hub needs an admin CLI, it becomes `mfactory hub …`, as the Hub plan has it (`hub connect|status|sync`).

**D6: The dashboard's "changes nothing" guarantee.** `docs/design.md` says the dashboard has no
route that writes. *Recommendation:* the Phase A panel only reads, and adds one POST route that
reads job files and calls the model, so the guarantee holds in substance. Document the new route.
Confirmed actions (C9) break the guarantee deliberately: they come only with the Hub, behind a
setting that is off by default, and run through the same checks as `mfactory answer`.

**D7: Executors (Core starts agents).** Today the host tool's session runs the skill and starts
the agents; Core never does (S1 inventory). An executor is S1's approach B. The inventory says to
build B only if approach A proves unreliable. *Recommendation:* keep approach A. Start B1 only
for a measured reason: A unreliable headless, typed structured output needed per step, or per-step
spend caps that the host tool cannot give.

## 6. Phases

Each item is a separate reviewable PR or a small series. Every PR keeps Local Mode working with no
network, and the existing tests pass without changed assertions.

### Phase A: Core, no new service (now)

#### A1: Contracts and rules

- [ ] Add optional `output`, `input`, `requires` and `ensures` keys to agent steps in
      `pipe.schema.json`.
- [ ] Define contracts as data the standard library can check: the header fields an output file
      must have, with allowed values. `jsonschema_lite.py` already exists for this.
- [ ] Move the checks in `_intake_done` (DECISION, RISK, SURFACES) and `_require_clean` into a
      rules registry. Built-in rules keep their current refusal messages word for word.
- [ ] Load-time check: every outcome a contract allows has an `on` edge, and every `on` key is an
      outcome the contract allows. Every `input` is some step's `output`. `doctor` reports a mismatch.
- [ ] A violation goes back to the same step with the messages as feedback, up to a limit, then to
      `escalate_to`. This uses the existing edge counting in `Factory._move`.
- Acceptance: today's pipes behave the same; a mismatched contract fails `doctor`; a rule violation
  reaches the agent as feedback, then escalates when the limit runs out.

#### A2: Python steps

- [ ] New step type `python` with `call: module:function`, `args`, `timeout_minutes` and `retries`.
- [ ] Load step code from the **base branch in the main checkout**, never from the job's branch,
      which agents edit. Pass the worktree in as a path.
- [ ] Run each call in a subprocess: context in as JSON (job, issue, branch, base, worktree, earlier
      outputs, config), result out as JSON (outcome, data). A timeout or crash ends only the step.
- [ ] The outcome must be an `on` key; contracts and `ensures` rules apply as for agent steps.
- [ ] Secrets come from the environment, never from `args`.
- [ ] `doctor` and `sync` check that `call` resolves on the base branch.
- Acceptance: a python step can branch by its outcome, pass data to a later step, time out cleanly,
  and cannot be changed by a commit on the job's branch.

#### A3: Shared state and developer handoff

Builds on the `factory-state` branch carrier (ADR 0006).

- [ ] Make job numbers atomic across issues: allocate the number with a compare-and-swap push to
      the state branch, and retry on rejection.
- [ ] Save state with compare-and-swap: a save names the state commit it read and fails if another
      save came first.
- [ ] `mfactory take <job>` and `mfactory release <job>`. A take records the holder, machine and time
      in the job history. A holder that stopped heartbeating shows as **stale**. Per ADR 0004 a stale
      job is never transferred automatically: `take` on a stale job is an explicit, recorded act.
- [ ] During a build, push work-in-progress commits and `progress.md` at safe points, so a takeover
      continues the build instead of starting it again. The skeleton showed a resume from a saved
      build report works (ADR 0007, issue #12).
- [ ] Show the holder and staleness in `mfactory queue` and the dashboard.
- Acceptance: two checkouts on two machines take turns on one job without losing work; two
  simultaneous takes produce one holder; two issues created together get different numbers.

#### A4: MCP server over stdio

- [ ] `mfactory mcp` speaks MCP over stdin and stdout, standard library only (D3).
- [ ] Tools: `list_jobs`, `job_status`, `read_job_file` (same `.md` / `.log` allowlist as the
      dashboard), `take`, `release`, `answer`. `answer` runs the same `who` checks as the CLI.
- [ ] Job and issue text is returned as quoted data.
- [ ] `sync` can write a project `.mcp.json` that points at the installed binary.
- Acceptance: Claude Code, Cursor and Codex list the tools and call them; an `answer` from someone
  `who` does not allow is refused exactly as on the CLI.

#### A5: Claude Code plugin

- [ ] Package what `sync` generates (the skill, agents, hooks) and the MCP server as a plugin, with a
      marketplace entry in this repository.
- [ ] A hook renews the job's heartbeat while an agent works.
- [ ] Decide what stays generated per project (models, rules and tools from `factory.toml`) and what
      the plugin ships.
- Acceptance: a fresh checkout installs the plugin and runs a job; `sync` and the plugin do not
  write conflicting files.

#### A6: Evals from the CLI

- [ ] `mfactory eval dataset create --from-jobs`: inputs from past jobs, with the human decisions
      (APPROVE, CHANGES, REJECT, reviewer verdicts) as labels.
- [ ] `mfactory eval run --role <step>`: role-level runs with scorers for contract validity,
      agreement with the human decision, and rule violations. Several trials per case.
- [ ] `mfactory eval compare` and `mfactory eval gate --baseline <ref>`, for CI on PRs that change
      `core/roles/*.md` or model settings.
- [ ] Print the expected cost before a run; record cost per completed job, not per call.
- [ ] Results written locally first. Optional MLflow exporter (D2).
- [ ] Later levels: step-level (`build` on a fixed snapshot in a sandbox) and pipeline-level (whole
      pipe against the GitHub stand-in in `tests/`).
- Acceptance: a prompt change can be compared with `master` on a held-out set, and CI can block a
  change that scores worse.

#### A7: Ask Claude panel, read-only

- [ ] A side panel in `web/`, aware of the job and file that are open.
- [ ] One POST route that streams the answer. The server holds the API key, as it holds the Jira
      token. The page still loads nothing from elsewhere.
- [ ] Read-only tools only: list jobs, read job files, read activity.
- [ ] Replies render through `markdown.js` and `el()`, never as markup from text.
- [ ] Still `127.0.0.1` only; off unless an API key is configured.
- Acceptance: the panel answers questions about a job; no code path from the panel changes state.

### Phase B: Walking skeleton follow-ups

The open checks in ADR 0007 ("Accepted gaps") and the walking skeleton's "Still to do" come first.
This plan adds one item:

- [ ] **B1: Executors** (D7), only for a measured reason. An `executor` key per agent step:
      `host` (today's behaviour, default), `claude-code` (headless `claude -p` with
      `--output-format json`, `--json-schema` from the step's contract, `--max-budget-usd`,
      `--allowedTools` from the step's `tools`), and `api` for steps that need no tools. A
      `PreToolUse` hook keeps writes inside the worktree. Pushing, PRs and merging stay in Core.
      Autonomous runs use an API key; Anthropic's terms do not allow products built on Claude Code
      to offer claude.ai login.

### Phase C: Hub (only when a G1 trigger fires)

C1 to C4 and C7 are the Hub plan's P1 to P5. They are not repeated here. Start with only the part the
fired trigger needs (ADR 0007).

- [ ] **C5: Remote MCP and office roles.** MCP over HTTP inside the Hub, behind OIDC. Tools filtered
      by role: viewers read; authors and maintainers `answer` where `who` allows; developers also
      `take` and `release`. An admin adds it once as a custom connector in the organization's Claude
      settings.
- [ ] **C6: GitHub App and webhooks.** Bot identity and installation tokens instead of workflow
      tokens; signed webhooks for labels, comments and reviews into the queue. This removes the
      `FACTORY_OPERATOR` workaround (walking skeleton finding 1).
- [ ] **C8: Notifications.** Slack or Teams, email, and GitHub comments, from human-step events.
- [ ] **C9: Ask panel with confirmed actions** (D6). Claude proposes through a `propose_action` tool;
      the page shows a card; a person confirms; the Hub runs it with that person's identity and the
      same checks as `mfactory answer`.
- Isolation for C7 is set by the Hub plan §4.4: ephemeral sandbox, short-lived project-scoped
  credentials, restricted network, no developer home directory or Docker socket, time and memory
  limits.

### Phase D: Later

- VS Code extension: a job board, holder and lease in the status bar, Take / Release / Approve
  buttons. Work is handed to Claude Code in a terminal at the job's worktree. Start it only if the
  dashboard and MCP do not meet the need.
- V3 to V5 stay as the Hub plan's intent (§4.5). V5's improvement proposals use the eval gate from A6.

## 7. Packages

Core keeps its layout. New code goes where the Hub plan puts it.

```text
core/lib/modfactory/   Core: contracts, rules, python steps, state carrier, MCP over stdio, eval
web/                   dashboard, plus the Ask panel
adapters/              host tools; executor settings when B1 starts
hub/                   Phase C only: FastAPI, SQLAlchemy + Alembic, OIDC, MCP over HTTP, webhooks
plugin/                Claude Code plugin and marketplace entry (A5)
```

Optional extras in `pyproject.toml`, never needed by Core: `mlflow` (A6 exporter), `hub` (Phase C).

## 8. Testing

- Every PR: the existing suite, Local Mode with no network, and the telemetry tests with telemetry
  on and off.
- A1, A2: characterization tests first, so today's pipes are proven unchanged before the refactor.
- A3: race tests with two processes and two clones against a local bare repository standing in
  for the remote.
- A4: an MCP client test over stdio; refusal tests for `who`.
- A6: the eval runner uses a fake model in tests; real model calls only on request, with the cost
  shown first.
- A7: Playwright tests in the style of the existing dashboard tests; a test that the panel's route
  writes nothing.
- Phase C: the Hub plan's §9 gates.

## 9. Open questions

1. Should contracts stay header lines in Markdown files, as today, or become JSON next to the file?
   Headers keep files readable; JSON makes typed hand-offs simpler.
2. Do python steps run on the runner itself, or in the same sandbox as agents once C7 exists?
3. How long a heartbeat gap makes a holder stale on the state branch, given no server clock (ADR 0004)?
4. Does the plugin replace `sync`'s generated files for Claude Code, or sit next to them?
5. Which model and effort should the Ask panel default to, and who pays: one project key, or a key
   per developer?

## 10. First tasks

0. Create every Phase A service as a skeleton with no logic:
   [Phase A skeletons plan](../superpowers/plans/2026-11-30-phase-a-skeletons.md).
1. Write ADRs for D1 to D7, or record the maintainer's decision on each.
2. Close the ADR 0007 accepted gaps that block A3: two developers, and atomic job numbers.
3. A1 contracts and rules, starting with characterization tests.
4. A3 shared state and handoff.
5. A4 MCP over stdio, then A5 plugin.
6. A2 python steps.
7. A6 evals, role level first.
8. A7 Ask panel.

Do not rewrite the engine, add a workflow engine, or add a third-party dependency to Core.
