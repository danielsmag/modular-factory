# ADR 0006: Build vs buy

Status: Proposed. Plan §6 and §8 item 6. Decided after V0.5, from the sandbox runs in
[walking-skeleton-status.md](../hub/walking-skeleton-status.md).

## Decision

Use platform primitives for every need below that the skeleton met. Build custom
infrastructure only for a need that a measured failure shows a primitive cannot meet
(ADR 0007 lists the triggers). Nothing in this table requires a Hub today.

| Need | Chosen | Evidence from the skeleton | Build custom only if |
| --- | --- | --- | --- |
| Headless runner | GitHub Actions, ephemeral `ubuntu-latest`, host CLI runs the skill | Issue #5 ran intake to approve unattended for $1.15; restore, run and save steps worked | Isolation or multi-provider needs exceed Actions (below) |
| Human approvals | Ruleset on `main`: code-owner review, stale approvals dismissed, `CODEOWNERS`, a named human on `ready-to-merge` | Bot-opened PR #2 and #6 were blocked until the owner reviewed; merge by hand ended the job | Approvals must span repos or trackers, or bind to non-Git artifacts |
| Durable state across waits | A `factory-state` branch, one folder per issue | A resume restored the job, finished it and saved it for $0.09 against about $1.15 for a restart | Concurrent issues need atomic job numbers, or state outgrows a branch |
| Durable execution and retries | Not needed yet. Temporal, DBOS and Hatchet were **not evaluated** | A failed run left a visible escalation, not a lost job | A measured need for retries, timers or fan-out that a re-dispatch cannot give |
| Proposal inbox | Labelled tracker issues | Not tested (V3) | Cross-tracker deduplication or ranking is required |
| Identity | The provider's own identity and the existing OIDC provider | Provider logins gated every human step | Never build |
| Analytics UI | The existing `web/` dashboard | Telemetry validated and uploaded as an artifact; no cross-run view tried | Required views cannot be served by it |

## Costs of this choice (found in the runs)

1. **Provider plan limits.** Rulesets, branch protection and the PR setting need a public
   repo or a paid plan. A private repo on a free plan cannot enforce review.
2. **Coupled switches.** GitHub ties "Actions can create PRs" to "Actions can approve
   PRs". Safety depends on the ruleset and CODEOWNERS, not on that setting.
3. **The bot is the operator.** Core's default "anyone with write access" includes the
   bot, so human steps must name logins (ADR 0002). `FACTORY_OPERATOR` was needed because
   a workflow token cannot read `/user`.
4. **Agents run with the job's token.** The runner is ephemeral and holds no production
   credentials, but the agent has shell access and a `contents: write` token. That is
   acceptable for a sandbox and is the main reason to revisit isolation before real use.
5. **Job numbers are not atomic across issues.** Two issues dispatched together both got
   job number `002` (observed). Their branches differed only because the title slugs did.
   Runs of one issue are serialised by the workflow's concurrency group; runs of different
   issues are not.
6. **Unexplained approval prompt.** In the first run the builder said it was not
   allowed to run `mfactory checks` although the allowlist covers `mfactory`. Cause not found.

## Not decided here

Whether to adopt a durable-execution engine. That needs a measured need first. Compare
Temporal, DBOS and Hatchet against a Postgres `SKIP LOCKED` queue only then, and write a
new ADR.
