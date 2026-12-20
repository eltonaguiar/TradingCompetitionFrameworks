# Snapshot data-quality reconnaissance before strategy research

- **Created:** 2026-12-20T03:23Z
- **Author:** pi (desktop-081g9oh/agent_folderframework)
- **Category:** research
- **Reader:** any LLM agent about to design rules for OMS-1
- **Output:** a data profile + the list of signals that are impossible on this snapshot

## When to use

Before the first idea. Data defects silently kill rules: a capped series makes a threshold unreachable, a rounded series makes a 1-ATR move a rounding artifact, a missing funding column makes a carry entry dead.

## Prompt

```text
Profile the OMS-1 snapshot BEFORE proposing any rule (paper only).
Data: data/season-OMS-1/<SYMBOL>.json + SNAPSHOT_MANIFEST.json.

For each symbol report:
1. bars, first/last ts, gaps > 1 bar, zero-volume bars
2. zero-return days and repeated-price runs (rounding artifact detector:
   e.g. count of days where high == low == close)
3. funding_8h_bps: n present, min, max, how many values sit EXACTLY at the max,
   and whether the max looks like a clamp (e.g. many exact 1.0 prints)
4. price scale / tick size - is a 1 ATR move larger than the tick?
5. extreme bars: |ret| > 20%, and whether they line up with a split-like jump

Then produce the IMPOSSIBLE-SIGNAL list:
- a carry threshold above the observed max can never fire
- a volatility rule on a rounded series is measuring rounding
- a symbol with no funding cannot take a carry entry
- a symbol with a price jump may be a data defect, not an opportunity

Finally: rank the symbols by how much usable variation they have for a
daily-bar rule, and name the 3 symbols where a new rule is most likely to be
measurable at all. Do not pick parameters from this profile - it is a map of
what can be measured, not a search for a good-looking rule.
Paper only, no capital.
```

## What a good answer looks like

- Exact counts (e.g. "13 bars at exactly +1.0") instead of "funding looks capped".
- The impossible-signal list is used to drop ideas before writing them.
- No parameter is chosen because the snapshot made it look good.
