"""Stage 3 of the arena: file the external review, with the captures as its evidence.

Stage 2 carried eight rows out of the debate. Stage 3 handed each of those rows to an outside
model in a sealed prompt and asked one question: what single measurable observation would make
you stop believing this rule. Fourteen answers were captured from two sites, seven under the
first version of the prompt and seven under the second, and then the review was never filed.
This script files it.

WHAT IS EVIDENCE HERE AND WHAT IS NOT

  the captures    `research/arena-stage3-answers/*.md`, byte for byte what the sites returned
                  (this script records each file's sha256 so "verbatim" stays checkable after
                  the capture machine is gone). The verdicts are quoted, never paraphrased.
  the prompts     `research/arena-stage3-answers/prompts/`, the exact text each capture
                  answered, likewise hashed.
  the numbers     `harness.engine.replay` on each class's own season bars at
                  `scoring.cost_for(asset_class)`, over the same eight `CARRIED` rows and the
                  same `ALWAYS_ON` twin `scripts/arena_stage4_decisions.py` runs. No figure in
                  this document is copied out of a capture.

Nothing in Stage 3 decides anything. Every answer here is one model's opinion on one rule and
four numbers; none of them was reproduced by the model, and none is counted as a vote. The only
thing downstream that uses this stage is the origin of the two falsifier families it produced,
F1 and F2, which Stage 4 then runs on measured data.

Usage:
  python scripts/arena_stage3_external_review.py --out research/2026-12-25-arena-stage3-external-review.md
  python scripts/arena_stage3_external_review.py --json out.json       # print the document instead
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from harness import engine, scoring  # noqa: E402
from scripts.arena_stage4_decisions import (  # noqa: E402
    ALWAYS_ON, CARRIED, find_entry, index_entries, season_of, trade_excess_bp)
from scripts.rank_entries_by_class import active_seasons  # noqa: E402

CAPTURE_DIR = os.path.join(ROOT, "research", "arena-stage3-answers")
PROMPT_DIR = os.path.join(CAPTURE_DIR, "prompts")
DEFAULT_DOC = os.path.join(ROOT, "research", "2026-12-25-arena-stage3-external-review.md")

# The six classes the captures cover. MEMECOIN and FUTURES were carried by Stage 2 but never
# answered by a site, so they have no capture and no section here; the residual table is the
# six that do, in the order `CARRIED` prints them.
CAPTURE_CLASSES = ("CRYPTO", "COMMODITY", "EQUITY", "ETF", "FOREX", "BOND")

VARIANTS = ("v1", "v2")
HEADER_KEYS = ("tab", "site", "model", "timestamp_utc", "prompt_file")
PARTS = ("MECHANISM", "CONTROL", "FALSIFIER", "VERDICT")

PART_RE = re.compile(r"^(?:(\d+)\.\s*)?(MECHANISM|CONTROL|FALSIFIER|VERDICT):\s*(.*)$")
FILED_RE = re.compile(r"excess as filed: ([+-][\d.]+) bp over (\d+) trades")
TWIN_RE = re.compile(r"always-on control[^:]*: ([+-][\d.]+) bp")
MARKET_RE = re.compile(r"market-entry control[^:]*: ([+-][\d.]+) bp")

# The two falsifier families, quoted from the captures they first appear in. F1 is the only
# falsifier any answer stated as a mean rather than a robustness check; F2 is tab 83's, word
# for word the same in all six classes it answered, with only the quoted residual changing.
F1_SOURCE = "78_CRYPTO_v2.md"
F1_QUOTE = ("The filed rule's mean excess per trade falling to or below the always-on control's "
            "mean excess, proving the breakout signal adds no selection value over a blind short.")
F2_SOURCE = "83_CRYPTO_v2.md"
F2_STEM = ("Removing the single best trade leaves residual excess over the always-on control at "
           "or below zero")
F2_TAIL = "residual is concentrated in one trade."

# The sentence that dates the late v1 captures to the second prompt's instruction.
V2_INSTRUCTION_MARKER = "They instructed not KILL for n."

NOT_PROPOSED = ("out-of-sample or forward-window evaluation, parameter or cost sensitivity, a "
                "regime split, or trade-sequence dependence")

ADVISORY = (
    "Stage 3 decides nothing. Every answer filed here is one language model's advisory opinion on "
    "one rule and four numbers: none of them was measured by the model, none was reproduced by "
    "it, and no verdict below is counted as a vote for or against a row. The only product of "
    "this stage that anything downstream uses is the origin of the two falsifier families this "
    "file inventories \u2014 F1 from tab 78 and F2 from tab 83 \u2014 which the Stage 4 file runs "
    "on measured data. A KEEP or a KILL printed in a capture carries no weight in any decision."
)

CAPTURE_ROW = re.compile(
    r"^\| (\d+) \| `([^`]+)` \| ([A-Z]+) \| (v[12]) \| (\d+) \| ([^|]+) \| ([^|]+) "
    r"\| ([\dT:Z-]+) \| ([0-9a-f]{64}) \|$", re.M)
VERDICT_ROW = re.compile(r"^\| ([A-Z]+) \| (\d+) \| `([^`]+)` \| `([^`]+)` \|$", re.M)
PROMPT_ROW = re.compile(r"^\| `([^`]+\.txt)` \| [^|]+ \| ([0-9a-f]{64}) \|$", re.M)
RESIDUAL_ROW = re.compile(
    r"^\| ([A-Z]+) \| (\d+) \| ([+-][\d.]+) \| ([+-][\d.]+) \| ([+-][\d.]+) \| ([+-][\d.]+) "
    r"\| ([\d.]+%|\u2014) \| ([+-][\d.]+) \|$", re.M)
HEAD_RE = re.compile(r"^### ([A-Z]+) \u2014 `([^`]+)`$", re.M)
COUNTS_RE = re.compile(r"(\d+) captures came back from (\d+) sites over (\d+) classes")
DODGED_RE = re.compile(r"(\d+) of the (\d+) v2 verdicts open with `WATCH`")


# ---- the captures ----------------------------------------------------------


def parse_capture(path):
    """One capture file as a dict: header fields, hashed bytes, and the four answer parts.

    The header is `key: value` lines, then a `---` line, then the answer. Anything the model
    printed before the first labelled part is kept as `preamble` rather than dropped, because
    whether a site reasoned in the open is one of the defects this file reports.
    """
    with open(path, "rb") as fh:
        raw = fh.read()
    text = raw.decode("utf-8")
    if "\n---\n" not in text:
        raise ValueError("%s: no `---` header terminator" % path)
    head, body = text.split("\n---\n", 1)
    header = {}
    for line in head.split("\n"):
        if not line.strip():
            continue
        key, sep, value = line.partition(":")
        if not sep:
            raise ValueError("%s: header line %r is not `key: value`" % (path, line))
        header[key.strip()] = value.strip()
    missing = [k for k in HEADER_KEYS if k not in header]
    if missing:
        raise ValueError("%s: header has no %s" % (path, ", ".join(missing)))
    name = os.path.basename(path)[:-3]
    version = "v2" if name.endswith("_v2") else "v1"
    stem = name[:-3] if version == "v2" else name
    tab, _, cls = stem.partition("_")
    found = {
        "file": os.path.basename(path),
        "sha256": hashlib.sha256(raw).hexdigest(),
        "class": cls,
        "version": version,
        "tab": header["tab"],
        "site": header["site"],
        "model": header["model"],
        "timestamp_utc": header["timestamp_utc"],
        "prompt": os.path.basename(header["prompt_file"]),
    }
    found.update(parts_of(body))
    return found


def parts_of(body):
    """The four labelled parts of one answer, plus whatever preceded the first label."""
    parts = {}
    preamble = []
    order = []
    current = None
    for line in body.split("\n"):
        m = PART_RE.match(line)
        if m:
            current = m.group(2)
            parts[current] = [m.group(3).strip()]
            order.append((current, m.group(1)))
            continue
        if current is None:
            preamble.append(line)
        elif line.strip():
            parts[current].append(line.strip())
    joined = dict((k, " ".join(x for x in v if x).strip()) for k, v in parts.items())
    absent = [p for p in PARTS if p not in joined]
    if absent:
        raise ValueError("an answer has no %s part" % ", ".join(absent))
    numbering = dict(order)
    return {"parts": joined,
            "preamble": "\n".join(preamble).strip(),
            "numbered": [numbering.get(p) for p in PARTS]}


def load_captures(root=ROOT):
    """Every capture on disk, in `CARRIED` class order, v1 before v2, lowest tab first."""
    top = os.path.join(root, "research", "arena-stage3-answers")
    found = {}
    for name in sorted(os.listdir(top)):
        if not name.endswith(".md"):
            continue
        cap = parse_capture(os.path.join(top, name))
        found[(cap["class"], cap["version"], cap["tab"])] = cap
    missing = [(c, v) for c in CAPTURE_CLASSES for v in VARIANTS
               if (c, v, None) not in found
               and not any(k[0] == c and k[1] == v for k in found)]
    if missing:
        raise SystemExit("no capture for %s" % ", ".join("%s %s" % x for x in missing))
    stray = sorted(set(k[0] for k in found) - set(CAPTURE_CLASSES))
    if stray:
        raise SystemExit("captures for %s, which is not one of the six captured classes"
                         % ", ".join(stray))
    return [found[k] for k in sorted(found, key=lambda k: (CAPTURE_CLASSES.index(k[0]),
                                                           VARIANTS.index(k[1]),
                                                           int(k[2])))]


def captures_by_class(captures):
    out = dict((c, []) for c in CAPTURE_CLASSES)
    for cap in captures:
        out[cap["class"]].append(cap)
    return out


# ---- measurement -----------------------------------------------------------


def build(root=ROOT):
    """One row per captured class: the season replay, both controls, and F1 and F2."""
    captures = load_captures(root)
    seen = captures_by_class(captures)
    entries = index_entries(root)
    seasons = list(active_seasons(root))
    bars = {s: scoring.load_scored_bars(os.path.join(root, "data"), s) for s in seasons}
    rows = []
    for cls, key in CARRIED:
        if cls not in seen:
            continue
        found = find_entry(entries, cls, key)
        if found is None:
            raise SystemExit("no entry file under entries/ carries `%s`" % key)
        path, entry = found
        season = season_of(path)
        market = bars[season]
        symbol_bars = market[entry["symbol"]]
        cost_bp = scoring.cost_for(cls)
        if cost_bp is None:
            raise SystemExit("%s has no cost of record" % cls)
        base = trade_excess_bp(entry, symbol_bars, market, cost_bp)
        if not base:
            raise SystemExit("%s `%s`: the as-filed replay closes no trade" % (cls, key))
        twin_entry = copy.deepcopy(entry)
        twin_entry["signal"] = copy.deepcopy(ALWAYS_ON)
        twin = trade_excess_bp(twin_entry, symbol_bars, market, cost_bp)
        if not twin:
            raise SystemExit("%s `%s`: the always-on twin closes no trade" % (cls, key))
        market_entry = copy.deepcopy(entry)
        market_entry["entry_rule"] = "next bar open"
        by_market = trade_excess_bp(market_entry, symbol_bars, market, cost_bp)
        base_mean, twin_mean = mean(base), mean(twin)
        kept = mean(sorted(base)[:-1]) if len(base) > 1 else None
        row = {
            "class": cls,
            "entry_id": key,
            "path": os.path.relpath(path, root).replace(os.sep, "/"),
            "season": season,
            "symbol": entry["symbol"],
            "side": entry["side"],
            "cost_bp": cost_bp,
            "n": len(base),
            "n_twin": len(twin),
            "time_stop_bars": max(1, int(entry["exit_rule"].get("time_stop_bars", 10) or 1)),
            "fire_rate": engine.signal_fire_rate(entry, symbol_bars),
            "twin_fire_rate": engine.signal_fire_rate(twin_entry, symbol_bars),
            "filed_mean_bp": base_mean,
            "twin_mean_bp": twin_mean,
            "f1_residual_bp": base_mean - twin_mean,
            "f2_mean_bp": kept,
            "f2_residual_bp": None if kept is None else kept - twin_mean,
            "market_mean_bp": mean(by_market),
            "sites": sorted(dict((c["tab"], c["site"]) for c in seen[cls]).items()),
            "captures": [dict(file=c["file"], tab=c["tab"], site=c["site"],
                              model=c["model"], version=c["version"],
                              timestamp_utc=c["timestamp_utc"], prompt=c["prompt"],
                              sha256=c["sha256"], preamble=bool(c["preamble"]))
                         for c in seen[cls]],
        }
        row["market_diff_bp"] = row["market_mean_bp"] - base_mean
        row["share_pct"] = 100.0 * twin_mean / base_mean if base_mean else None
        row["prompt_claims"] = prompt_claims(os.path.join(root, "research",
                                                          "arena-stage3-answers", "prompts",
                                                          "P2-%s.txt" % cls))
        rows.append(row)
    return rows


def mean(xs):
    return sum(xs) / len(xs) if xs else None


def prompt_claims(path):
    """The four numbers a class's v2 prompt handed the model, as the prompt states them."""
    with open(path, encoding="utf-8") as fh:
        text = fh.read()
    filed, twin, market = FILED_RE.search(text), TWIN_RE.search(text), MARKET_RE.search(text)
    if not (filed and twin and market):
        raise SystemExit("%s does not state the three evidence numbers" % path)
    return {"excess_bp": float(filed.group(1)), "n": int(filed.group(2)),
            "twin_bp": float(twin.group(1)), "market_bp": float(market.group(1))}


