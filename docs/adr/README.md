# Architecture decision records

Decisions for the [Modular Factory Hub plan](../hub/implementation-plan.md) (rev. 2).
Each record states the rule, why, what it means for the code that exists today, and
what is still open. Status is **Proposed** until a maintainer accepts it. ADR 0007 is accepted;
the rest are still Proposed.

| # | Title | Status |
| --- | --- | --- |
| [0001](0001-sources-of-truth-and-authority.md) | Sources of truth and authority | Proposed |
| [0002](0002-trust-boundaries-and-threat-model.md) | Trust boundaries and threat model | Proposed |
| [0003](0003-stable-identities.md) | Stable identities | Proposed |
| [0004](0004-offline-and-failure-semantics.md) | Offline and failure semantics | Proposed |
| [0005](0005-autonomy-levels-and-authorization.md) | Autonomy levels and authorization | Proposed |
| [0006](0006-build-vs-buy.md) | Build vs buy | Proposed |
| [0007](0007-g1-decision-record.md) | G1 decision record | **Accepted** 2026-11-28. Do not build the Hub yet. |

**Baseline note.** The plan was audited at `94fe3a3` (v0.38.0). These records were
written against v0.41.5. The plan's claims about telemetry still hold; see the
[S1 inventory](../hub/s1-adapter-headless-inventory.md) for the one that does not
(Core does not start agents).
