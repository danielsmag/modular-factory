# ADR 0001: Sources of truth and authority

Status: Proposed. Plan principles 1 and 3.

## Decision

Every fact has one owner. Anything else holding a copy is an observer.

| Fact | Owner | Observers |
| --- | --- | --- |
| Code, branches, PRs, approved policy files | Git and the git provider | Everything |
| Requirements and issue state | The tracker (GitHub, Jira) | Planner, dashboard |
| Where a job is, its history, its waits | Core's `job.json` (later a committed checkpoint) | Telemetry, dashboard |
| Membership, claims, reservations, approvals | The Hub, if one is built | Core, CLI |
| What happened, how long, what it cost | Telemetry | Nothing may act on it |

Authority to take a protected action (merge, change policy, widen scope) comes only
from trusted CI and provider controls: branch protection, rulesets, required
reviewers. Nothing the local CLI, an agent or a client reports is authorization.

## Why

Two writers for one fact is how a factory merges something nobody approved. Telemetry
is the easy place to blur this because it is the most visible, so the rule is explicit:
a missing event grants nothing and spends nothing.

## What it means today

- `job.json` is already the execution authority (`docs/telemetry.md`, opening
  paragraph). Telemetry is written after a save and never read back to decide a step.
- The deterministic gate (`checks.py`, `protected_changes`) runs inside the local
  script. It protects against an agent editing protected paths, but it is **not** trusted CI:
  anyone running the CLI controls it. Until a CI job re-checks the same rule against the
  PR's exact commit, the real enforcement is whatever branch protection the repo has.
  This is the main gap this ADR names.
- The merge step (`scripted.py` `_merge`) merges `origin/<base>` into the PR branch,
  pushes it, then runs `gh pr merge` as the operator. The branch the human approved is
  therefore not the commit that lands, unless the provider dismisses stale approvals on
  push. Protected-branch settings must require that, and S4 must verify it.
- Core must keep working with no Hub (Local Mode). Introducing a Hub never makes
  `job.json` non-authoritative for a job that has no claim.

## Rules for new code

1. No code path may read telemetry to choose a transition, grant a budget or skip a gate.
2. A new protected action needs a named owner from the table before it is built.
3. When a Hub exists, it owns claims and approvals. Core owns step transitions. A run has
   one authoritative writer at a time (plan §4.4).

## Open

- Whether the committed checkpoint (V2) replaces `job.json` or mirrors it. Decide in the
  V2 spec, using the S3 findings.
