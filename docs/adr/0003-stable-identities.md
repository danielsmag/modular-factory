# ADR 0003: Stable identities

Status: Proposed. Plan §8 item 3.

## Decision

Each entity has one identifier with a stated scope. A local identifier is never promoted
to a global one, and history is never rewritten to change an ID.

## Identifiers today (v0.41.5)

| Entity | Identifier | Scope | Source |
| --- | --- | --- | --- |
| Local job | `001-add-a-thing`: a number that only goes up, plus up to four title words | **One checkout.** Two clones both have a `001`. | `store.py` `new_id` |
| Telemetry project | `project_id` | One checkout (`.factory/telemetry/project.json`) | `telemetry/storage.py` |
| Run | random UUID per process | One CLI invocation | `telemetry/observe.py` `begin_run` |
| Step execution | UUIDv5 of `job|step|entered_at` | One job | `observe.py` `_emit` |
| Event | UUIDv5 of the `occurrence_key` | Global, deterministic | `schema.py` `stable_id` |

## Identifiers a Hub needs

| Entity | Identifier |
| --- | --- |
| Project | Provider host plus the immutable repo ID. Never `owner/name`; repos get renamed. |
| Installation | A random ID per checkout, stored locally, registered once |
| Run | Client-generated UUID, so a retried request is idempotent (plan P4) |
| Claim | Hub-issued ID plus a monotonically increasing `claim_epoch` |
| Canonical issue key | Provider host, repo ID, issue number (Jira: site, project, key) |

## Mapping without rewriting history

A job keeps its local number. When it is registered with a Hub, the Hub's run ID is
stored beside it in `job.json`; the old events are not edited. Exporters add
`hub_run_id` and `hub_project_id` to what they send. Local event IDs stay valid because
they are derived from facts that never change.

## Known weakness (found while testing)

`step_execution_id` and the `step.entered` `occurrence_key` use `entered_at`, which has
one-second resolution. A step entered twice within one second gets the same ID and the
second entry is dropped as a duplicate. A real agent step cannot do this; a very fast
scripted loop could. `tests/telemetry/test_retry_resume.py` pins it as a strict `xfail`.
Fixing it changes event identity for in-flight jobs after an upgrade, so it is a decision
for the maintainer, not a drive-by fix. The likely fix is to add `attempt` and `round`
to the key, accepting one duplicate `step.entered` for jobs mid-flight at upgrade.

## Open

- Whether to add a per-checkout installation ID now (cheap) or with V1.
