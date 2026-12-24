# forward-bars: a regional block is a source outage, not a data defect

## What was broken

`forward-bars.yml` was dispatched against `main` on 2026-12-24
([run 51662840403](https://github.com/eltonaguiar/TradingCompetitionFrameworks/actions/runs/51662840403))
and failed after 16 s:

```
11  FAILED  OMS-1: HTTPError: HTTP Error 451:
12  FAILED  XM-1: HTTPError: HTTP Error 451:
13  FUT-1  no new complete bars since 2026-12-21
```

`scripts/append_forward_bars.py` read its klines from `api.binance.com`, which
answers **HTTP 451 Unavailable For Legal Reasons** to a runner in the
geographic region that GitHub's hosted pool used for that job. The identical
request answers normally from this workstation, so the failure is transport,
not a missing market.

Two separate defects sat underneath:

1. **No fallback.** `data-api.binance.vision` serves the same
   `/api/v3/klines` endpoint on the same venue with the same rows and is
   reachable from the blocked region, but nothing tried it.
2. **A block could be reported as a data verdict.** `fetch_funding()` swallows
   every exception and returns `{}`, and the funding gate cannot tell `{}`
   apart from "this symbol has no perpetual market". A blocked funding request
   would therefore have refused the append with "no 00:00 funding print" —
   blaming the data for a source outage. `fapi.binance.com` has no data-only
   mirror, so this case cannot be fixed by switching hosts; it has to be
   *reported* as an outage.

## What changed

`scripts/freeze_snapshot.py`

- `BINANCE_SPOT_MIRROR` = `https://data-api.binance.vision/api/v3/klines`.
- `MIRROR_STATUS_CODES = (403, 451)` — only a regional block justifies a
  retry. Every other status is re-raised, so a real `400` (bad symbol) is
  never masked by a second host.
- `_get_from(urls)` → `(payload, url)`, first responder wins.
- `fetch_klines(..., base=None)` takes the host as a parameter; `sources` in a
  snapshot manifest keeps its original string form.
- `fetch_funding` split into `funding_url()`, `parse_funding()` and a thin
  `fetch_funding`, so the append can distinguish "no prints" from "refused".
  `fetch_funding` keeps its swallow-all contract for the snapshot builders.

`scripts/append_forward_bars.py`

- `_klines()` retries `fetch_klines(..., base=BINANCE_SPOT_MIRROR)` on 403/451
  and prints the retry to stderr, so an append's log names the host that
  answered.
- `FundingUnavailable` is raised when the funding endpoint answers 403/451;
  `main()` prints `UNAVAILABLE <season>: ... the source refused this region`
  and still exits 2. The season fails as a source outage instead of a
  `REFUSED ... no 00:00 funding print` data verdict.

`.github/workflows/forward-bars.yml`

- The commit step is `always() && !inputs.dry_run`. A season that fails on its
  own used to make the job skip the commit, discarding the append a *different*
  season had just written in the same run. The job still ends red.

`harness/tests/test_forward_bars.py` — `SourceFallbackTests`:

| test | pins |
| --- | --- |
| `test_a_region_block_retries_the_data_only_host_for_the_bars` | 451 on the main host → second call uses `BINANCE_SPOT_MIRROR`, bars returned |
| `test_a_real_http_error_is_not_hidden_by_the_mirror` | 400 is raised, no retry, one host contacted |
| `test_a_blocked_funding_endpoint_is_an_outage_not_a_missing_print` | `fetch_funding` → `{}` while `fetch_funding_map` raises `FundingUnavailable` |
| `test_the_funding_map_is_parsed_into_bps` | payload → `{ts: bps}` |

## Verification

- `python -m pytest harness/tests/test_forward_bars.py -q` → **43 passed**
  (39 before this change).
- Both hosts return the same closed bars from this workstation:
  `2026-12-22` and `2026-12-23` closes identical on `api.binance.com` and
  `data-api.binance.vision`; only the forming `2026-12-24` bar differs in the
  last digits, and the append drops the forming bar.
- `python scripts/append_forward_bars.py --all --dry-run` → all three seasons
  report `no new complete bars`, i.e. the fallback is inert when the main host
  answers.
- `actionlint .github/workflows/forward-bars.yml` → rc 0.
- Dispatched again on the pushed branch; the run id and step output are in the
  "Dispatched run" section at the end of this file.

## Dispatched run

_pending_

## Not fixed by this change

Binance's funding endpoint has no data-only mirror. If the runner's region
blocks `fapi.binance.com`, OMS-1 and XM-1 will keep failing — now with
`UNAVAILABLE ... the source refused this region` instead of a false data
verdict. The fix for that is a funding source on the same venue that serves
the blocked region, which does not exist today; a different venue's funding
series would be a different measurement and is not an acceptable substitute.
