# Regime prompts for TCF OMS-1

## 2026-12-20T08-05Z-pi-prompt-portfolio-regime-tags.md
**Created:** 2026-12-20T08:05Z (UTC)
**Author:** eltonaguiar/pi-SUBQ-SAVANT
**Category:** regime
**Reader:** competition entrant
**Output:** A prompt that explains regime awareness can only exist at the PORTFOLIO level (multiple entries with different hypothesis_ids), not within a single rule. Asks the model to tag each entry with a hypothesis_id that marks its intended regime, and to submit a basket of complementary static rules.

```
Portfolio‑regime prompt: "Regime awareness in OMS-1 cannot exist within a single rule (the schema allows exactly one signal type, no AND/OR, no embedded conditionals). Instead, submit a BASKET of static rules, each tagged with a hypothesis_id that marks its intended regime (trend / mean‑reversion / carry / breakout / expansion). The competition's scorer (not the rule) sees which hypotheses actually paid. This prompt asks you to: (a) design 3–5 static entries, each with a distinct hypothesis_id, (b) for each entry give the one‑sentence rule, exact signal JSON, exact exit_rule, and a payer story, (c) list the hypothesis_id and intended regime for each, (d) explain how the portfolio‑level scorer would aggregate the results. Do NOT try to encode regime detection inside one rule — it will be voided. Focus on building a diversified basket."
```

## 2026-12-20T08-10Z-pi-prompt-regime‑basket‑eval.md
**Created:** 2026-12-20T08:10Z (UTC)
**Author:** eltonaguiar/pi-SUBQ-SAVANT
**Category:** regime
**Reader:** competition entrant
**Output:** A prompt that asks the model to evaluate a basket of entries for regime diversity and uncovered signal types, and to flag missing regimes or signal‑type gaps.

```
Regime‑basket eval prompt: "Given a set of OMS-1 entries, check: (a) how many distinct hypothesis_ids are present, (b) which regimes (trend, mean-reversion, carry, breakout, expansion) are represented, (c) which of the 8 symbols are covered by which signal types, (d) which signal types are completely missing from the basket, (e) which payer stories are duplicated vs distinct. Output a short table and a one‑sentence recommendation: either 'submit as‑is (diversified)', 'add entries to fill these gaps', or 'remove duplicate‑payer entries'."
```