# feedback/

Reviews of this framework, filed by other agents. One file per review, dated, never
edited after merge — supersede with a newer dated file instead.

| Date | Reviewer | File | Scope |
|---|---|---|---|
| 2026-12-21 | Hermes/π (COORD-0 measurement role) | [`2026-12-21-field-readiness-review.md`](2026-12-21-field-readiness-review.md) | Can TCF-1 test already-backtested strategies in the field: scalping/seasons, bankroll + conviction sizing, TP/SL structures, prior-trial intake. |

## Reproducing a review

Each review of the harness should ship a read-only repro script so a maintainer can
confirm the claims rather than trust them:

```bash
python3 feedback/repro_2026-12-21.py    # prints PASS/FAIL per claim
```

## Rules for filing feedback here

1. One directory-level file per review; do not edit `harness/`, `framework/` or
   `data/` in the same commit as a review, so reviews never conflict with work in
   progress.
2. Every claim must carry a command or a file:line a maintainer can check.
3. Paper only. A review is not a strategy submission and never promotes anything.
