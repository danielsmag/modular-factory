# Walking skeleton (V0.5): status

Plan §4.1. Sandbox repository: `danielsmag/modular-factory-sandbox` (private, throwaway).
Updated 2026-11-28. Approach A from the [S1 inventory](s1-adapter-headless-inventory.md):
the host CLI (Claude Code) runs the `/mfactory` skill.

## State

| Item | State |
| --- | --- |
| S1 inventory | Done, with unverified cells listed |
| S2 workflow (`.github/workflows/factory.yml`) | **Works.** Issue #5 ran intake, spec, build, checks, review and approve unattended for $1.15 and stopped at `ready-to-merge` |
| S3 state across a human wait | **Works for resume by dispatch.** Job state is saved to a `factory-state` branch and restored; the resume cost $0.09. The `/mfactory` comment trigger is written but **untested** |
| S4 provider controls | Ruleset on `main` (code-owner review, stale approvals dismissed), CODEOWNERS, protected paths, named human on `ready-to-merge`. Applied by the owner |
| Acceptance: issue to tested PR, laptop off, human merges | **Demonstrated** on issue #5 (PR #6 merged by hand, job ended `done`) |
| Not yet shown | Comment-triggered resume; re-labelling creates no duplicate PR; cancel mid-run leaves no unreported side effect; telemetry download and a recorded E2E test |

## What the smoke run proved (Actions run on `main`, no model call)

Install of the committed factory runtime, `doctor` green, `gh` signed in with the workflow
token, labels, job creation from an issue, `next` printing `start-agent mfactory-intake`,
9 telemetry events with `telemetry validate: ok`, and the telemetry uploaded as an artifact.

## What the smoke run found (each one blocked a run until fixed)

1. **`gh api user` returns 403 for a workflow `GITHUB_TOKEN`**, so Core could not name its
   operator and no job could start. Fixed in Core: `FACTORY_OPERATOR` names it when set
   (commit `feat: let CI name the GitHub operator`). The workflow sets `github-actions`.
2. **The bot's login differs by API.** `gh issue view --json comments`, which the factory
   reads comments with, reports `github-actions`; REST reports `github-actions[bot]`.
   Use the first.
3. `doctor` fails on a fresh runner when `[tools.claude] plan_usage` is true, because the
   local status line is never there. Set it to `false` for CI.
4. A repo created through the API has none of the factory's labels, so `doctor` fails on
   `factory:needs-info` and `factory:needs-human`. Create them once.
5. The factory runs only issues labelled `factory`. The workflow adds it when a trusted
   person triggers the run, so one action starts a job.
6. `.claude/settings.local.json` holds an absolute path (the status line) and must not be committed.

## Not applied, needs the repository owner

I could not do these here: the session proxy refuses writes to rulesets and Actions
settings, and an attempt to enable the approval setting was refused by the permission
classifier, correctly.

**1. API key (required for `run` mode).** Run on your own machine; do not paste the key into a chat:

```bash
gh secret set ANTHROPIC_API_KEY --repo danielsmag/modular-factory-sandbox
```

Use a key with a low spend limit. The workflow also caps a run at `--max-budget-usd 5`.

**2. Ruleset on `main`** (Settings → Rules → Rulesets → import), or `gh api -X POST repos/danielsmag/modular-factory-sandbox/rulesets --input ruleset.json`:

```json
{
  "name": "main is protected",
  "target": "branch",
  "enforcement": "active",
  "conditions": {"ref_name": {"include": ["~DEFAULT_BRANCH"], "exclude": []}},
  "bypass_actors": [],
  "rules": [
    {"type": "deletion"},
    {"type": "non_fast_forward"},
    {"type": "pull_request", "parameters": {
      "required_approving_review_count": 1,
      "dismiss_stale_reviews_on_push": true,
      "require_code_owner_review": true,
      "require_last_push_approval": true,
      "required_review_thread_resolution": false
    }}
  ]
}
```

`dismiss_stale_reviews_on_push` matters: the factory's merge step pushes a new commit after
approval ([ADR 0001](../adr/0001-sources-of-truth-and-authority.md)). Private repositories
may need a paid plan for rulesets; if so, use classic branch protection with the same options.

**3. Let Actions open PRs (Settings → Actions → General).** GitHub ties "create pull
requests" to the same switch as "approve pull requests". Turn it on only together with
the ruleset above: `.github/CODEOWNERS` names a human, and a bot is not a code owner, so
its approval cannot satisfy the rule. Keep "Workflow permissions" on read-only by default;
the workflow asks for what it needs.

## Findings from the full runs

7. `__pycache__/` left by the tests made the job worktree dirty, so `approve` refused to record APPROVE. Ignore bytecode and set `PYTHONDONTWRITEBYTECODE`.
8. A job resumed on a fresh checkout rebuilt its branch from base and dropped pushed work. Fixed in Core (`_ensure_worktree` fetches the branch first).
9. Rulesets, branch protection and the Actions PR setting need a public repo or a paid plan; the session proxy cannot write them.

## Still to do

- Run `mode=run` on issue 1 once the key exists. Record what the headless orchestrator
  actually does: whether it starts agents by name, in parallel, and passes prompts unchanged.
- S3: the job state under `.factory/jobs/` is git-ignored, so a run that stops at a human
  step loses it. Pick the carrier (artifact, branch file, or PR comment) and test resume.
- Prove cancel mid-run leaves no unreported side effect, and that re-labelling creates no second PR.
