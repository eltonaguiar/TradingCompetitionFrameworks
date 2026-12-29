# 2026-12-29 — NVDA anchor close verified: 141.22 is the 2026-12-18 close, and real closes exist after it

Paper only, not investment advice. No registered entry is edited here; this is a dated status note
(the registry is frozen at receipt, so corrections are new versions, not in-place edits).

## What was verified

NVDA daily closes pulled from Yahoo Finance (`yfinance`, interval `1d`, pulled 2026-12-29 00:30 EST):

| Session | Close |
|---|---|
| 2026-12-18 (Fri) | **141.22** |
| 2026-12-21 (Mon) | 141.44 |
| 2026-12-22 (Tue) | 134.93 |
| 2026-12-23 (Wed) | 140.81 |
| 2026-12-24 (Thu) | 141.83 |
| 2026-12-28 (Mon) | **141.85** |

(2026-12-25 was the Christmas holiday and 2026-12-26 a Saturday, so neither has a real close.)

## What this settles

1. **`141.22` is the 2026-12-18 close.** Confirmed exactly. The look-ahead policy holds: it is the
   last close *before* registration (2026-12-28T00:00:00Z), so no post-registration price is used.
2. **The `score.py` comment is wrong about the date.** `FIRST_CLOSE_AFTER_REGISTRATION = 141.22`
   is annotated "2026-12-26 close"; 2026-12-26 is a Saturday and no close exists, and the value is
   the 2026-12-18 close. The `registry.json` `anchor_rule` text is accurate ("data ends
   2026-12-18; later bars are padded") only if read as *repo data*, not the market: real closes
   exist for 2026-12-21 through 2026-12-28 (table above).
3. **The first close after registration was 141.85 (2026-12-28), not 141.22.** The anchor differs
   from it by +0.63 (+0.45%). `registration_close_px: 141.22` on all 8 forecasts is therefore a
   *pre*-registration close despite the field name suggesting a post-registration print. That is
   conservative (no look-ahead), not an error in the picks, but the name and the comment misstate it.
4. **The padded bars are not harmless.** The repo's padded 2026-12-26 bar carries 141.22, while the
   real 2026-12-24 close was 141.83 and 2026-12-28 was 141.85. Scoring against padded bars will
   drift from the market by up to ~0.4% per padded session until real bars land past 2026-12-18.

## What completing the registry needs

1. **A decision on which close is the registration anchor** (last pre-registration close 141.22, or
   first post-registration close 141.85), recorded as a new registry version with this note as the
   evidence. Registered values stay untouched.
2. **Real NVDA bars past 2026-12-18 in the data feed** so resolutions score on actual closes.
3. **Status transitions** from `pending` per event as each `target_date` passes (E1 resolves
   2026-12-30).

## Verification

- `python -m pytest harness/tests/test_nvda_scorer.py -q` → 19 passed, 1 warning.
- Closes above are the raw `yfinance` `Ticker("NVDA").history(start="2026-12-15", end="2026-12-30")`
  output; the 2026-12-18 value matches the registry's 141.22 exactly, which is why the source is
  trusted for the neighbouring sessions.
