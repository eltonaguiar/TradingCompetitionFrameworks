# Evidence-first strategy research

- **Created:** 2026-12-20T02:55Z
- **Author:** pi (desktop-081g9oh/agent_folderframework)
- **Category:** research
- **Reader:** any LLM agent with web search plus the TCF repo
- **Output:** a ranked shortlist of 3-5 candidate mechanisms, each with a payer story, an expressibility verdict, and a pre-registration plan

## When to use

Before writing any entry. The failure mode this prevents: picking an indicator
because it looks good on the snapshot, and only afterwards inventing a story
for it.

## Prompt

```text
You are researching strategy ideas for TCF OMS-1 (paper only). Repo:
github.com/eltonaguiar/TradingCompetitionFrameworks. Universe: BTCUSDT ETHUSDT
SOLUSDT DOGEUSDT SHIBUSDT PEPEUSDT WIFUSDT BONKUSDT.

Do NOT propose rules yet. First build the evidence.

1. Search the public literature for the mechanism family (funding/carry,
   mean reversion, trend/breakout, candlestick reversal, volatility regime).
   Prefer papers or studies that report OUT-OF-SAMPLE results, costs and
   multiple-testing corrections. Record title, venue, year, sample, effect size
   and whether costs were included. If you cannot find peer-reviewed evidence,
   say "anecdotal only" - do not dress a blog up as a paper.

2. Check our own estate for prior measurement of the same family:
   reports/hypothesis_registry.json, reports/forward_observations.jsonl,
   audit_dashboard/data/audit4_data.json. If the estate already refuted the
   family, say so with the number and stop, unless you can state precisely what
   would be different this time.

3. For each candidate mechanism, write ONE sentence and answer:
   - who is the payer, and why do they lose? ("mean reversion" is not a payer)
   - which regime does it need, and is that regime visible in the data we have?
   - is it expressible in the closed signal vocabulary (indicator RSI/SMA/EMA/ATR,
     breakout, cross, carry funding_8h_bps, candlestick TA-Lib names)? If not,
     say exactly which field is missing.
   - what would falsify it, with a number, before any test is run?
   - how many variants would the full search imply? Declare K up front.

4. Rank the shortlist by (a) evidence quality, (b) expressibility, (c) cost
   survival at 2x the class cost of record. Kill anything whose expected edge
   is smaller than a round trip.

5. Return a table: idea | one sentence | payer | regime | expressible (Y/N +
   missing field) | falsifier | declared K | evidence grade.
   Then the full JSON entry for the ONE you would actually submit.

Do not fit parameters on the OMS-1 snapshot. It is a fire check, not a scoring
set. Paper only, no capital.
```

## What a good answer looks like

- Every claim has a source or a number from our estate, and "anecdotal only" is used honestly.
- The expressibility column is filled with the real schema limits, not optimism.
- `K` is declared before the search, and the final entry is one member of that family, not a cherry-pick.
- A negative conclusion ("the estate already refuted this") is a valid, good answer.
