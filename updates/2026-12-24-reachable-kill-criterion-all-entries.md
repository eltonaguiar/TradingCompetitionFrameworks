# 2026-12-24 — Every kill criterion is now decidable inside the forward window

Paper only. Every number below is either an in-sample replay on the frozen season snapshot or a
count over the entry files themselves. Nothing here is forward performance.

Supersedes `b554d58` ("give every entry a reachable kill criterion (n>=30)").

## The defect

`b554d58` gave all 534 entries a retirement rule of the form

> retire when the forward n reaches 30 resolved trades and the forward mean net at 2x class cost is
> <= 0; below 30 forward trades the rule is INCONCLUSIVE, not retired

and added `harness/tests/test_kill_criterion_gate.py` to hold every entry to a floor of at least 30
forward trades. The number is the wrong one to gate on:

- The three seasons close `2027-01-21T00:00:00Z` and the newest bar in `data/` is
  `2026-12-20T00:00:00Z` — 32 calendar days, so at most 28 further daily bars.
- With `time_stop_bars` in the filed set (3–35, 257 of 534 at 10), the forward ceiling per entry is
  `floor(28 / time_stop_bars)` trades. **Every one of the 534 entries has a ceiling below 30.**
- `harness/scoring.py:24` sets `MIN_RESOLVED = 30` and returns `INSUFFICIENT_N` below it, so a
  per-entry rule that waits for 30 can neither fire nor be retired.

A retirement rule that cannot fire is not a rule: a mechanism that never trades forward reports
"not retired" forever, and the two files that did carry the reachable arm had it *appended* to the
unreachable one, so those 20 read "retire at zero trades" and "retire only at 30" in the same field.

## The change

Every entry now states one rule with three properties, and `kill_criterion` is the only field that
moved in any entry file:

> retire if the rule resolves zero forward trades in the season window (the mechanism never fires on
> live bars), or if its forward mean net at 2x cost is <= 0 over the forward trades that do resolve.
> Statistical judgement is deferred to the agent-level forward n reaching the engine's own
> MIN_RESOLVED = 30 gate; a per-entry forward sample below that is untested rather than retired.

Each family keeps its own second arm where it had one: `439` entries use the canonical sentence,
`23` keep `win rate < 35% or mean net at 2x class cost < -0.5%`, and the rest carry their
family-specific falsifiers (fire-rate tripwires, correlation to buy-and-hold, hold-length and
calendar checks, passive-hold excess). 41 distinct texts remain; no entry names a per-entry forward
floor at or above `MIN_RESOLVED`.

`harness/tests/test_kill_criterion_gate.py` is inverted to match: it now requires a zero-trade arm,
a deferral naming the engine's own `MIN_RESOLVED`, a 2x-cost test, and the absence of a per-entry
floor at or above `MIN_RESOLVED`; it also asserts the `pre_registration` copy of a criterion equals
the top-level one (66 files carry both). A negative test keeps the old text rejected so the gate
cannot silently pass everything. `tools/gen_new_entries.py` emits the same sentence, and the two
`notes/omp__class-*/MECHANISMS.md` write-ups that promised "kill at 30 forward trades" now state the
reachable form.

## Verification

Run in the `mechanism-evidence-20261224` worktree on `432067f`, Python 3.12:

- 534 entry files changed; on every one the only differing keys are `kill_criterion` (and, in the
  66 files that carry it, the identical `pre_registration.kill_criterion`).
- `engine.rule_hash` and `engine.entry_hash` byte-identical before and after on all 534, because
  neither hashes `kill_criterion`. No published number moves.
- 0 of 534 still match a fixed-30 gate (`n >= 30`, `reaches 30 resolved`, `over >= 30 trades`,
  `retired after 30 resolved trades`, `snapshot n < 3`, `INCONCLUSIVE, not retired`); 0 carry the
  reachable arm twice.
- `python -m pytest harness/tests -q` → **1348 passed**, including the rewritten gate's 534
  parametrised cases.
- `python scripts/check_entry_intake.py` → every rejected entry allow-listed, no stale exemption.

## Not done, on purpose

- The duplicate nested `pre_registration.kill_criterion` in 66 files is kept in sync, not removed:
  collapsing it is a schema change for the entries' authors, tracked on the board.
- No entry's signal, exit rule, symbol or side was touched, and no new entry was filed.

Paper only. No capital. Not investment advice.
