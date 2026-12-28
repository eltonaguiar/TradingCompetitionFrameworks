# Forward-window check on the 95,040-cell grid (2026-12-27)

Read-only research. Companion to `research/2026-12-27-50000-grid-execution.md`.
Every number here is a replay on the attested bars: frozen snapshot plus the
committed forward appends, joined with `harness.forward.concat_forward`. It is
**not** forward proof.

## Data

The frozen snapshots hold 200 bars per symbol. The forward appends add:

| season | appends | forward bars per symbol | forward dates |
|---|---:|---|---|
| OMS-1 | 3 | 4 | 2026-12-22 .. 2026-12-25 |
| XM-1 | 3 | 4 (crypto, FX, futures) / 3 (equities) | 2026-12-22 .. 2026-12-24/25 |
| FUT-1 | 2 | 3 | 2026-12-22 .. 2026-12-24 |

`concat_forward` passed for all three seasons: the appended bars follow the
frozen tails, the manifests verify, and there are 0 funding gaps.

## Replay

The same 33-symbol x 2-side x 18-signal x 80-exit grid was replayed on the
combined bars. A trade counts as forward if it enters at or after the first
appended bar. All 95,040 cells replayed in 133 s.

- 14,494 cells have at least one forward trade; 136 have two; **0 have three
  or more**. Max forward n per cell is 2.
- Forward trades total 14,630. 6,084 cells with a forward trade have a positive
  mean at 2x; 8,410 have a negative mean.
- 915 of the 1,452 snapshot cells with n >= 30 have at least one forward trade.
- **0 cells reach forward n >= 30.** The kill criterion in the grid (retire if
  forward mean net at 2x <= 0 over >= 30 resolved trades) cannot be judged yet.

The top snapshot cell (FUT-1 CL_FUT SHORT `bar_strength > 0.75`, exit
4.0/0.75/3, snapshot n=33) got 1 forward trade at +406 bp at 2x. One trade is
noise, not confirmation. The OMS-1 BONKUSDT SHORT `funding_acceleration > 0.05`
cell (snapshot n=30) got 0 forward trades.

## Decision

- Do not file any variant. No cell has enough forward trades to meet its own
  kill criterion, let alone a proof gate.
- Record the check and re-run it when the forward window is longer. With 3-4
  forward bars, even the most frequent signal (`bar_strength`) produces at most
  2 trades per cell; reaching n >= 30 needs many more bars.
- All grid numbers remain snapshot replay only.

## Reproduce

The replay script lives beside the 50,000-grid executor as
`tcf_forward_check.py` (outputs `tcf_forward_check_summary.json` and
`tcf_forward_check_cells.jsonl`). It uses only the in-tree `harness` modules
(`scoring.load_scored_bars`, `forward.load_forward_bars`,
`forward.concat_forward`, `engine.replay`, `stats`).
