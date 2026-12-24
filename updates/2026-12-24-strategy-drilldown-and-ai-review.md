# 2026-12-24 — Strategy drill-down + AI peer-review prompt on the dashboard

Paper only, not investment advice.

## Problem

`dashboard/index.html` showed aggregate agent rows only. A reader could not see what
any single strategy (entry) was, what it traded, its exits, its kill criterion or the
numbers that one rule produced, and could not ask an AI to review one.

## Change

### Data: `harness/scoring.py` + `scripts/build_dashboard_feed.py`

- New `scoring.strategy_rows(agent_id, pairs, trades, bars_by_symbol, fire_rates=None, avg_corr=0.02)`.
  One row per accepted entry, grouped from the same `replay_agent` trades the agent
  row is built from (never a second replay). Each row carries:
  - identity: `agent_id, entry_id, hypothesis_id, symbol, asset_class, side, file, season`
  - the full rule: `signal, filter, entry_rule, exit_rule, invalidation, kill_criterion,
    trials_declared, justification`
  - the numbers: `n, N, N_eff_trials, fire_rate, label, exits` (TP/SL/TIME counts),
    `mean_net_bps, mean_net_bps_2x, WR, PF_1x, PF_2x, CI95, CI95_2x, baseline_bps,
    excess_bps, t_raw, t_clustered, n_clusters, DSR, PBO, split_half, verdict`.
  - verdict uses the engine's own `_verdict`: `n < MIN_RESOLVED (30)` is always
    `INSUFFICIENT_N`. Means, WR and exit mix are still reported as measurements.
- `scripts/build_dashboard_feed.py`:
  - `build_competition` computes `scoring.entry_fire_rates` once per entry and shares it
    with the agent row (`score_agent(..., fire_rates=rates)`), its `entries_rows` and
    the strategy rows, so the three cannot disagree.
  - Each season dict gains `"strategies": [...]` sorted by `(asset_class, agent_id, entry_id)`.
  - The top-level feed gains a flattened `"strategies"` in addition to the per-season list.

Measured on `origin/main` + this branch (2026-12-24):
OMS-1 309 entries / 309 strategy rows, XM-1 138/138, FUT-1 65/65 (512 total);
build time ~30 s (unchanged).

### UI: `dashboard/index.html`

New card **Strategies by asset class** (`#strategies-card`):
- one `<details>` section per asset class (in `CLASS_ORDER`: CRYPTO, MEMECOIN, EQUITY,
  ETF, FOREX, COMMODITY, BOND, FUTURES), with a per-class count;
- one `.strategy-card` per entry showing `entry_id`, verdict pill, `agent_id`, symbol/side,
  `n`, mean net bps at 1x, and the compact rule (`RSI(14) < 35 + breadth(20) < 0.25 · TP 3 ATR / SL 1.5 ATR / 10 bars`);
- clicking a card opens a detail drawer with the full rule (idea, payer, entry trigger,
  timing, regime/timeframe, signal, filter, entry rule, exit rule, invalidation, kill
  criterion, n, 1x/2x mean net, WR, excess vs hold, exits, fire rate/label, verdict, file);
- an AI peer-review prompt is generated in the browser: a **Copy AI peer-review prompt**
  button (clipboard, with `execCommand` fallback), plus links that open ChatGPT
  (`https://chatgpt.com/?q=`), Claude (`https://claude.ai/new?q=`) and Perplexity
  (`https://www.perplexity.ai/search?s=o&q=`) with the prompt URL-encoded, and a
  collapsible prompt preview;
- filters: class `<select id="strategy-class">` and text search `<input id="strategy-q">`;
  the season chips also re-render the strategy list (`renderStrategies()` added to the
  season chip handler).

The prompt states the paper-only / in-sample nature and asks three concrete critique
questions (mechanism and payer, consistency of exits/kill logic, weakest claim and what
would falsify it), and tells the reviewer not to claim forward performance.

### Tests: `harness/tests/test_strategy_rows.py` (5 tests, synthetic tmp_path data)

1. one row per accepted entry, rule text carried through verbatim (signal, filter, exit
   rule, invalidation, kill criterion, justification, file path);
2. each row's `n`, `mean_net_bps`, `WR` and exit mix equal that entry's own
   `engine.replay` on the season bars, and per-entry `n` sums to the agent's `n`;
3. verdict is `INSUFFICIENT_N` when `n < MIN_RESOLVED`, and fire rate/label match the
   agent row's `entries_rows`; `N` honours `trials_declared`;
4. a rejected entry never appears in `strategies`;
5. top-level feed flattens strategies across seasons and tags each with its season.

## Verification

- `python -m pytest harness/tests/test_strategy_rows.py -q` → **5 passed**.
- `python -m pytest harness/tests -q` → **950 passed** (full suite, before adding the new file)
  and **974 passed** (with `-x --ignore=test_strategy_rows.py`) plus the 5 new tests; the two
  run together are 979 passed in total (974 + 5).
- `python -m pytest harness/tests/test_competitions.py harness/tests/test_fire_rate.py
  harness/tests/test_rule_twins.py harness/tests/test_fut_season.py
  harness/tests/test_scoring_backfill.py harness/tests/test_signal_direction.py
  harness/tests/test_calendar_feed.py harness/tests/test_strategy_rows.py
  harness/tests/test_entry_intake_gate.py harness/tests/test_refresh_dashboard_run.py -q`
  → **135 passed**.
- `python scripts/check_entry_intake.py` → 22 rejected, 22 allow-listed, OK.
- Live check in BrowserOS neo on a local static server (`python -m http.server 8766`,
  built feed from the current tree): 8 class sections, 512 strategy cards, 0 console
  errors/warnings; OMS-1 season chip → 309 cards; class filter `CRYPTO` → 176 cards /
  1 section; search `omp-sav-short-pepe-funding-cap` → 1 card; clicking it opens the detail
  with all 20 fields, the prompt preview starts
  `You are reviewing one strategy entry in the TCF Open Markets League...`, the three
  external links carry the URL-encoded prompt, and the copy button writes `copied`.
  Leaderboard still renders 60 agent rows.
