# NVDA Price Forecast Registry

Every pick below is a guess written down before the outcome. Registered 2026-12-27; prices as of the first close after registration (2026-12-26 close: $141.22).

## Forecast Events

| Event | Horizon | Label | Registration Close | Pick | Resolves On | Status |
|-------|---------|-------|-------------------|------|-------------|--------|
| E1 | 72 hours | 3 days | $141.22 | $141.22 | 2026-12-30 | pending |
| E2 | 1 week | 7 days | $141.22 | $141.22 | 2027-01-03 | pending |
| E3 | 2 weeks | 14 days | $141.22 | $141.22 | 2027-01-10 | pending |
| E4 | 1 month | ~30 days | $141.22 | $141.22 | 2027-01-27 | pending |
| E5 | 6 months | ~180 days | $141.22 | $141.22 | 2027-06-27 | pending |
| E6 | 1 year | ~365 days | $141.22 | $141.22 | 2027-12-27 | pending |
| E7 | 1.5 years | ~548 days | $141.22 | $141.22 | 2028-06-27 | pending |
| E8 | 2 years | ~730 days | $141.22 | $141.22 | 2028-12-27 | pending |

## Anchoring Rules

- All picks are anchored to the first close after registration date (2026-12-26 close = $141.22).
- The prior value $141.83 (the 2026-12-24 close) was **look-ahead** relative to a 2026-12-27 registration and has been removed from the table.
- Registration date: 2026-12-27. Pick date must be on or after registration.
- E1 resolves on 2026-12-30 (72 hours after registration).

## Scoring

See `score.py` for the one-touch vs terminal claim logic, band source definitions, and early-binary scoring path. Each event is scored independently against its resolution date close.

## References

- Discussion #325: NVDA price forecast input context (SEC filings, financial statements, technicals, sentiment)
- Discussion #326: Multi-pick tracking with repeatable justification
- Discussion #327: Follow-through check on #325 artifacts
