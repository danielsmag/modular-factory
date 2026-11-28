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
| Step execution | UUIDv5 of `job|step|entered_at#entry_seq` | One job | `observe.py` `_emit` |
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

## Sub-second re-entry (found by testing, fixed)

`step_execution_id` and the `step.entered` `occurrence_key` used `entered_at`, which has
one-second resolution, so a step entered twice within one second got one identity and the
second entry was dropped. The engine now numbers each entry (`entry_seq` on the job,
`entered_seq` on its history entry) and the number joins the identity as `<entered_at>#<n>`.
Jobs that were in flight at upgrade have no number and keep the old form, so they produce no
duplicate events; they keep the old limitation until they finish.
`tests/telemetry/test_retry_resume.py` covers both.

## Open

- Whether to add a per-checkout installation ID now (cheap) or with V1.
