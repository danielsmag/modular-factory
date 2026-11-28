# S1: Adapter headless inventory

Plan §4.1 S1. Written 2026-11-28 against v0.41.5 (the plan was audited at v0.38.0).
Evidence labels: **repo** = read in this repository; **cli** = read from a tool's own
`--help` in this session (no model call); **unverified** = not checked, must be
confirmed before relying on it. Nothing here was run against a live model.

## Finding that changes S2

**Core does not start agents.** A search of `core/lib/modfactory` finds no call to
`claude`, `codex` or `cursor-agent` (repo). `mfactory next` prints
`start-agent <name>` plus a `prompt:` line, and **the orchestrator** is a session of
the host tool that has loaded `core/skill/SKILL.md`: it starts each named subagent,
passes the prompt unchanged, and runs the `then:` command (repo: `SKILL.md` "The loop";
`docs/telemetry.md` says the same for `step.dispatched`).

So plan S2 ("installs Core, runs `create` → `next`/`done` until a PR or a human wait")
is not a shell loop. There are two ways to run it unattended:

| | A. Host CLI runs the skill | B. A new driver launches agents itself |
| --- | --- | --- |
| How | CI runs the host tool non-interactively with `/mfactory run <n>` | A small stdlib script reads `start-agent`/`prompt:`, runs one non-interactive agent call per line, then `done` |
| New code | Almost none | A driver per adapter, plus handling `parallel:`, `name:` reuse and `stdin:` |
| Fidelity to what is tested | Same path interactive users take, but **never run headless** | A path no test or user has taken |
| Risk | The orchestrator is an LLM; whether it follows the loop with no human is unverified (`docs/design.md` "What is untested") | We own a second orchestrator that must stay in step with the skill |
| Telemetry | Unchanged | Could add the missing `agent.started` honestly, since the driver sees the process |

**Recommendation: try A first, on Claude Code, in a sandbox repo.** It needs the least
new code and answers the real question (does an unattended orchestrator follow the
loop?). Build B only if A is unreliable. This needs the maintainer's call; see the
open questions at the end.

## Per-adapter table

| | Claude Code | Codex | Cursor |
| --- | --- | --- | --- |
| Binary | `claude` (repo `adapters/claude.toml`) | `codex` (repo) | `cursor-agent` (repo) |
| Non-interactive run | `-p/--print`, with `--output-format` and `--input-format` (cli) | unverified | unverified |
| Permission control | `--permission-mode`, `--allowedTools`, `--disallowedTools`, `--dangerously-skip-permissions` (cli) | unverified | unverified |
| Spend cap | `--max-budget-usd` (cli) | unverified | unverified |
| Session handling | `--session-id`, `--resume`, `--no-session-persistence` (cli) | unverified | unverified |
| Auth in CI | `--bare` documents "strictly `ANTHROPIC_API_KEY` or `apiKeyHelper`", OAuth and keychain not read (cli). Non-bare auth in CI: unverified | unverified | unverified |
| Cancellation | Process signal; whether children and subagents stop cleanly: unverified | unverified | unverified |
| Usage reporting | Transcripts the factory already reads for tokens and an estimated cost (repo, `docs/telemetry.md`) | None: tokens and cost are null (repo) | Tokens only if a transcript message has `usage`; no price table (repo) |
| Agent files | `.claude/agents/*.md` (repo) | `.codex/agents/*.toml` (repo) | `.cursor/agents/*.md` (repo) |
| Intake guard | No shell tool; writes `intake.md` (repo) | `shell_tool = false`; replies with it (repo) | `readonly: true`; replies with it (repo) |
| Model per step | Aliases `sonnet`/`opus`/`haiku`/`fable` in the adapter (repo) | `inherit` | `inherit` |
| Licence and terms for automated use | **unverified. Read the vendor's current terms for CI use before choosing.** | unverified | unverified |
| Has any job run in it? | **No** (`docs/design.md`) | No | No |

## Things that must be true before S2 can pass

1. A headless host session can load the `mfactory` skill and the generated agents from
   the checkout (project skills and agents are loaded from the repo in interactive
   mode; headless loading is unverified, and `--bare` is documented to skip several
   discovery paths, so it may be the wrong flag).
2. Subagents can run unattended without a permission prompt, with the permission mode
   narrowed to what the pipeline needs, **not** a blanket skip. Never grant a runner
   production credentials (ADR 0002).
3. `.factory/jobs/` is git-ignored (plan S3), so one run per human wait needs a state
   carrier. Nothing in Core does that yet.
4. Human-step authorization must not rely on the default "anyone with write access":
   in CI the operator is the bot (ADR 0002). Name human logins, or use provider review.
5. The merge step must stay a human-gated or provider-gated action, and branch
   protection must dismiss stale approvals, because `_merge` pushes a new commit after
   approval (ADR 0001).

## Verification checklist (run on a sandbox repo)

- [ ] Claude Code: run `claude -p` with a trivial prompt and a spend cap; confirm exit
      codes, output format and that auth works from a clean runner environment.
- [ ] Claude Code: run `/mfactory run <n>` headless on a throwaway issue; record whether
      the orchestrator starts agents by exact name, in parallel, and passes prompts unchanged.
- [ ] Cancel a run mid-step; confirm no orphan agent processes and no half-written
      artifacts (plan §4.1 acceptance).
- [ ] Read the vendor terms for each adapter's automated use; record the date.
- [ ] Codex and Cursor: fill in every `unverified` cell above, or mark the adapter
      out of scope for the skeleton. Do not modify unrelated adapters (plan §10).

## Open questions for the maintainer

1. Approach A (host CLI runs the skill) or B (new driver)? Recommendation above is A.
2. Which adapter for the skeleton? Claude Code is the only one with cost telemetry and
   the only one installed where this was written.
3. Is there a sandbox repository and a CI secret budget for S2, and may I create them?
