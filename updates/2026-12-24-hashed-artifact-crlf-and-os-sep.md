# Hashed audit artifacts survive a Windows checkout; the ranking test stops splitting on `os.sep`

Date: 2026-12-24. Cards: `Home-15` (rank per class), arena stage 3 (`tcf-27`) verification surface.

## What was broken

Two independent defects made `python -m pytest harness/tests` fail on a Windows checkout while
passing in CI (`pages.yml` runs the same command on ubuntu-latest). Neither was a regression in the
cards' content: the numbers they assert were correct, the tests just could not read their inputs.

### 1. `core.autocrlf=true` rewrote bytes whose sha256 is published

`scripts/arena_stage3_external_review.py` hashes every stage-3 capture and prompt with sha256 and
prints the digest in `research/2026-12-25-arena-stage3-external-review.md`. The document is the
evidence: the hash is what makes "verbatim" checkable.

`research/.gitattributes` pinned the audit artifacts that had already been bitten by this
(`defects_manifest.txt`, `sweep_*.json`, …) but not the capture directory. With no rule, git
checked the 14 captures and 13 prompts out as CRLF. Consequences measured before the fix:

| Check | Result on a Windows checkout |
|---|---|
| `git show HEAD:research/arena-stage3-answers/78_CRYPTO.md \| sha256` | `646df2c9…`, the digest the doc prints |
| worktree `sha256(78_CRYPTO.md)` | `802b1294…` — does not appear in the doc |
| `"\n---\n" in text` (`parse_capture` header terminator) | `False` → `ValueError: no \`---\` header terminator` |
| `harness/tests` | 7 errors + 5 failures, every one from those two bytes |

The capture header terminator is a *content* requirement, not a line-ending one, so the CRLF copy
is genuinely unreadable, not merely differently hashed.

### 2. `test_mechanism_evidence_numbers.py` split a forward-slash constant on `os.sep`

`ROWS` spells its paths with `/` (`entries/OMS-1/…/x.json`) on every platform. `_row()` recovered the
season with `path.split(os.sep)[1]`, which is `["entries", …]` on POSIX and a single element on
Windows, so `IndexError: list index out of range` for all 7 documented rows plus the 4 tests that
reuse that lookup (family mean, cost-to-both-legs, stop-entry symmetry).

## What changed

- `research/.gitattributes` — two rules, with the reason inline:
  `arena-stage3-answers/*.md -text` and `arena-stage3-answers/prompts/*.txt -text`.
  `-text` on both means git stores and checks out the bytes unchanged, which is what the published
  digests describe.
- `harness/tests/test_mechanism_evidence_numbers.py` — one helper,
  `_season(path) -> path.replace("\\", "/").split("/")[1]`, and the three call sites use it.
  Behaviour on POSIX is identical; on Windows it now returns the season instead of raising.

## Verification

Run after the last edit, on the Windows host, `main` at `aff6c63` with the fix applied:

- `rm -rf research/arena-stage3-answers && git checkout -- research/arena-stage3-answers` →
  `CRLF files remaining: 0`; `git status --porcelain` clean for those files (no content change was
  needed, only the checkout rule).
- `python -m pytest harness/tests/test_mechanism_evidence_numbers.py
  harness/tests/test_arena_stage3_external_review.py -q` → **25 passed** (was 15 failed, 7 errors).
- `python -m pytest harness/tests/test_signal_direction.py harness/tests/test_rule_twins.py
  harness/tests/test_fire_rate.py harness/tests/test_intake_gates.py
  harness/tests/test_entry_intake_gate.py harness/tests/test_xm_padded_and_hurdle.py
  harness/tests/test_kill_criterion_gate.py -q` → **616 passed** (the #220 and kill-criterion
  verification surface behind `Home-51/52/53/54/45/46/56`).

No test was weakened and no assertion was re-pinned: the only edit to a test is how it finds a
directory name.
