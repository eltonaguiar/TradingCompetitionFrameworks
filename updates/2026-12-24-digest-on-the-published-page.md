# 2026-12-24 — Publish the digest on the GitHub Pages deploy, and show it on the page

Paper only, not investment advice.

## Problem

PR #247 landed the digest builder (`scripts/digest_prompt.py`: n-aware ranking,
de-duplication, engine-read vocabulary, per-class coverage) but the published site never
carried a digest. Two gaps on `main` (7ca9b98):

1. `.github/workflows/pages.yml` had **no digest step at all** (grep for `digest` in that
   file: 0 matches), so `dashboard/digest.md` was never in the uploaded artifact.
2. `dashboard/index.html` had only `#digest-btn`, a **local-only** button that POSTs to
   `serve_dashboard.py --digest-command`. On GitHub Pages the page is static, so on the
   published site that button could only ever report that the digest is unavailable.

The same step was attempted on `entries/buffy-fresh-strategies` (PR #245) as

    python scripts/digest_prompt.py --top 3 --min-n 3 --out dashboard/digest.md

which cannot work on top of #247: `--season` is now `required=True` there. That command
exits **2** (`error: the following arguments are required: --season`) and writes no file,
so the fallback branch of the `if` always ran and the deployed `digest.md` was the
"not built" placeholder — the primary branch was dead code.

## Change

- **`.github/workflows/pages.yml`**: new step "Build the digest into the published folder".
  The page publishes one file covering every active competition in `competitions.json`, so
  the builder is `scripts/build_digests.py` (it already writes `<season>.md` per season plus
  `all.md`), not `digest_prompt.py`, which takes one `--season`. `all.md` is copied to
  `dashboard/digest.md`. Fail-soft: a failure writes a short message file with the last 10
  lines of the log and the workflow link, so a digest error never blocks the deploy. The
  step prints the byte count and the first 20 lines, so a bad digest is visible in the job
  log. Added `scripts/digest_prompt.py`, `scripts/build_digests.py` and
  `.github/workflows/digest.yml` to the `push.paths` filter.
- **`dashboard/index.html`**: new `#digest` card after "Strategies by asset class". It
  fetches `digest.md` with `cache: "no-store"`, renders it in a contained `<pre>`, states
  `<n> characters` in the heading, and derives the small-sample warning from the text
  itself (`\bn=(\d+)/g`): the observed range plus "a rule with n under 30 … is a lead, not
  proof" when the low end is under 30. No trade count is typed into the page. `copy digest`
  tries the clipboard API, then `execCommand`, then selects the text; a failed fetch shows
  `#digest-missing` and disables the button, leaving the rest of the page alone. The old
  local button is relabelled `Build digest (local only)` so the static site does not imply
  it works there.
- **`.gitignore`**: `dashboard/digest.md` is generated per deploy, so it is not tracked.

## Verification (measured on this branch, `origin/main` 7ca9b98 + these edits)

- `python -m pytest harness/tests -q` → **1034 passed** in 279 s.
- The step body extracted to a shell script and executed for real with
  `RUNNER_TEMP=C:/tmp/rt3`: **40698 bytes**, 3 `# TCF ` season sections (OMS-1, XM-1,
  FUT-1).
- Failure path, same script with the builder renamed: exit **0**, 429-byte
  `# Digest not built in this deploy` file. Deploy not blocked.
- Page served by `python scripts/serve_dashboard.py --port 8794`, checked in headless
  Chrome: `#digest-status` = `40698 characters` (class `muted good`), `#digest-text`
  length 40698, `#digest-missing` `display:none`, note "Trade counts in this digest run
  from n=3 to n=59. A rule with n under 30 has too few trades to read: it is a lead, not
  proof.", `copy digest` → `copied 40698 characters`. **0 page errors, 0 console errors**
  (only a favicon 404).
- `python scripts/digest_prompt.py --season OMS-1 --out d-oms1.md` → exit 0, 20349 bytes;
  the prompt renders `why` / `payer` for 26 rules, 7 CRYPTO rules at PROOF (n>=30) and 128
  at LEAD.
