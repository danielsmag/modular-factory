# Modular Factory Hub — Implementation Plan (rev. 2)

Status: Proposed | Baseline: `master` @ `94fe3a3` (v0.38.0), audited 2026-11-28 | Supersedes rev. 1 (2026-11-27)

**What changed from rev. 1:** pinned the baseline commit; Telemetry v1 is already shipped, so T0–T5 became a gap list; added a V0.5 walking skeleton and a decision gate before any Hub work; added build-vs-buy, compatibility and ops sections; cut V3–V5 down to statements of intent; moved the repeated constraints into five ADRs. No calendar estimates are implied.

## 1. Goal

**North star:** an always-on, human-governed software factory. It finds worthwhile engineering work, proposes it, runs the existing Factory pipeline on isolated workers, and asks authorized humans only for decisions that policy requires: scope, sensitive changes and merge. No laptop needs to be on, and no human has to start each job. The system may propose improvements to its own workflows. It never grants itself more authority.

**Final target:** V4 (L3 autonomy: execute within pre-authorized scope, human merge) plus V5 (evidence-based improvement proposals). Auto-merge (L4) is optional, comes later and is off by default. Local Mode (standalone Core, no network, no Hub) stays supported in every release.

**Approach:** prove the end-to-end loop as cheaply as possible on platform primitives, chiefly GitHub. Build custom Hub infrastructure only where measured needs exceed what those primitives offer.

## 2. Principles

These are binding for every release. The detailed reasoning lives in the ADRs (§8).

1. **Sources of truth.** Git owns code, branches, PRs and approved policy files. Trackers own requirements. Core's `job.json` (later a committed checkpoint) owns execution state. The Hub, if built, owns membership, claims, reservations and approvals. Telemetry only observes: a missing event grants nothing and spends nothing.
2. **Opt-in, fail-closed coordination; fail-open telemetry.** Team Mode is explicit. It never falls back to Local Mode silently, and an unavailable required check blocks the protected action. Telemetry failures never change a job outcome.
3. **Enforcement lives in trusted CI and provider controls** (branch protection, rulesets, required reviewers), not in the local CLI. Client-reported results never count as authorization.
4. **Untrusted input is data.** Issue text, CI logs and model output never become authority or commands. Deny by default; unknown risk requires a human.
5. **Approvals bind to exact revisions** (commit, policy hash, artifact hash, action, scope). A material change invalidates the approval. No self-approval where policy requires an independent reviewer. Agents cannot impersonate humans or widen their own authority, budget or permissions.
6. **Reliability:** idempotency keys, durable outbox, fencing epochs and server-clock leases. At-least-once delivery with idempotent effects; never claim exactly-once. Uncertain external effects are surfaced, never silently retried or reassigned.
7. **Data honesty:** an unknown value is null, never zero. Observed and trusted results are always labelled separately.
8. **Minimal stack:** Core uses the standard library only. Any server is a PostgreSQL-backed modular monolith. No Redis, Celery or Kubernetes without a measured need. No second workflow engine.

## 3. Current state (audited at `94fe3a3`)

| Area | State | Location |
|---|---|---|
| Telemetry v1 | **Shipped.** Versioned envelope (schema 1), 20-type catalog, `EventSink.publish` / `NullSink` / `LocalJsonlSink`, `Collector.emit`, stable `occurrence_key`, payload allowlist plus redaction, config/pipeline/role fingerprints, artifact hashes, Claude/Cursor usage normalization with cumulative-delta handling, crash-tail repair, gap rebuild from `history`, and the CLI `telemetry status/events/validate/export/prune`. | `core/lib/modfactory/telemetry/`, `docs/telemetry.md`, `tests/telemetry/` |
| Local dashboard | Loopback service with a static web UI | `core/lib/modfactory/workspace/service.py`, `web/` |
| Tracker abstraction | `Tracker` protocol; GitHub and Jira implementations | `core/lib/modfactory/service/tracker/` |
| Queue / concurrency | Local queue and concurrency limits | `queue.py`, `workspace/queue.py`, `workspace/concurrency.py` |
| Scripted steps | Merge and post-merge verification | `scripted.py` |
| Adapters | Claude, Codex, Cursor | `adapters/*.toml` |
| CI | GitHub Actions: ci, pages, release | `.github/workflows/` |
| Coordinator port | **Not present** | — |
| Headless / unattended execution | **Unverified.** Needs an adapter capability inventory. | — |

### Remaining telemetry gaps (replaces rev. 1 T0–T5)

