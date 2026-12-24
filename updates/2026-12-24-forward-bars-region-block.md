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
- `BINANCE_FUNDING_HOSTS` = `(fapi.binance.com, www.binance.com)` — the venue
  serves the funding history from its main host too. `fetch_funding_map` walks
  the list, appends `"<host> HTTP <code>"` to `refused` for each block, and
  raises immediately on any non-403/451 so a bad request is not retried.
- `fetch_funding` split into `funding_url()`, `parse_funding()` and a thin
  `fetch_funding`, so the append can distinguish "no prints" from "refused".
  `fetch_funding` keeps its swallow-all contract for the snapshot builders.

`scripts/append_forward_bars.py`

- `_klines()` retries `fetch_klines(..., base=BINANCE_SPOT_MIRROR)` on 403/451
  and prints the retry to stderr, so an append's log names the host that
  answered.
- `FundingUnavailable` is raised when every funding host answers 403/451;
  `main()` prints `UNAVAILABLE <season>: ... - nothing appended for this
  season` and still exits 2. The season fails as a source outage instead of a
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
| `test_a_blocked_funding_endpoint_is_an_outage_not_a_missing_print` | `fetch_funding` → `{}` while `fetch_funding_map` raises `FundingUnavailable`, naming both hosts |
| `test_a_block_on_one_host_still_yields_the_prints_from_the_next` | `fapi` 451 then `www` 200 → the `2026-12-22` print is returned |
| `test_a_bad_request_is_not_retried_on_the_next_host` | `400` on `fapi` raises, `www` never contacted |
| `test_the_funding_map_is_parsed_into_bps` | payload → `{ts: bps}` |

## Verification

- `python -m pytest harness/tests/test_forward_bars.py -q` → **45 passed**
  (39 before this change).
- Both hosts return the same closed bars from this workstation:
  `2026-12-22` and `2026-12-23` closes identical on `api.binance.com` and
  `data-api.binance.vision`; only the forming `2026-12-24` bar differs in the
  last digits, and the append drops the forming bar.
- `python scripts/append_forward_bars.py --all --dry-run` → all three seasons
  report `no new complete bars`, i.e. the fallback is inert when the main host
  answers.
- `actionlint .github/workflows/forward-bars.yml` → rc 0.
- Dispatched again on the pushed branch; the run ids and step output are in the
  "Dispatched run" section at the end of this file.

## Dispatched run

Both runs are `workflow_dispatch` on `feat/forward-book-hardening`.

**1. The red proof — [run 51663873190](https://github.com/eltonaguiar/TradingCompetitionFrameworks/actions/runs/51663873190),
sha `0c5593a`, failure.** The bars fallback works but the funding request is
still blocked, and the season now fails as an outage instead of a data verdict:

```
14  UNAVAILABLE OMS-1: funding endpoint refused this region (HTTP 451) for BTCUSDT
##[error]Process completed with exit code 2.
```

**2. The green run — [run 51664671049](https://github.com/eltonaguiar/TradingCompetitionFrameworks/actions/runs/51664671049),
job 159702103364, sha `b1a4754`, success, 29 s.** Step
`Append the bars that printed since the last run`:

```
2026-12-24T20:49:56.7169934Z   BTCUSDT: spot API answered HTTP 451, retrying the data-only host
… (ETHUSDT, SOLUSDT, DOGEUSDT, SHIBUSDT, PEPEUSDT, WIFUSDT, BONKUSDT — same line)
2026-12-24T20:50:03.7265500Z   BTCUSDT: spot API answered HTTP 451, retrying the data-only host
… (ETHUSDT, SOLUSDT, DOGEUSDT — second season pass)
2026-12-24T20:50:07.4927789Z FUT-1  no new complete bars since 2026-12-21
2026-12-24T20:50:07.4928206Z OMS-1  no new complete bars since 2026-12-20
2026-12-24T20:50:07.4928463Z XM-1   no new complete bars since 2026-12-20
```

That run appended nothing *new* — the bars it needed had already landed in the
`20261224T195008Z` append of the previous dispatch — so its commit step
printed `no new bars - nothing to commit` and the job stayed green. The
harness self-test in the same run reported `45 passed in 0.51s`.

## Remaining limit

Neither the spot mirror nor the second funding host guarantees reachability:
if a region blocks all of them, the season fails with `UNAVAILABLE ... -
nothing appended for this season`. That is the intended outcome — a source
outage must not be written up as a data verdict. A funding series from a
different venue would be a different measurement and is not an acceptable
substitute.
