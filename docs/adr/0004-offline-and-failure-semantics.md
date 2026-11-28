# ADR 0004: Offline and failure semantics

Status: Proposed. Plan principles 2 and 6.

## Decision

Coordination fails **closed**. Telemetry fails **open**. Delivery is at-least-once with
idempotent effects; exactly-once is never claimed.

## Rules

1. **Local Mode** (no Hub, no network) is supported in every release and never degrades.
2. **Team Mode is opt-in** and never silently falls back to Local Mode. If a required
   check (claim, approval, policy) is unreachable, the protected action is blocked.
3. **Telemetry never changes a job outcome.** `[telemetry] fail_open` defaults to true;
   failures go to `health.json`. This is already built and tested.
4. **Idempotency keys** on every call that causes an external effect (create PR, post
   comment, move card). A retried call with the same key has the same result.
5. **Fencing:** a claim carries an epoch; a stale epoch is rejected by the server.
6. **Leases use the server clock.** An expired lease means *suspended or uncertain*,
   never an automatic transfer to another worker.
7. **Uncertain external effects are surfaced.** If a worker dies after sending a request
   but before recording the answer, the run is marked uncertain and a human or audited
   reconciliation decides. It is never silently retried or reassigned.
8. **Outage behaviour:** block new claims and mutations, allow reads.

## What it means today

- Core has no network coordination, so rules 4 to 8 apply from V1/V2.
- Telemetry already follows rule 3 and is the model for rule 4: stable `occurrence_key`,
  tail repair, rebuild from `history`, export dedupe. `test_retry_resume.py` covers a
  retry, a repeated command and a crash between the `job.json` save and the log append.
- A partially completed step is the real hazard for rule 7. `_merge` is an example: it
  pushes, calls `gh pr merge`, deletes the remote branch, then polls for the merge
  commit, and `job.json` records `MERGED` only at the end. A crash after `gh pr merge`
  succeeds leaves GitHub merged and the job not. The order of saves and external effects
  for each side effect (PR creation, comment, label, card move, merge) has not been
  audited. That audit is a P0 task.

## Open

- The exact retry policy and backoff. Decide in the P4 spec with real failure data.