- [ ] Confirm the rev. 1 Appendix A acceptance items against the existing tests. In particular, confirm a recorded real Claude Code E2E run plus a retry/resume scenario; if none exists, add it.
- [ ] Known, accepted limitations (document only; do not "fix" by fabricating values): no `agent.started`; `resolved_model` null on step events; `adapter_version` null; no Codex usage interface; skill and rule files outside the repo are not hashed.
- [ ] Deferred to V1 (P2): durable export cursor/outbox, Hub project-identity binding, remote delivery.

## 4. Roadmap

| Release | Content | Outcome |
|---|---|---|
| Core Telemetry v1 | Shipped; gap list above | Local structured evidence |
| **V0.5 — Walking skeleton** | S1–S4 | One autonomous PR with a human merge, without a Hub |
| **Decision gate G1** | §4.2 | Build a Hub or extend the skeleton |
| V1 — Team coordination | P1–P4 (if G1 says build) | Shared identity, policy, claims, visibility |
| V2 — Distributed factory | P5 | Portable checkpoints, central approvals, durable headless runs |
| V3 / V4 / V5 | Intent only (§4.5) | Proactive → autonomous → self-improving |

### 4.1 V0.5 — Walking skeleton (no Hub)

Purpose: exercise the north-star loop end to end on GitHub primitives and learn which problems are real.

- [ ] **S1 — Adapter headless inventory.** For each adapter, record non-interactive invocation, authentication in CI, cancellation, usage reporting and license terms. Pick one adapter for the skeleton. Do not assume interactive sessions can be replayed unattended.
- [ ] **S2 — Headless Core in GitHub Actions.** Add a workflow triggered by an issue label (e.g. `factory:run`) or `workflow_dispatch`. It checks out the pinned revision, installs Core, and runs `create` → `next`/`done` until a PR or a human wait. Credentials are repo-scoped, short-lived secrets with the minimum token permissions. There is no production access. Upload `.factory/jobs/*/telemetry/` as a workflow artifact.
- [ ] **S3 — State across a human wait.** `.factory/jobs/` is git-ignored, so job state does not survive between workflow runs. Pick the smallest workable carrier: a workflow artifact, a state file on the PR branch, or a hidden PR comment. Resume when a labelled comment or review is posted. This is the P5 checkpoint problem in miniature; record what breaks.
- [ ] **S4 — Approval via provider controls.** Merge requires PR review, CODEOWNERS and required checks under branch protection or a ruleset. Optional: a GitHub Environment with required reviewers gates any step that needs human sign-off before execution.

Acceptance: with the maintainer's laptop off, a labelled low-risk issue becomes a tested PR; the human merges or rejects it in the GitHub UI; telemetry for the run can be downloaded; re-labelling does not create a duplicate PR; a run cancelled mid-way leaves no unreported side effects; Local Mode tests still pass.

### 4.2 Decision gate G1

Build the Hub (V1) only for needs the skeleton showed GitHub cannot meet. Record the decision in an ADR. Candidate triggers:

- Several developers or runners racing for the same issues, across repos or trackers (Jira included).
- Team-level concurrency or budget limits that must hold under races.
- A cross-repo or multi-tracker approval and proposal inbox.
- Policy versions that must be pinned and activated centrally across many projects.
- Telemetry analytics across installations.

If none apply, continue on the skeleton: harden S2–S4, then go to V3 intent with proposals as labelled issues.

### 4.3 V1 — Team coordination (only if G1 says build)

**P0 — Extension points**
- [ ] Inventory CLI dispatch, Factory construction, state-save points and destructive side effects. Add characterization tests for create/next/done, deletion, human waits, worktrees, queue, config merge and dashboard payloads.
- [ ] Add a `Coordinator` protocol with a no-op local default, injected into `Factory` alongside the existing `EventSink`. Constructor and CLI stay backwards compatible.

**P1 — Hub foundation**
- [ ] `hub/` package: FastAPI app factory, `/api/v1` routers, SQLAlchemy plus Alembic, Dockerfile and `compose.hub.yml`.
- [ ] Tables for teams, memberships, projects, runs and events. A project's identity is the provider host plus the immutable repo ID.
- [ ] OIDC (issuer, audience, expiry). Roles: admin, maintainer, developer, viewer. Actors are derived from the verified token, never from the payload. Add `/healthz`, `/readyz`, request IDs and error contracts.
- [ ] Opt-in standard-library HTTP client in Core, plus `mfactory hub connect|status`.
- Acceptance: clean migration; idempotent registration; cross-team access rejected; no Hub dependency in Core.

