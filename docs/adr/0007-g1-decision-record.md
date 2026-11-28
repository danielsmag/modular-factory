# ADR 0007: G1 decision record

Status: **Accepted 2026-11-28** by the repository owner. Decision: do not build the Hub yet. Plan §4.2. Written after one sandbox, one developer and a set of paid runs; the gaps below were accepted unverified.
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

## Verified since the first draft

- A job resumed on a fresh runner after a cancel, with its worktree gone, finished from the saved build report in one $0.29 run (issue #12, PR #13). The crash is fixed in Core and shipped to the sandbox.
- Permission refusals in headless runs had two causes: the factory script was called by absolute path, which a relative allowlist entry never matched, and Claude Code's built-in guard against `cd <dir> && git ...`, which no allowlist can lift. Fixed with an absolute-path allowlist entry, `mfactory checks -C DIR`, and role prompts that use `git -C`. Refusals fell from several per run to 2 of 32 calls.
- A `/mfactory run 1` comment by the repository owner started a run 3 seconds later (author association `OWNER`, gate passed). The run restored state, intake found the work already on `main`, rejected the issue and created no branch or PR, for $0.48. Not tried: a comment from a non-collaborator, which the gate should ignore.
- Re-labelling: on issue 18, whose job sat at `ready-to-merge` with PR 19 open, removing and re-adding `factory:run` started a run through the `issues: labeled` trigger. It restored the saved job, started no agent, created no second PR, and cost $0.05.

## What would change this decision

Any one of these, observed and not assumed:

1. Two real developers (or one developer and the scheduler) race for the same or different
   issues and the job-number or branch collision causes a wrong result.
2. A shared budget must hold across runs and a concurrent overspend happens or is plausible.
3. A second repo or Jira joins, and approvals or the proposal inbox must span them.
4. Cost or reliability data shows the branch-based state carrier failing (lost update,
   branch too large, or push races beyond the retry).
5. The team wants cross-installation analytics that the dashboard cannot give.

## Accepted gaps

The owner accepted this decision with these checks still unshown. They are follow-ups, not blockers, and none of them is evidence for or against a Hub:

- A comment from a non-collaborator is ignored. Needs a second account.
- Cancel mid-run, for a **merge**. A cancel after the builder pushed (issue #12) left a draft PR but saved state and telemetry, and the resume adopted the PR without a duplicate. A cancel during the merge step, where GitHub can merge and the job not record it (ADR 0004), was not tried.
- Two issues merging at once, and two developers rather than one.
- Re-run a full job (issue 15 or later) after PR 17 and confirm zero permission refusals; the last measured run had 2 of 32 shell calls refused, both reviewers chaining `cd` with git.
- A recorded real-tool end-to-end test in the repo (the CI run produced a transcript, not a test).
- Headless behaviour on any adapter other than Claude Code.

The decision is "not yet", so an unshown check can only reopen it, not close it. If any of these turns
up a failure, reopen G1 under "What would change this decision".

## Consequences

- Next work: the checks above, then the V3 intent (proposals as labelled issues) on the
  same skeleton, with no new service.
- ADR 0006 stands unless a trigger fires.
- The Hub plan stays in `docs/hub/implementation-plan.md` as an option, not a commitment.
