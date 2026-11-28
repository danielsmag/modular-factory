# ADR 0005: Autonomy levels and authorization

Status: Proposed. Plan §4.5 (V4) and principle 5.

## Decision

Autonomy is a per-project setting that only ever grants what a human already approved.
Default is L0. Raising it is a human decision recorded in git.

| Level | The system may | A human must |
| --- | --- | --- |
| L0 | Observe and report | Everything else |
| L1 | Propose work as labelled issues | Accept, scope and start each job |
| L2 | Start jobs a human pre-authorized by label or rule | Review every PR; merge |
| L3 | Execute within pre-authorized scope, open PRs | Merge; approve any sensitive change |
| L4 | Merge low-risk PRs through protected controls | Opt in per project. Off by default. Later. |

## Authorization rules

1. **Risk is decided by deterministic code**, not model judgment: protected paths,
   size limits, file types, dependency or workflow changes, and an unknown-risk default
   of "needs a human".
2. **High-risk scope always requires a human**, at every level.
3. **No self-grant.** An agent cannot change its own level, budget, permissions or the
   policy that defines them. Those files are protected paths needing a human reviewer.
4. **Approvals bind to exact revisions** (commit, policy hash, artifact hash, action,
   scope). A material change invalidates the approval.
5. **No self-approval** where policy requires an independent reviewer.
6. **Budgets are reserved atomically.** Unknown usage is not zero: a run with unknown
   cost keeps its reservation until reconciled.
7. **Kill switch:** one audited action stops new claims and running work.
8. **PRs only.** No production writes, no direct pushes to protected branches.

## What it means today

- Today's behaviour is L0/L2 mixed: a human runs `/mfactory run`, the factory builds, a
  human approves a waiting step, and merge is a scripted step (`scripted.py`). It
  runs as the operator with whatever credentials `gh` has, so it is only as safe as the
  repo's branch protection (ADR 0001), and it changes the branch after approval.
- Telemetry already reports unknown cost as null with `cost_kind` (`docs/telemetry.md`),
  which rule 6 depends on.

## Open

- The concrete risk rules and thresholds. Write them in the V4 spec from V0.5 data.
- Whether "pre-authorized" is a label, a file in git, or a Hub record. Prefer git until
  G1 shows otherwise.