**P2 — Observability**
- [ ] Hub exporter on top of the existing `LocalJsonlSink`: durable cursor/outbox, persist-before-send, acknowledge after commit, deduplicate by `event_id` and `occurrence_key`.
- [ ] `/events/batch` ingestion: JSONB plus typed envelope columns, event-time and ingestion-time indexes, retention, ingestion health.
- [ ] Dashboard reads: jobs, steps, owners, freshness, cost provenance, and coverage shown as missing rather than zero. First check whether the existing `web/` views and the `workspace/service.py` payloads can be reused; adopt a new frontend stack only if reuse fails.
- [ ] `mfactory hub sync`.
- Acceptance: two checkouts appear in one team view; disabled export makes no network calls; duplicate or reordered events don't corrupt projections; visibility recovers after an outage; no sensitive fields.

**P3 — Team policies**
- [ ] Approved profile ref, resolved commit and content hash; only maintainers activate a version. Organization and team layers extend the existing `config.py` resolver and keep per-key provenance. Required lists and locked values are checked separately, so ordinary lists keep replacing.
- [ ] Graph check that every path to a protected action passes the required gate (`graph.py`). Pin policy to a run at creation. Emergency revocation is an audited operation.
- [ ] `mfactory policy explain|validate`, plus a sample CI job that independently verifies policy against the protected commit.
- Acceptance: conflicting overrides fail with source and reason; a bypass graph is rejected; running jobs don't switch profile; CI rejects non-compliant PRs even if Factory was skipped.

**P4 — Atomic coordination (MVP complete)**
- [ ] Claims with `claim_epoch`; unique active claim per canonical issue key. Quota check and reservation happen in one transaction, with a row lock taken in a consistent order.
- [ ] Claim before any `Queue.create()` side effects; the client-generated run UUID makes retries safe; reconcile orphaned intents.
- [ ] Claim ownership is separate from compute slots: a human wait frees the slot, and the slot is reacquired atomically.
- [ ] Renewable server-clock leases. Stale epochs are rejected. An expired lease means suspended/uncertain, never an automatic transfer.
- [ ] During a Hub outage, block new claims and mutations and allow reads.
- [ ] Audited operator reconciliation and release.
- Acceptance: racing clients produce one winner; limits hold under races; stale actors are rejected; a lost response doesn't duplicate a run; two real developers complete independent jobs.

### 4.4 V2 — Distributed factory (P5)

Start only after V1 or the hardened skeleton has been validated in real use. First reuse the S3 findings.

- [ ] Portable, versioned checkpoints and artifact manifests (hashes, no absolute paths); explicit handoff at safe step boundaries only.
- [ ] Server-authoritative committed checkpoints: Core owns the pure transition rules, and the server validates expected revision and lease. Never two authoritative writers.
- [ ] Central approval service bound to exact revisions (Principle 5), or keep provider-native approvals if G1 showed they are enough.
- [ ] Durable headless execution: choose per the build-vs-buy ADR (§6) before writing custom work-item/lease/retry tables. Isolation requirements: ephemeral sandbox, project-scoped short-lived credentials, restricted network, no developer home directory or Docker socket, time and memory limits.
- Acceptance: a run survives a worker crash and a server restart without duplicate tracker or PR effects; a stale lease is rejected; a human wait holds no worker; Local Mode still passes.

### 4.5 V3–V5 — Intent only

Detailed specs are written just in time, after usage data from the earlier releases exists.

- **V3 — Proactive.** Scheduled or webhook-driven discovery from tracker backlog, CI failures and repo health. It produces grounded, deduplicated proposals, carrying evidence, risk and an estimate, as labelled tracker issues. Suggestion-only by default. Repeated signals never create duplicates.
- **V4 — Autonomous.** Per-project autonomy levels L0–L3 (default L0). Deterministic risk and authorization decisions, with high-risk scope always requiring a human. Atomic budget reservations, where unknown usage is not zero. A kill switch. PRs only, merged through protected provider controls; no production writes. Release criteria: §9.
- **V5 — Self-improving.** Derived datasets built from telemetry plus authoritative outcomes. Improvement proposals arrive as PRs against protected policy repos, with baseline versus candidate evaluation. Human approval and trusted CI promote a change; rollback is explicit. No agent can change its own authority or spending.

## 5. Interfaces (introduce only in their milestone)

```python
class Coordinator(Protocol):          # P0; no-op default
    def claim(self, request): ...
    def renew(self, claim): ...
    def reserve_slot(self, claim): ...
    def release_slot(self, claim): ...
    def release(self, claim): ...
    def assert_active(self, claim): ...

# EventSink already exists: core/lib/modfactory/telemetry/sink.py (publish(event))
```

