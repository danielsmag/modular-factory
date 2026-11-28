# ADR 0007: G1 decision record

Status: **Proposed. The evidence is too thin to build a Hub; it is enough to say not yet.**
Plan §4.2. Written after one sandbox, one developer and four paid runs.

## Decision

Do not build the Hub (V1). Continue on the skeleton: harden S2 to S4, finish the untested
checks below, and revisit G1 when a trigger fires. If a trigger fires, record which one and
start with only the part it needs, not the plan's full V1.

## Evidence per candidate trigger

| Trigger | What we know | Verdict |
| --- | --- | --- |
| Several developers or runners racing for issues | Two issues dispatched together ran in parallel to a PR each (#9, #10) and ended at `ready-to-merge`, about $0.65 each on the resume. State saves to `factory-state` lost nothing and never raced. **Both jobs were numbered 002**; different title slugs kept the branches apart, so no harm occurred. One developer only | Shown for two issues on one repo. A collision is real, harm not shown |
| Team limits or budgets that must hold under races | Each run is capped by `--max-budget-usd 5`; runs cost $0.09 to $1.50. No team-wide limit exists or was needed | Not shown |
| Cross-repo or multi-tracker approval or proposal inbox | One repo, GitHub only. V3 proposals not built | Not shown |
| Policy pinned and activated centrally across projects | One project. Policy lives in git, protected by CODEOWNERS and a ruleset, and that held | Not shown |
| Telemetry analytics across installations | One run's telemetry downloads and validates. No cross-run view needed yet | Not shown |

No trigger fired. Every need the skeleton had was met by GitHub, with the caveats in ADR 0006.

## What would change this decision

Any one of these, observed and not assumed:

1. Two real developers (or one developer and the scheduler) race for the same or different
   issues and the job-number or branch collision causes a wrong result.
2. A shared budget must hold across runs and a concurrent overspend happens or is plausible.
3. A second repo or Jira joins, and approvals or the proposal inbox must span them.
4. Cost or reliability data shows the branch-based state carrier failing (lost update,
   branch too large, or push races beyond the retry).
5. The team wants cross-installation analytics that the dashboard cannot give.

## Before this ADR can be accepted

The skeleton's own acceptance is not complete. Still unshown:

- Comment-triggered resume (written, untested).
- Re-labelling creates no duplicate PR.
- A run cancelled mid-way leaves no unreported side effect. A half-finished step is a known
  hazard: the merge step can succeed on GitHub and fail to record it (ADR 0004).
- Two issues merging at once, and two developers rather than one.
- A resumed job whose worktree is gone: `mfactory done` crashed on it in the #7 run. Fixed in Core (`next` and `done` now recreate it) with tests; not yet re-verified on Actions, because the sandbox still runs the older runtime.
- The builder was refused `mfactory checks` in three runs although the allowlist covers `mfactory`; likely a compound command form. Find the cause.
- A recorded real-tool end-to-end test in the repo (the CI run produced a transcript, not a test).
- Headless behaviour on any adapter other than Claude Code.

Accepting this ADR before these are shown would record "no trigger fired" for triggers we
have not tried to fire.

## Consequences

- Next work: the checks above, then the V3 intent (proposals as labelled issues) on the
  same skeleton, with no new service.
- ADR 0006 stands unless a trigger fires.
- The Hub plan stays in `docs/hub/implementation-plan.md` as an option, not a commitment.
