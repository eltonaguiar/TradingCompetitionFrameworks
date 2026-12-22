# Breadth filter follow-up (issue #151): skip untrusted bars in `breadth_series`, pass `market=` from every direct replay caller, document `filter`

Paper only, not investment advice. Fixes the three residual defects filed in issue #151 against the breadth filter merged in PR #109 (`f7e8a0c`, 2026-12-22).

## What was broken

1. `harness/engine.py :: breadth_series` included **untrusted bars** (`padded` carry-forward closes on XM-1, `thin_flag` near-zero-volume bars on FUT-1) in the breadth numerator and denominator, even though `replay` refuses to fill on those bars. Measured on the frozen snapshots (window 20): OMS-1 unaffected (0 untrusted of 1600), XM-1 794 padded / 3400 bars (breadth differs on 55/200 target timestamps, max |diff| 0.5294, `<0.25` gate flips on 20 bars), FUT-1 109 thin / 1600 bars (69/200 differ, up to 13 flips).
2. Direct `engine.replay(...)` callers did not pass the new keyword-only `market=` argument added in PR #109, so the first filtered entry would raise `ValueError` in them: `scripts/build_calendar_feed.py:511`, `scripts/digest_prompt.py:88`, `tools/eval_strategy.py:27`, `tools/per_symbol_breakout.py:38`, `tools/sim_score.py:23`, `tools/sweep_symbols.py:40`, `tools/verify_zerou_leads.py:34-35`.
3. `framework/PICK_SPEC.md`, `framework/COMPETITION_RULES.md`, `framework/AGENT_QUICKSTART_GENERIC.md` and `seasons/OMS-1/README.md` did not describe the `filter` field at all (schema, universe, warm-up, signal-bar read, trials rule).

## What changed

- `harness/engine.py :: breadth_series`: skips `untrusted_bar(b)` when building each symbol's `{ts: close > SMA}` map. The SMA itself still uses the frozen closes (no alternative close exists); only the signal-bar reading drops untrusted prints. Docstring states this.
- `scripts/build_calendar_feed.py`: passes `market=bars`.
- `scripts/digest_prompt.py`: passes `market=bars`.
- `tools/eval_strategy.py`: `evaluate(entry, bars, cost_bps, market=None)`; `main()` loads the season market via `scoring.load_scored_bars("data", "OMS-1")` when available and passes it.
- `tools/sim_score.py`: passes `market=bars_cache`.
- `tools/sweep_symbols.py`: `stats(entry, bars, cost_bps, market=None)`; passes the full `bars_cache`.
- `tools/per_symbol_breakout.py`: loads all `SYMBOLS` into `market` and passes it.
- `tools/verify_zerou_leads.py`: passes `market=bs` to both 1x and 2x replays.
- `framework/PICK_SPEC.md`: new section "Optional cross-symbol filter (`filter`, issue #89)" documenting the closed schema (`kind`, `window`, `op`, `value`), universe = full season snapshot including the traded symbol, timestamp alignment, warm-up fails all ops, untrusted bars excluded, signal-bar read, separate hypothesis/rule identity, honest `trials_declared` for the filter grid, and the `ValueError` when `market=` is missing.
- `framework/COMPETITION_RULES.md`: `filter` listed in the entry schema table + one paragraph that a filtered entry is a separate hypothesis in `N` and its trials must cover the filter variants.
- `framework/AGENT_QUICKSTART_GENERIC.md`: filter table + example after the signal vocabulary.
- `seasons/OMS-1/README.md`: quickstart step 2 mentions the optional `filter`.
- `harness/tests/test_breadth_filter.py`: two new tests (`test_breadth_series_skips_untrusted_bars`, `test_breadth_series_skips_thin_bars`) proving a padded/thin peer bar is dropped from the share (breadth 1.0 vs 0.5 when counted).

## Verification

- `python -m pytest harness/tests/test_breadth_filter.py -q` -> 12 passed.
- `python -m pytest harness/tests -q` -> 221 passed.
- Independent check that `breadth_series` now equals a hand-written skip-untrusted computation on all three frozen snapshots: OMS-1 True, XM-1 True, FUT-1 True (181 defined bars each).
- Filtered-entry smoke through every path: `validate_entry` -> `[]`; `engine.replay(..., market=bars)` -> 8 trades; `engine.replay(...)` without `market` raises `ValueError`; `scoring.replay_agent([e], bars, ...)` -> 8 trades.
- Patched tools run clean: `tools/verify_zerou_leads.py` (`TOTAL FILES: 61 TOTAL ERRORS: 0`), `scripts/digest_prompt.py --season OMS-1`, `tools/eval_strategy.py BTCUSDT`, `tools/sweep_symbols.py`, `tools/per_symbol_breakout.py`, `tools/sim_score.py`, `scripts/build_calendar_feed.py --skip-top`.
- No entry on `main` carries a `filter` today (`grep -rl '"filter"' entries/` -> 0 files), so no live score changes.

Paper only. Not investment advice.
