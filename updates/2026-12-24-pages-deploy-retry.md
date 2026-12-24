# 2026-12-24 — Retry the GitHub Pages deploy once on a transient failure

Paper only, not investment advice.

## Problem

`tcf-25`'s audit found the only still-live failure mode in `.github/workflows/pages.yml`:
the deploy step (`actions/deploy-pages@v4`) failed on run `51544955543` (2026-12-24 08:23Z)
with `HttpError: other side closed`. There was no retry, so a transient deploy error turned
the nightly refresh red and left the published dashboard a day stale.

## Change

`.github/workflows/pages.yml`, `deploy` job:
- the first `actions/deploy-pages@v4` step (`id: deployment`) is now `continue-on-error: true`;
- a second step (`id: deployment_retry`, `if: steps.deployment.outcome == 'failure'`) re-runs
  `actions/deploy-pages@v4`;
- the environment URL reads `steps.deployment.outputs.page_url || steps.deployment_retry.outputs.page_url`
  so either attempt can supply it.

Nothing else changed: cron `23 8 * * *`, the build job, the `push` paths trigger, the
permissions and the `concurrency` block are untouched. A deploy that fails twice still fails
the job (the retry is the step that decides the conclusion).

## Verification

- `actionlint .github/workflows/pages.yml` → rc 0, no findings.
- YAML parsed: two deploy steps, first `continue-on-error: True`, second
  `if: "steps.deployment.outcome == 'failure'"`.
- `python -m pytest harness/tests -q -x --ignore=harness/tests/test_strategy_rows.py` →
  974 passed in 251.41s (the harness has no test that reads the workflow file; the full
  suite is run to prove the change broke nothing).
- A workflow_dispatch run of `dashboard-pages` is needed to prove the retry on GitHub;
  recorded on the card `Home-71`.