V1 API (`/api/v1`): `GET/POST /projects`, `GET /projects/{id}/policy`, `POST /projects/{id}/policy-versions`, `POST /projects/{id}/claims`, `POST /claims/{id}/{renew|slots/acquire|slots/release|release|reconcile}`, `POST /events/batch`, `GET /projects/{id}/{telemetry|telemetry/health|metrics|runs}`, `GET /runs/{id}/events`. Status codes: 409 for ownership, capacity or version conflicts; 401/403 for auth; 503 when a required service is unavailable. No arbitrary PATCH of job state. Later contracts are defined in their milestone specs.

## 6. Build vs buy (ADR required before V2)

| Need | Evaluate first | Build custom only if |
|---|---|---|
| Headless runner | GitHub Actions / self-hosted runners | Multi-provider or isolation needs exceed Actions |
| Human approvals | PR review, CODEOWNERS, rulesets, GitHub Environments | Approvals must span repos/trackers or bind to non-Git artifacts |
| Durable execution / retries | Temporal, DBOS, Hatchet; Postgres `SKIP LOCKED` queue as the minimal fallback | Operational cost of those exceeds a small in-house queue |
| Proposal inbox | Labelled tracker issues | Cross-tracker deduplication or ranking is required |
| Identity | Existing OIDC provider | — (never build) |
| Analytics UI | Existing `web/` dashboard | Required views can't be served by it |

## 7. Compatibility and operations

- **Versioning:** the Core↔Hub API is versioned under `/api/v1`. The Hub supports the current and previous Core minor versions; Core refuses Team Mode against an unsupported Hub version with a clear error. Telemetry `schema_version` changes are additive, and readers keep unknown fields.
- **Local state:** keep the `job.json` format or version it and migrate it explicitly. Telemetry files stay git-ignored.
- **Ops model (required in the V1 spec):** hosting target, PostgreSQL backups with a tested restore, secrets management, upgrade procedure, on-call and runbooks for prompt injection, credential exposure, stale work, side-effect reconciliation and emergency shutdown. Hub, scheduler and runner have separate service identities.
- **Disabling Team Mode** for claimed runs only goes through an audited admin recovery procedure.

## 8. ADRs (first deliverable)

1. Sources of truth and authority (Principles 1, 3).
2. Trust boundaries and threat model (Principles 3–5).
3. Stable identities: project, installation, run, claim and local job number; telemetry ID mapping without rewriting history.
4. Offline and failure semantics (Principles 2, 6).
5. Autonomy levels and authorization model.
6. Build vs buy (§6), decided after V0.5.
7. G1 decision record.

## 9. Release gates

- **Every release:** the existing regression suite, Local Mode with no network, and the telemetry tests with telemetry enabled and disabled.
- **V0.5:** the §4.1 acceptance tests, run in a sandbox repo.
- **V1:** Hub unit and API tests; real PostgreSQL integration tests (SQLite is no substitute for locking); parallel-process race tests; auth isolation; policy bypass cases; crash, retry and outage tests; migration tests; E2E with two checkouts and two authenticated developers.
- **V4 product acceptance:** repeat in a sandbox, laptop off. Signal → proposal → authorized low-risk issue created once → runner implements and tests → trusted CI on the exact PR revision → human approves or rejects → system resumes and merges via protected controls, or stops. Also run: a high-risk task, a duplicate signal, a server restart during approval, a worker crash, a stale lease, a changed PR revision, an expired approval and an exhausted budget.
- Each milestone ships as a separate reviewable PR or small series.
- **Success measures** (baseline during V0.5/V1, targets agreed before V4): share of routine tasks completed without manual start, human decisions per task, proposal acceptance rate, duplicate-work rate, post-merge regressions, blocked bypass attempts, and cost per accepted change.

## 10. First engineering tasks

1. Write ADRs 1–5.
2. Close the telemetry gap list (§3): verify, or add, the real E2E plus retry/resume test.
3. S1 adapter headless inventory.
4. S2–S4 walking skeleton in a sandbox repository.
5. Run G1 and write ADRs 6–7.

Do not rewrite the engine, replace the local store or modify unrelated adapters.

**Reference:** Telemetry v1 specification as built is in `docs/telemetry.md`; the rev. 1 Appendix A is superseded by it plus §3.

**See also:** [Components plan](components-plan.md): contracts, python steps, developer handoff, MCP, plugin, evals and the dashboard panel, placed against this roadmap.
