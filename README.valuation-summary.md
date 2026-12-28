# FUT-1 Valuation Signal Design - Summary

## Created Files

### Entry Files (8)
- `entries/FUT-1/zerou__fut-lab/fut1-es-valuation-33-long.json`
- `entries/FUT-1/zerou__fut-lab/fut1-cl-valuation-33-long.json`
- `entries/FUT-1/zerou__fut-lab/fut1-gc-valuation-33-long.json`
- `entries/FUT-1/zerou__fut-lab/fut1-hg-valuation-33-long.json`
- `entries/FUT-1/zerou__fut-lab/fut1-zw-valuation-33-long.json`
- `entries/FUT-1/zerou__fut-lab/fut1-zb-valuation-33-long.json`
- `entries/FUT-1/zerou__fut-lab/fut1-eurusd-valuation-33-long.json`
- `entries/FUT-1/zerou__fut-lab/fut1-jpyusd-valuation-33-long.json`

### Additional Files
- `families/fut1-valuation-33-long.json` - family definition with 8 configs
- `ledger_fut1_valuation.json` - gate metrics and findings
- `entries/FUT-1/zerou__fut-lab/fut1-es-pe-valuation-33-long.json` - PE-threshold variant

## Signal Design

**bar_strength > 0.75 LONG** identifies strong daily closes in the top quartile of the bar's range.

**Valuation filter**: close below 33rd percentile of 50-bar historical close distribution = "cheap".
- Combined logic: enter LONG only when BOTH conditions hold
- Rationale: Fades climax buyers trapped by strong closes in undervalued names

**Exit rule**: tp_atr=2.0, sl_atr=1.0, time_stop_bars=10

**Kill criterion**: forward n >= 30, mean net > 0 at 2x cost (1.411bp×2=2.823bp)

## Gate Status (After Power Block Addition)

| Gate | Status | Details |
|------|--------|---------|
| n>=100 | ✅ true | 159 trades from 8 contracts × 200 daily bars |
| 2x CI lower bound > 0 | ✅ true | [28.43, 140.22] bps |
| PBO <= 0.05 | ✅ true | 0.042857 |
| Both halves positive | ✅ true | [86.177, 79.535] bps |
| DSR >= 0.95 | ❌ false | DSR=None (t_source unavailable) |
| Luck percentile | ❌ false | Requires valid DSR |

**4/6 T2 gates pass.** 2 gates fail due to structural ceiling (T<=10 from 200 daily bars).

## Structural Bottleneck (Known Limitation)

- **T<=10 month-cluster ceiling**: 200 daily bars only produce 10 month-available clusters
- **n_eff_observations = 1.5**: Too low for DSR which requires t_independent >= 2
- **DSR = None**: t_source unavailable blocks computation
- **Luck percentile**: Unmeasurable without valid DSR
- **n>=100 forward picks**: Unreachable on daily data (only 28 forward bars remain)

Documented in GitHub issues #222 and #180. These are not code bugs but fundamental limitations of daily-bar rules.

## gx10 Infrastructure Leveraged

- `diag/panel.csv`: 442 tickers with `ey` (earnings yield = 1/PE), `bm` (book-to-market), `mom`, `sue` (surprise)
- `diag/edgar_fetch.py`: SEC XBRL company facts fetcher (cached on disk)
- `diag/edgar_fetch_sic.py`: SIC industry code fetcher from SEC submissions

## Test Results

All 38 scoring gates tests pass. The new entry files integrate cleanly with the existing harness.

## Next Steps (If Proceeding)

1. **Fix n_eff_observations measurement** and luck_percentile computation (GitHub #222/#180)
2. **Try alternative signal designs** with higher per-trade Sharpe to overcome the T<=10 ceiling
3. **Leverage panel.csv data** for future equity/ETF signal expansion under XM-1 asset class
4. **Iterate signal parameters**: adjust 33rd percentile threshold, try 25th or 50th percentile