# ---- rendering -------------------------------------------------------------


def num(x):
    return "\u2014" if x is None else "%+.2f" % x


def trades(n):
    return "%d trade" % n if n == 1 else "%d trades" % n


def capture_table(rows, captures):
    lines = ["| # | capture | class | version | tab | site | model | captured (UTC) | sha256 |",
             "|---:|---|---|---|---:|---|---|---|---|"]
    for i, cap in enumerate(captures, 1):
        lines.append("| %d | `%s` | %s | %s | %s | %s | %s | %s | %s |" % (
            i, cap["file"], cap["class"], cap["version"], cap["tab"], cap["site"],
            cap["model"], cap["timestamp_utc"], cap["sha256"]))
    return lines


def prompt_table(root):
    top = os.path.join(root, "research", "arena-stage3-answers", "prompts")
    lines = ["| prompt | answered by | sha256 |", "|---|---|---|"]
    names = ["PROMPT.txt"]
    names += ["P-%s.txt" % c for c in CAPTURE_CLASSES]
    names += ["P2-%s.txt" % c for c in CAPTURE_CLASSES]
    for name in names:
        path = os.path.join(top, name)
        with open(path, "rb") as fh:
            digest = hashlib.sha256(fh.read()).hexdigest()
        if name == "PROMPT.txt":
            used = "the v1 template every `P-<CLASS>.txt` was cut from"
        else:
            used = "%s %s" % ("v1" if name.startswith("P-") else "v2", name.split("-")[1][:-4])
        lines.append("| `%s` | %s | %s |" % (name, used, digest))
    return lines


