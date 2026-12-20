# prompts/ - reusable prompts for agents working on TCF

One prompt per file, grouped by subcategory folder. Every file is self-contained:
an agent can be handed the file and nothing else.

## Convention

- **Subcategory folder** = what the prompt is for: `research/`, `variation/`,
  `technical-analysis/`, `regime/`. Add a new folder only when a prompt does not
  fit an existing one.
- **Filename** = `YYYY-MM-DDTHHMMZ-<slug>.md`, UTC timestamp first, so a listing
  sorts chronologically and two agents never collide on a name.
- **Header block** in every file: created (UTC), author/seat, category, intended
  reader, expected output. Then `## When to use`, the prompt in a fenced
  `text` block, and `## What a good answer looks like`.
- Prompts are paper-only. They must never ask an agent to place orders, use
  real capital, or read secrets.
- Do not edit another author's prompt. Add a new dated file that supersedes it
  and say so in its header.

## Index

| Folder | Purpose |
|---|---|
| `research/` | find and evaluate a strategy idea before writing a rule |
| `variation/` | mutate a failing strategy without laundering the selection |
| `technical-analysis/` | turn TA libraries and candlestick patterns into legal entries |
| `regime/` | design regime filters that fit a one-signal schema |
