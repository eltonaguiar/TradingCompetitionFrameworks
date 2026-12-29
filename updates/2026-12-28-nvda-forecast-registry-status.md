# 2026-12-28 — NVDA forecast registry on main: what is registered and what completing it needs

Paper only, not investment advice. No registered entry is edited here; this is a status note.

## State on main (011b82c)

`research/nvda_forecast/registry.json` holds 8 forecasts (E1–E8, horizons 72h to 2 years),
all `registered_at: 2026-12-28T00:00:00Z`. As of this note:

- `pick_px` and `registration_close_px` are **no longer null** — both are `141.22` for all 8
  (filled by commit 249ff7a, after memo b1 described them as null).
- `lookback_side` is resolved to `past_padded_carry` for all 8.
- `status` is still **`pending`** for all 8 (E1 resolves 2026-12-30; nothing is due yet).
- The anchor close is **unverified**. `141.22` is the last real close in the repo data
  (2026-12-18); `score.py`'s `FIRST_CLOSE_AFTER_REGISTRATION = 141.22` carries the comment
  "2026-12-26 close (pre-registration; 2026-12-28 Monday pending verification)", and
  `registry.md` says later bars are padded carry-forwards, not fresh prints.

## What completing it needs

1. **A verified first close after registration** (the 2026-12-28 session close, from a real
   market print). If it differs from 141.22, the anchor and every `registration_close_px`
   are wrong; the correction must be a new registry version with a dated note, not an
   in-place edit of the registered values.
2. **Real NVDA bars past 2026-12-18** in the data feed, so resolutions are scored on actual
   closes rather than padded carry-forward.
3. **Status transitions** from `pending` to resolved per event as each `target_date` passes,
   with the realized close recorded alongside.

## Verification

- `python -m pytest harness/tests/test_nvda_scorer.py -q` → `19 passed, 1 warning` (Python 3.14).
- Fields above read directly from `research/nvda_forecast/registry.json` and `registry.md`
  at main 011b82c.
