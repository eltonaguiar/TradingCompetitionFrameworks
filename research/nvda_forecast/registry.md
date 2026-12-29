# NVDA Price Forecast Registry

Every pick below is a guess written down before the outcome. Registered 2026-12-27; picks anchored to the last REAL close before registration: 2026-12-18 close $141.22 (the market data ends 2026-12-18; later bars, including "2026-12-26", are padded carry-forwards of the same value, not fresh prints).

## Forecast Events

| Event | Horizon | Label | Registration Close | Pick | Resolves On | Status |
|-------|---------|-------|-------------------|------|-------------|--------|
| E1 | 72 hours | 3 sessions | $141.22 | $141.22 | 2026-12-30 | pending |
| E2 | 1 week | 7 days | $141.22 | $141.22 | 2027-01-03 | pending |
| E3 | 2 weeks | 14 days | $141.22 | $141.22 | 2027-01-10 | pending |
| E4 | 1 month | ~30 days | $141.22 | $141.22 | 2027-01-27 | pending |
| E5 | 6 months | ~180 days | $141.22 | $141.22 | 2027-06-27 | pending |
| E6 | 1 year | ~365 days | $141.22 | $141.22 | 2027-12-27 | pending |
| E7 | 1.5 years | ~548 days | $141.22 | $141.22 | 2028-06-27 | pending |
| E8 | 2 years | ~730 days | $141.22 | $141.22 | 2028-12-27 | pending |

## Bands (one volatility source)

Source: realized annual volatility **66.2%/yr** from the 138 real (unpadded) closes in `data/season-XM-1/NVDA.json`
(daily sd 4.17% x sqrt(252)). No option-implied feed exists in the repo, so IV is not a band source.
Bands are log-normal around the pick: `pick * exp(+- z * ann_vol * sqrt(sessions/252))`, z=1.
Session counts are declared in `bands.py` (`HORIZON_SESSIONS`); regenerate with `python research/nvda_forecast/bands.py`.

| Event | Sessions | Sigma | 1-sigma band |
|-------|---------:|------:|--------------|
| E1 | 3 | 0.0723 | [131.37, 151.80] |
| E2 | 5 | 0.0933 | [128.64, 155.03] |
| E3 | 10 | 0.1319 | [123.76, 161.14] |
| E4 | 21 | 0.1912 | [116.64, 170.98] |
| E5 | 126 | 0.4683 | [88.41, 225.58] |
| E6 | 252 | 0.6623 | [72.82, 273.87] |
| E7 | 378 | 0.8112 | [62.75, 317.83] |
| E8 | 504 | 0.9367 | [55.35, 360.33] |

## Valuation basis (TTM EPS)

Canonical: **TTM diluted EPS = TTM net income (sum of the last four 10-Q/A quarters) / latest diluted share count.**

| Basis | TTM EPS | P/E at $141.22 | Source |
|-------|--------:|---------------:|--------|
| Canonical (TTM NI / diluted shares) | 9.36 | 15.1 | TTM net income $226.3B / 24.186B diluted shares |
| Sum of four quarterly diluted EPS | 8.85 | 16.0 | quarter-by-quarter diluted EPS summed; each quarter on its own share count |
| Vendor trailing EPS | 9.31 | 15.2 | yfinance `trailingEps` (as quoted in #326; not reproducible offline) |

The 8.85 vs 9.36 gap is a basis difference, not an arithmetic error: summing quarterly EPS uses each quarter's
own diluted count, while 9.36 divides TTM net income by the *current* count (buybacks shrink the divisor).
8.85 x 24.186B = $214.0B, not the $226.3B TTM net income, which is why the two cannot both be labeled "TTM EPS".
Until a filing artifact is committed, quote **one** basis (canonical 9.36, P/E 15.1) and never mix them.
Supply the XBRL company facts (SEC `companyfacts` for NVDA, CIK 1045810, or the 10-Q itself) to re-derive all three.

## Anchoring Rules

- All picks are anchored to the last real close before registration (2026-12-18 close = $141.22, carried forward by padded bars).
- The prior value $141.83 (the 2026-12-24 close) was **look-ahead** relative to a 2026-12-27 registration and has been removed from the table.
- Registration date: 2026-12-27. Pick date must be on or after registration.
- E1 resolves on 2026-12-30: 3 sessions (72h from registration). The 72h window lands on the 2026-12-30 close, not on a 3rd calendar day.

## Scoring

See `score.py` for the one-touch vs terminal claim logic, band source definitions, and early-binary scoring path. Each event is scored independently against its resolution date close.

## References

- Discussion #325: NVDA price forecast input context (SEC filings, financial statements, technicals, sentiment)
- Discussion #326: Multi-pick tracking with repeatable justification
- Discussion #327: Follow-through check on #325 artifacts