def verdict_table(by_class):
    lines = ["| class | tab | v1 verdict (`P-<CLASS>.txt`) | v2 verdict (`P2-<CLASS>.txt`) |",
             "|---|---:|---|---|"]
    for cls in CAPTURE_CLASSES:
        caps = by_class[cls]
        for tab in sorted(set(c["tab"] for c in caps), key=int):
            one = [c for c in caps if c["tab"] == tab]
            v1 = [c for c in one if c["version"] == "v1"]
            v2 = [c for c in one if c["version"] == "v2"]
            lines.append("| %s | %s | `%s` | `%s` |" % (
                cls, tab,
                v1[0]["parts"]["VERDICT"] if v1 else "no capture",
                v2[0]["parts"]["VERDICT"] if v2 else "no capture"))
    return lines


def residual_table(rows):
    lines = [
        "| class | n | excess as filed bp | always-on bp | selection residual bp "
        "| drop-best residual bp | always-on share | market-entry \u2212 filed bp |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for row in rows:
        lines.append("| %s | %d | %s | %s | %s | %s | %s | %s |" % (
            row["class"], row["n"], num(row["filed_mean_bp"]), num(row["twin_mean_bp"]),
            num(row["f1_residual_bp"]), num(row["f2_residual_bp"]),
            "\u2014" if row["share_pct"] is None or row["twin_mean_bp"] < 0
            else "%.1f%%" % row["share_pct"],
            num(row["market_diff_bp"])))
    return lines


def share_text(row):
    if row["twin_mean_bp"] < 0:
        return ("the passive control *loses* %.2f bp on the same exits and accounts for none of it"
                % abs(row["twin_mean_bp"]))
    return "the passive control earns %.1f%% of it" % row["share_pct"]


def replay_block(row):
    fires = row["f2_residual_bp"] <= 0
    return [
        "### %s \u2014 `%s`" % (row["class"], row["entry_id"]),
        "",
        "`%s` \u00b7 season `%s` \u00b7 %s %s \u00b7 cost of record %.2f bp \u00b7 n=%d as filed, "
        "%d on the always-on control \u00b7 time stop %d bars, so a 28-bar forward window "
        "admits at most %s"
        % (row["path"], row["season"], row["symbol"], row["side"], row["cost_bp"],
           row["n"], row["n_twin"], row["time_stop_bars"],
           trades(max(1, 28 // row["time_stop_bars"]))),
        "",
        "| test | statistic | value | verdict |",
        "|---|---|---:|---|",
        "| F1 | mean excess per trade | %s bp | clear |" % num(row["filed_mean_bp"]),
        "| F1 | always-on control mean | %s bp | residual %s bp |"
        % (num(row["twin_mean_bp"]), num(row["f1_residual_bp"])),
        "| F2 | mean with the best trade removed | %s bp | residual %s bp, %s |"
        % (num(row["f2_mean_bp"]), num(row["f2_residual_bp"]), "fires" if fires else "clear"),
        "| \u2014 | market-entry control mean | %s bp | filed \u2212 market %s bp |"
        % (num(row["market_mean_bp"]), num(row["market_diff_bp"])),
        "",
        "- %s `%s` (%s %s, n=%d): mean excess %s bp per trade against the always-on control's "
        "%s bp, so %s. The captures' own falsifier %s on the measured season: with the single "
        "biggest trade removed the rule still clears the control by %s bp, so %s"
        % (row["class"], row["entry_id"], row["symbol"], row["side"], row["n"],
           num(row["filed_mean_bp"]), num(row["twin_mean_bp"]), share_text(row),
           "fires" if fires else "does not fire", num(row["f2_residual_bp"]),
           "*this row's residual is one trade and not a mechanism*" if fires else
           "what is left of it is not one trade."),
        "",
    ]


def fill_term_sentence(rows):
    zero = [r["class"] for r in rows if abs(r["market_diff_bp"]) < 5e-9]
    if len(zero) == len(rows):
        return ("The market-entry control is numerically identical to the filed excess in all six "
                "classes, so the fill term is zero everywhere: every one of these rules already "
                "enters at the next bar's open, which is exactly where the buy-and-hold reference "
                "is marked, and moving the entry cannot move the number.")
    return ("The market-entry control is identical to the filed excess in %d of the six classes "
            "(%s); the fill term is non-zero for %s."
            % (len(zero), ", ".join(zero),
               ", ".join(r["class"] for r in rows if r["class"] not in zero)))


def twin_side_sentence(rows):
    negative = [r["class"] for r in rows if r["twin_mean_bp"] < 0]
    smaller = [r["class"] for r in rows if 0 <= r["twin_mean_bp"] < r["filed_mean_bp"]]
    if not negative and len(smaller) == len(rows):
        return ("In all six classes the always-on control is positive and smaller than the filed "
                "excess, so the passive twin accounts for part of every number and never all "
                "of it.")
    head = ("The always-on control is positive and smaller than the filed excess in %d of the six "
            "classes (%s)." % (len(smaller), ", ".join(smaller)))
    if negative:
        head += (" In %s it is negative, so the passive twin loses money on the same exits and "
                 "accounts for none of the filed excess." % ", ".join(negative))
    return head


def dodged_section(captures):
    v2 = [c for c in captures if c["version"] == "v2"]
    v1 = [c for c in captures if c["version"] == "v1"]
    v2_words = [c["parts"]["VERDICT"].split(".")[0].split(" ")[0].strip() for c in v2]
    v1_kills = sorted((c for c in v1 if c["parts"]["VERDICT"].startswith("KILL")),
                      key=lambda c: c["timestamp_utc"])
    v1_watch = sorted((c for c in v1 if c["parts"]["VERDICT"].startswith("WATCH")),
                      key=lambda c: c["timestamp_utc"])
    latest_v2 = max(c["timestamp_utc"] for c in v2)
    late_v1 = [c for c in v1 if c["timestamp_utc"] > latest_v2]
    all_watch = all(w == "WATCH" for w in v2_words)
    lines = [
        "## 2. Dodged on sample size, and why v1 is not reproducible",
        "",
        "The rule, applied to the answer and not to the author. Under the second prompt a `KILL` "
        "justified only by the size of the sample is **dodged**, because that prompt states in as "
        "many words that the sample is small by construction and that judging n insufficient is "
        "not an answer to either question it asks.",
        "",
        "**No v2 capture is dodged.** %d of the %d v2 verdicts open with `WATCH`%s; each names a "
        "mechanism, judges the controls against the numbers it was given, names a measurable "
        "falsifier and answers WATCH. Not one opens with `KILL`, so nothing in v2 rests on n."
        % (sum(1 for w in v2_words if w == "WATCH"), len(v2_words),
           "" if all_watch else " (verdicts: %s)" % ", ".join(w or "?" for w in v2_words)),
        "",
        "Under the first prompt a sample-size `KILL` was invited rather than forbidden, so it is "
        "not dodged; it is also not a finding, and it is not stable:",
        "",
        "- %s answer `KILL` on the n-gate and are stamped %s, and each one's own CONTROL "
        "paragraph puts the always-on control at a fraction of the filed excess rather than at "
        "all of it, so the residual each of them recorded is positive. The reason each gives for "
        "the `KILL` is the size of the sample, not that residual."
        % (", ".join("`%s`" % c["file"] for c in v1_kills),
           "\u2013".join([v1_kills[0]["timestamp_utc"], v1_kills[-1]["timestamp_utc"]])
           if v1_kills else "the same morning"),
        "- %s answer `WATCH` on the same v1 prompt, and all %d are stamped %s \u2014 later than "
        "every v2 capture (the latest is %s)."
        % (", ".join("`%s`" % c["file"] for c in v1_watch), len(v1_watch),
           " and ".join(sorted(set(c["timestamp_utc"] for c in v1_watch))), latest_v2),
        "- the copies of those three that preceded this re-capture were recorded at the time as "
        "`KILL` on the n-gate. They are not among the bytes committed here, so this file reports "
        "the consequence and not the evidence: the same v1 prompt, on the same tab, produced "
        "`KILL` and then `WATCH`.",
        "",
        "The committed bytes carry one direct witness that the late v1 pass was answering a "
        "different question. `83_ETF.md` still prints the reasoning DeepSeek emitted before its "
        "answer, and that reasoning says \u201c%s\u201d \u2014 which is the **v2** prompt's "
        "clause, not the v1 close (\u201cif the evidence is too thin to decide, say so in part "
        "4\u201d). A v1 capture whose reasoning cites the v2 instruction was not answering the "
        "v1 prompt." % V2_INSTRUCTION_MARKER,
        "",
        "Consequence, and the reason this stage is filed and not counted: **v1 verdicts are not "
        "reproducible and must not be treated as votes.** Only v2 is comparable across classes, "
        "and v2 is unanimous `WATCH` on seven captures, which is one opinion repeated, not seven "
        "independent ones.",
        "",
    ]
    return lines


def falsifier_section(captures):
    by_file = dict((c["file"], c) for c in captures)
    f1 = by_file.get(F1_SOURCE)
    if f1 is None or F1_QUOTE not in f1["parts"]["FALSIFIER"]:
        raise SystemExit("%s does not state F1 as quoted" % F1_SOURCE)
    f2 = by_file.get(F2_SOURCE)
    if f2 is None or F2_STEM not in f2["parts"]["FALSIFIER"]:
        raise SystemExit("%s does not state F2 as quoted" % F2_SOURCE)
    same_tab = [c for c in captures if c["site"] == by_file[F2_SOURCE]["site"]]
    stated = [c for c in same_tab if F2_STEM in c["parts"]["FALSIFIER"]]
    with_tail = [c for c in stated if F2_TAIL in c["parts"]["FALSIFIER"]]
    silent = sorted(set(c["file"] for c in same_tab) - set(c["file"] for c in stated))
    return [
        "## 4. Falsifier inventory \u2014 two families came back, and nothing else did",
        "",
        "**F1 \u2014 the mean-excess comparison** (`%s`, tab %s, `%s`). The only falsifier anyone "
        "stated as a mean rather than as a robustness check:"
        % (F1_SOURCE, f1["tab"], f1["site"]),
        "",
        "> " + F1_QUOTE,
        "",
        "**F2 \u2014 drop the single best trade** (`%s`, tab %s, `%s`):"
        % (F2_SOURCE, f2["tab"], f2["site"]),
        "",
        "> " + f2["parts"]["FALSIFIER"],
        "",
        "%d of the %d captures `%s` returned state that sentence; %d of them go on to name the "
        "residual they were printed, as `i.e. the +<residual> bp %s`, and %s states the same test "
        "in its own words."
        % (len(stated), len(same_tab), f2["site"], len(with_tail), F2_TAIL,
           " and ".join("`%s`" % f for f in silent) or "none"),
        "",
    ] + [
        "**Not proposed by anyone:** " + NOT_PROPOSED + ". No capture asks for a second season, a "
        "sensitivity sweep, or a split of the trades by regime, and none of those is run here; "
        "F1 and F2 are the only tests this stage hands forward.",
        "",
        "Both families are computable from the filed season data, which is what makes them usable "
        "as a decision procedure at all: section 3 computes F1 and F2 for every captured class "
        "from `harness.engine.replay` on that class's own bars.",
        "",
    ]


def defects_section(rows, captures):
    no_model = [c for c in captures if c["model"] == "not shown"]
    named = [c for c in captures if c["model"] != "not shown"]
    # A site that renders the parts as `<ol>` items numbers them all `1.`; that is the site's
    # markup and not the model reordering its answer, and it is recorded rather than repaired.
    numbered = [c for c in captures
                if len([n for n in c["numbered"] if n]) > 1
                and len(set(n for n in c["numbered"] if n)) == 1]
    with_preamble = [c for c in captures if c["preamble"]]
    two_sites = [r["class"] for r in rows if len(r["sites"]) > 1]
    one_site = [r["class"] for r in rows if len(r["sites"]) == 1]
    v2_watch = all(c["parts"]["VERDICT"].startswith("WATCH")
                   for c in captures if c["version"] == "v2")
    return [
        "## 5. Coverage and the five capture defects",
        "",
        "**Coverage.** %d of the six classes have one site: %s. Only %s has two (%s), so site "
        "disagreement is measured for one class out of six, and it is not measured there either "
        "once the version is controlled for: %s."
        % (len(one_site), ", ".join(one_site), " and ".join(two_sites),
           "; ".join("%s tab %s" % (r["class"], " + tab ".join(t for t, _ in r["sites"]))
                     for r in rows if len(r["sites"]) > 1),
           "both tabs answered WATCH under v2, so the two sites did not disagree where they can "
           "be compared" if v2_watch else "the v2 verdicts differ between sites"),
        "",
        "The five defects, listed and not repaired \u2014 the captures are evidence, so a defect "
        "in a capture is reported here and left in the file:",
        "",
        "1. **No model of record.** %d of the %d captures carry `model: not shown`, because the "
        "site's picker was never read: only %s names a model on the page (`%s`), and its own v2 "
        "capture does not." % (len(no_model), len(captures),
                               ", ".join("`%s`" % c["file"] for c in named),
                               ", ".join(sorted(set(c["model"] for c in named)))),
        "2. **Renumbered parts.** %s renders the numbered parts all as `1.` \u2014 the site's "
        "`<ol>` markup, not the model reordering the four parts; the answer is still four parts "
        "in order." % (", ".join("`%s`" % c["file"] for c in numbered)
                       or "No capture"),
        "3. **Visible reasoning, kept in one capture and cut from the rest.** DeepSeek printed "
        "its reasoning before some answers; %s still carries it above the `MECHANISM:` line, and "
        "the answers that were cut there are now indistinguishable in the bytes from a model "
        "that reasoned silently. The reasoning is not evidence and no sentence in this file "
        "rests on it, though one of its clauses is used as a date in section 2."
        % (", ".join("`%s`" % c["file"] for c in with_preamble) or "no capture"),
        "4. **Site coverage.** The other %d classes have one site each, so outside CRYPTO no "
        "answer in this file has a second site behind it to check it against."
        % len(one_site),
        "5. **Two sites that could not be filed.** `publicai.co` (tabs 93 and 290) composes and "
        "submits but answers in prose and never in the four labelled parts, so nothing from it "
        "can be filed as a capture; `chat.qwen.ai` (tab 78) lost its composer mid-session, which "
        "is why it returned two captures and no more. Both facts were recorded at capture time "
        "and cannot be re-derived from the bytes here.",
        "",
    ]


def render(rows, root=ROOT, captures=None):
    captures = load_captures(root) if captures is None else captures
    by_class = captures_by_class(captures)
    lines = [
        "# Arena Stage 3 \u2014 the external review, filed with its captures as evidence",
        "",
        "Stage 3 of the arena (card `tcf-27`, issue [#220](https://github.com/eltonaguiar/"
        "TradingCompetitionFrameworks/issues/220)) put %d of the %d rows Stage 2 carried into a "
        "sealed prompt on two outside models and asked one question: what single measurable "
        "observation would make you stop believing this rule. %s were carried and never "
        "prompted, so nothing here covers them and this stage says nothing about them. %d "
        "captures came back from %d sites over %d classes, %d under the first version of the "
        "prompt and %d under the second, and the stage was never filed. This is that filing."
        % (len(rows), len(CARRIED),
           " and ".join(cls for cls, _ in CARRIED if cls not in CAPTURE_CLASSES),
           len(captures), len(set(c["site"] for c in captures)), len(CAPTURE_CLASSES),
           sum(1 for c in captures if c["version"] == "v1"),
           sum(1 for c in captures if c["version"] == "v2")),
        "",
        "Generated by `scripts/arena_stage3_external_review.py`; re-run it, and never edit a "
        "number or a quotation here by hand. `harness/tests/test_arena_stage3_external_review.py` "
        "re-derives every figure, re-hashes every capture and fails on one altered digit.",
        "",
        "> " + ADVISORY,
        "",
        "The captures are committed verbatim under `research/arena-stage3-answers/`, with the "
        "exact prompt each of them answered under `research/arena-stage3-answers/prompts/`, and "
        "every one of those files carries its sha256 below. Those hashes are the reason the word "
        "verbatim is checkable: the bytes are pinned here, so a later edit to a capture is a "
        "failing test and not a quiet improvement. The numbers in section 3 are not quoted from "
        "the captures at all \u2014 they are `harness.engine.replay` on each class's own season "
        "bars at `scoring.cost_for(asset_class)`, over the %d of the eight `CARRIED` rows a site "
        "actually answered and the same `RSI(14) > 0` always-on twin that the Stage 4 file runs."
        % len(rows),
        "",
        "## 1. What exists",
        "",
        "| # | capture | class | version | tab | site | model | captured (UTC) | sha256 |",
        "|---:|---|---|---|---:|---|---|---|---|",
    ]
    lines += capture_table(rows, captures)[2:]
    lines += [
        "",
        "%d captures, %d classes, %d sites: %s. Every capture answers one class, and %s is the "
        "only class with two independent sites \u2014 where the two agreed under both prompt "
        "versions, `KILL` on v1 and `WATCH` on v2, so no site disagreement was observed anywhere "
        "it could have been observed."
        % (len(captures), len(CAPTURE_CLASSES), len(set(c["site"] for c in captures)),
           ", ".join("%s x%d" % (s, n) for s, n in sorted(
               (s, sum(1 for c in captures if c["site"] == s))
               for s in set(c["site"] for c in captures))),
           " and ".join(r["class"] for r in rows if len(r["sites"]) > 1) or "no class"),
        "",
        "The prompts, and the hash of each:",
        "",
    ]
    lines += prompt_table(root)
    lines += [
        "",
        evidence_note(rows),
        "",
        "The two versions differ in exactly one place, and it is the place the verdicts turn on. "
        "`P-<CLASS>.txt` closes with \u201cif the evidence is too thin to decide, say so in part "
        "4 instead of inventing certainty\u201d, which invites a `KILL` for a small sample. "
        "`P2-<CLASS>.txt` replaces that close with the statement that the sample is small by "
        "construction, that judging n insufficient is not an answer to either question, and that "
        "a control which merely fails to prove the mechanism means the mechanism survives "
        "unproven. Section 2 turns on that difference.",
        "",
        "### The verdicts, as the models wrote them",
        "",
        "Quoted, not summarised: each cell below is the capture's whole `VERDICT` part, including "
        "the justification the model appended.",
        "",
    ]
    lines += verdict_table(by_class)
    lines += [""]
    lines += dodged_section(captures)
    lines += [
        "## 3. The residual, re-derived from the bars",
        "",
    ]
    lines += residual_table(rows)
    lines += [
        "",
        num_share_note(rows),
        "",
        fill_term_sentence(rows),
        "",
        twin_side_sentence(rows),
        "",
        "The **drop-best residual** is the column the captures' own falsifier names: the mean "
        "excess recomputed with the single largest per-trade excess removed, less the always-on "
        "control's mean. It is the cheapest of the two kills, because a residual that lives in "
        "one trade never needed a significance argument to begin with. It is computed here on the "
        "measured season for every captured class, and it stays above the control in %s: the "
        "residual is not the story of one trade anywhere in this book."
        % (", ".join(r["class"] for r in rows if r["f2_residual_bp"] > 0) or "no class"),
        "",
        "### F1 and F2, one class at a time",
        "",
        "Each block below is the same replay as the table, with the two falsifiers the captures "
        "named computed on it, so a row's verdict can be checked against the capture that asked "
        "for the check rather than against a summary.",
        "",
    ]
    for row in rows:
        lines += replay_block(row)
    lines += falsifier_section(captures)
    lines += defects_section(rows, captures)
    v1_kill = sorted(c["file"] for c in captures
                     if c["version"] == "v1" and c["parts"]["VERDICT"].startswith("KILL"))
    v1_watch = sorted(c["file"] for c in captures
                      if c["version"] == "v1" and c["parts"]["VERDICT"].startswith("WATCH"))
    v2 = [c for c in captures if c["version"] == "v2"]
    negative = [r["class"] for r in rows if r["twin_mean_bp"] < 0]
    lines += [
        "## 6. What this stage is worth",
        "",
        "Two falsifiers and a filing. The falsifiers are worth something because they are "
        "computable from the season's own bars, and because Stage 4 runs them and drops two of "
        "the eight rows on the result; the filing is worth something because it is the only "
        "record of what was asked and what came back, and because the bytes are pinned.",
        "",
        "The opinions are worth nothing on their own, and this file says so rather than counting "
        "them. %d v2 captures unanimous on `WATCH` are one opinion about one prompt, not %d "
        "independent confirmations: %d of the six classes have a single site, CRYPTO is the only "
        "class with two, and the two sites agreed. The %d v1 captures that answered `WATCH` (%s) "
        "did so on a re-capture whose reasoning cites the second prompt, and the %d that answered "
        "`KILL` (%s) did so on the size of the sample, which the second prompt had already ruled "
        "out as an answer. Nobody was asked a question whose answer could settle anything, and "
        "that is why nothing here was counted."
        % (len(v2), len(v2), len([r for r in rows if len(r["sites"]) == 1]),
           len(v1_watch), ", ".join("`%s`" % f for f in v1_watch), len(v1_kill),
           ", ".join("`%s`" % f for f in v1_kill)),
        "",
        "One more thing this stage cannot do, stated so that no reader over-reads section 3. "
        "Those residuals are in-sample, on the same season bars the rows were filed on, and the "
        "drop-best test takes one trade out of a sample as small as %d, which is a large part of "
        "the margin between a lead and a finding. %s has an always-on control that loses money, "
        "which makes its residual look cleanest of the six for the least informative reason. "
        "Those are questions for the forward window and for a second season, not for a filed "
        "review, and this file does not answer them."
        % (min(r["n"] for r in rows),
           ", ".join(negative) if negative else "No class"),
        "",
    ]
    return "\n".join(lines).rstrip() + "\n"


def evidence_note(rows):
    """Whether the four numbers each class's prompt printed are the ones the bars produce."""
    bad = []
    for row in rows:
        p = row["prompt_claims"]
        for name, want, have in (
            ("filed excess", p["excess_bp"], round(row["filed_mean_bp"], 2)),
            ("trade count", p["n"], row["n"]),
            ("always-on control", p["twin_bp"], round(row["twin_mean_bp"], 2)),
            ("market-entry control", p["market_bp"], round(row["market_mean_bp"], 2)),
        ):
            if want != have:
                bad.append("%s %s: the prompt prints %r, the replay says %r"
                           % (row["class"], name, want, have))
    if bad:
        return ("The evidence each prompt printed does **not** reproduce: %s. These captures "
                "answered a question about numbers that are not these bars' numbers." %
                "; ".join(bad))
    drift = [r["class"] for r in rows
             if abs((round(r["filed_mean_bp"], 2) - round(r["twin_mean_bp"], 2))
                    - round(r["f1_residual_bp"], 2)) > 1e-9]
    note = ("The four numbers every prompt handed its model reproduce here to two decimals in all "
            "six classes, so the models were given honest arithmetic whatever else is wrong with "
            "the exercise. A capture's own selection residual is the difference of the two "
            "numbers it was printed, which is why it can differ in the second decimal from the "
            "table's exact one")
    if drift:
        note += ("; it does for %s" % ", ".join(drift))
    return note + "."


def num_share_note(rows):
    negative = [r["class"] for r in rows if r["twin_mean_bp"] < 0]
    note = ("The always-on share is the control's mean divided by the filed excess: it is the "
            "fraction of the number the passive twin would have earned anyway.")
    if negative:
        note += (" It is printed as an em dash for %s, where the control's mean is negative and a "
                 "percentage of the filed excess would be meaningless rather than small."
                 % ", ".join(negative))
    return note


# ---- verification ----------------------------------------------------------


def verify(doc=DEFAULT_DOC, root=ROOT):
    """Re-derive every number in `doc` from the capture files and the bars, and hash both."""
    with open(doc, encoding="utf-8") as fh:
        text = fh.read()
    captures = load_captures(root)
    rows = build(root)
    problems = []

    scratch = sorted(set(re.findall(r"/tmp/[A-Za-z0-9_./-]+", text)))
    if scratch:
        problems.append("the document cites %d path(s) outside the repo, e.g. %s - a capture "
                        "directory on a scratch volume is not reproducible"
                        % (len(scratch), scratch[0]))
    absolute = sorted(set(re.findall(r"/home/[A-Za-z0-9_./-]+", text)))
    if absolute:
        problems.append("the document cites %d absolute path(s), e.g. %s - it must read the same "
                        "in any checkout" % (len(absolute), absolute[0]))

    claimed = {}
    for m in CAPTURE_ROW.finditer(text):
        idx, name, cls, version, tab, site, model, stamp, digest = m.groups()
        claimed[name] = dict(index=int(idx), cls=cls, version=version, tab=tab, site=site,
                             model=model, timestamp_utc=stamp, sha256=digest)
    if len(claimed) != len(captures):
        problems.append("the capture table has %d rows, the capture directory holds %d"
                        % (len(claimed), len(captures)))
    for cap in captures:
        got = claimed.get(cap["file"])
        if got is None:
            problems.append("%s has no row in the capture table" % cap["file"])
            continue
        for name, want, have in (
            ("class", cap["class"], got["cls"]),
            ("version", cap["version"], got["version"]),
            ("tab", cap["tab"], got["tab"]),
            ("site", cap["site"], got["site"]),
            ("model", cap["model"], got["model"]),
            ("timestamp_utc", cap["timestamp_utc"], got["timestamp_utc"]),
            ("sha256", cap["sha256"], got["sha256"]),
        ):
            if want != have:
                problems.append("%s: the %s reads %r, the file says %r"
                                % (cap["file"], name, have, want))
        if cap["parts"]["VERDICT"] not in text:
            problems.append("%s: its verdict is not printed in the document word for word"
                            % cap["file"])
        if cap["version"] == "v2" and not cap["parts"]["VERDICT"].startswith("WATCH"):
            problems.append("%s: a v2 verdict that does not open with WATCH is dodged on the "
                            "sample size the prompt said was not an answer" % cap["file"])

    top = os.path.join(root, "research", "arena-stage3-answers", "prompts")
    printed_prompts = dict(PROMPT_ROW.findall(text))
    for name in sorted(os.listdir(top)):
        if not name.endswith(".txt"):
            continue
        with open(os.path.join(top, name), "rb") as fh:
            digest = hashlib.sha256(fh.read()).hexdigest()
        if printed_prompts.get(name) != digest:
            problems.append("prompt %s: the document prints %r, the file hashes to %s"
                            % (name, printed_prompts.get(name), digest))
    extra = sorted(set(printed_prompts) - set(os.listdir(top)))
    if extra:
        problems.append("the document hashes prompts that are not committed: %s"
                        % ", ".join(extra))

    seen = {}
    for m in RESIDUAL_ROW.finditer(text):
        cls, n, filed, twin, residual, drop, share, market = m.groups()
        seen[cls] = dict(n=int(n), filed=float(filed), twin=float(twin),
                         residual=float(residual), drop=float(drop),
                         share=None if share == "\u2014" else float(share.rstrip("%")),
                         market=float(market))
    if len(seen) != len(rows):
        problems.append("the residual table has %d classes, the build has %d"
                        % (len(seen), len(rows)))
    for row in rows:
        got = seen.get(row["class"])
        if got is None:
            problems.append("%s has no residual row" % row["class"])
            continue
        want_share = (None if row["share_pct"] is None or row["twin_mean_bp"] < 0
                      else round(row["share_pct"], 1))
        for name, want, have in (
            ("n", row["n"], got["n"]),
            ("filed excess", round(row["filed_mean_bp"], 2), got["filed"]),
            ("always-on mean", round(row["twin_mean_bp"], 2), got["twin"]),
            ("selection residual", round(row["f1_residual_bp"], 2), got["residual"]),
            ("drop-best residual", round(row["f2_residual_bp"], 2), got["drop"]),
            ("always-on share", want_share, got["share"]),
            ("market-entry difference", round(row["market_diff_bp"], 2), got["market"]),
        ):
            if want != have:
                problems.append("%s `%s`: the %s reads %r, the replay says %r"
                                % (row["class"], row["entry_id"], name, have, want))
        head = dict(HEAD_RE.findall(text)).get(row["class"])
        if head != row["entry_id"]:
            problems.append("%s: the document's section names %r, the captured row is `%s`"
                            % (row["class"], head, row["entry_id"]))
        for cap in row["captures"]:
            if cap["file"] not in text:
                problems.append("%s: capture %s is not named beside its class"
                                % (row["class"], cap["file"]))

    by_file = dict((c["file"], c) for c in captures)
    for name, quote in ((F1_SOURCE, F1_QUOTE), (F2_SOURCE, F2_STEM)):
        if name not in by_file:
            problems.append("the falsifier witness %s is not committed" % name)
        elif quote not in by_file[name]["parts"]["FALSIFIER"]:
            problems.append("%s does not state the falsifier the document quotes" % name)
        elif quote not in text:
            problems.append("the document does not print the falsifier quoted from %s" % name)

    v2 = [c for c in captures if c["version"] == "v2"]
    if not all(c["parts"]["VERDICT"].startswith("WATCH") for c in v2):
        problems.append("the document claims no v2 capture is dodged, and one is")
    head = COUNTS_RE.search(text)
    printed = tuple(int(x) for x in head.groups()) if head else None
    want = (len(captures), len(set(c["site"] for c in captures)), len(CAPTURE_CLASSES))
    if printed != want:
        problems.append("the document's opening count reads %r, the captures are %r "
                        "(captures, sites, classes)" % (printed, want))
    dodged = DODGED_RE.search(text)
    printed = (int(dodged.group(1)), int(dodged.group(2))) if dodged else None
    want = (sum(1 for c in v2 if c["parts"]["VERDICT"].startswith("WATCH")), len(v2))
    if printed != want:
        problems.append("the document says %r v2 verdicts open with WATCH, the captures say %r "
                        "(printed, of)" % (printed, want))
    late = [c["file"] for c in captures
            if c["version"] == "v1" and c["parts"]["VERDICT"].startswith("WATCH")]
    for name in late:
        if name not in text:
            problems.append("%s is the unstable v1 witness and is not named" % name)
    by_class = dict((r["class"], r) for r in rows)
    for cap in captures:
        if cap["version"] != "v1" or not cap["parts"]["VERDICT"].startswith("KILL"):
            continue
        row = by_class[cap["class"]]
        control = cap["parts"]["CONTROL"]
        for name, value in (("the filed excess", row["filed_mean_bp"]),
                            ("the always-on mean", row["twin_mean_bp"])):
            if ("%.2f" % value) not in control:
                problems.append("%s: its CONTROL part does not name %s (%.2f), so section 2's "
                                "account of that paragraph is not in the bytes"
                                % (cap["file"], name, value))
        if not row["twin_mean_bp"] < row["filed_mean_bp"]:
            problems.append("%s answers KILL on the n-gate while its class's always-on control "
                            "is not smaller than the filed excess" % cap["file"])
    if V2_INSTRUCTION_MARKER not in text:
        problems.append("the document drops the one witness in the bytes that the late v1 pass "
                        "was answering the v2 prompt")
    unprompted = [cls for cls, _ in CARRIED if cls not in CAPTURE_CLASSES]
    for cls in unprompted:
        if "%s of the %d rows" % (len(rows), len(CARRIED)) not in text or cls not in text:
            problems.append("%s was carried and never prompted, and the document does not say so"
                            % cls)
    return {"problems": problems, "captures": len(captures), "rows": len(rows),
            "classes": sorted(seen), "verdicts": dict(
                (c["file"], c["parts"]["VERDICT"].split(" ")[0].rstrip(".")) for c in captures)}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", default=DEFAULT_DOC)
    ap.add_argument("--json", dest="json_out")
    ap.add_argument("--verify", action="store_true")
    args = ap.parse_args(argv)
    if args.verify:
        report = verify(args.out)
        print(json.dumps(report, indent=2, sort_keys=True))
        return 1 if report["problems"] else 0
    captures = load_captures()
    rows = build()
    text = render(rows, captures=captures)
    if args.json_out:
        with open(args.json_out, "w", encoding="utf-8") as fh:
            json.dump({"captures": captures, "rows": rows}, fh, indent=2, sort_keys=True)
    with open(args.out, "w", encoding="utf-8") as fh:
        fh.write(text)
    print("wrote %s (%d captures, %d rows)" % (args.out, len(captures), len(rows)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
