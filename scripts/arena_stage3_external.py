"""Stage 3 of the arena: the six surviving rows go to independent web models, verbatim.

Stage 2 (`research/2026-12-25-arena-stage2-debate.md`) carried eight rows out of eight asset
classes into three replays each and gave six of them the word SURVIVES. Stage 3 asks those six
one question through a real browser session on the fleet's BrowserOS neo instance: does the
reading of the printed numbers hold up to a reader that did not produce them?

WHAT THIS SCRIPT OWNS, AND WHAT IT DOES NOT

It owns the prompt. `prompt_for(row)` is a pure function of the Stage 2 replay figures, so
the same idea gets byte-identical text at every model and a reader can regenerate it. It owns
the document: every figure in `research/2026-12-25-arena-stage3-external.md` is printed from
the replay, and the answer blocks are `research/arena-stage3-answers.json` verbatim, with the
model, the surface, the page id and the capture timestamp beside each one.

It does not own the answers. They arrive from a browser (`scripts/` cannot type into a chat
site), so they are recorded once from the live session and then checked here: the recorded
`prompt_sha256` must equal `sha256(prompt_for(row))`, so an answer to a differently worded
prompt cannot be filed as an answer to this one.

ADVISORY, NOT DECISIVE

    Browseros review is advisory: it can veto a mechanism as incoherent, it cannot outvote a
    replay.

A model that calls a row incoherent is recorded as a veto candidate and carried into Stage 4;
it cannot turn a SURVIVES verdict into a LOST_TO_CONTROL, because that word is decided by the
controls' measured excess and nothing else. The converse also holds: a model that likes a row
does not promote it. Stage 4 makes the entry / variation / replacement / drop decision and
files it as a PR, not as prose here.

VERDICT EXTRACTION

Each prompt asks for four numbered lines whose fourth is one word from PROMOTE, REFRAME,
REJECT. `verdict_of` reads the fourth line first (the line that starts `4`, or the line that
says `VERDICT`) and falls back to the last of the three words in the answer, so a model that
ignores the layout still lands somewhere recorded rather than in an untallied bucket. The
source of the word is recorded with it - `verdict line` or `last mention` - so a reader can
see which models obeyed the format and which did not.

Usage:
  python scripts/arena_stage3_external.py --emit-prompts DIR   # one prompt per surviving row
  python scripts/arena_stage3_external.py --out DOC            # render the document
  python scripts/arena_stage3_external.py --check              # re-derive the committed doc
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from scripts import arena_stage2_controls as stage2  # noqa: E402

DEFAULT_DOC = os.path.join(ROOT, "research", "2026-12-25-arena-stage3-external.md")
DEFAULT_ANSWERS = os.path.join(ROOT, "research", "arena-stage3-answers.json")

# The end-of-prompt marker. The reply is everything the page shows after the last occurrence of
# this token, so a chat UI echoing the prompt cannot be read as an answer, and no per-site
# answer container has to be guessed. It must appear exactly once and last in every prompt.
MARKER = "END-OF-PROMPT-7Q2X"

# The independent models, one surface each. Recorded here so a reviewer cannot be swapped for a
# second opinion from the same model under a different name, and so the doc's provenance table
# is generated rather than typed.
REVIEWERS = (
    ("DeepSeek", "chat.deepseek.com", "https://chat.deepseek.com/"),
    ("Qwen3.7-Plus", "chat.qwen.ai", "https://chat.qwen.ai/"),
    ("Solar Mini 4.5", "solar-chat.upstage.ai", "https://solar-chat.upstage.ai/"),
    ("Public AI", "publicai.co", "https://publicai.co/chat"),
)

VERDICT_WORDS = ("PROMOTE", "REFRAME", "REJECT")
MIN_ANSWER_CHARS = 150
SCHEMA = 1

ADVISORY = ("Browseros review is advisory: it can veto a mechanism as incoherent, it cannot "
            "outvote a replay.")

# The fourth line's own wording, and the question order, are part of the prompt's contract: the
# answers were written against this layout and `verdict_of` reads it.
FOUR_LINES = (
    "1 MECHANISM: does that trigger, held with these exits and this cost, plausibly earn this "
    "excess, or is the excess something the trigger does not own?",
    "2 SAMPLE: is n={n} enough to act on, given how few trades fit the forward window and how "
    "often the trigger fires?",
    "3 COHERENCE: does the excess read as the trigger's timing, or as exit geometry, market "
    "drift, or a property of the measurement?",
    "4 VERDICT: exactly one word, PROMOTE or REFRAME or REJECT, then at most two sentences of "
    "reason. PROMOTE means file it as an entry, REFRAME means file it as a variation with the "
    "stated change, REJECT means the mechanism is incoherent or the number is an artifact.",
)


def num(x):
    """A basis-point figure, signed and rounded to 0.01 bp - the same form Stage 2 prints."""
    return "%+.2f" % x


def survivors(rows):
    """The rows Stage 2 marked SURVIVES, in class order."""
    return [r for r in rows if "SURVIVES" in r["verdicts"]]


def trigger_note(row):
    """The firing condition the engine actually evaluates, in words, from the filed signal.

    `breakout` and `cross` read a level and can break either way, so the direction the entry
    trades is part of the trigger; an `indicator` or `carry` signal compares a number to a
    threshold and fires the same bars for either side. Printing the condition is a disclosure of
    the rule, not a hint: without it a reader is asked to judge a trigger it cannot see, and
    several answers said exactly that.
    """
    try:
        sig = json.loads(row["signal"]) if isinstance(row["signal"], str) else row["signal"]
    except ValueError:
        return "trigger, as filed: %s" % row["signal"]
    side, kind = row["side"], sig.get("type")
    if kind == "breakout":
        look, buf = int(sig.get("lookback", 20)), float(sig.get("buffer_atr", 0) or 0)
        edge = "the lowest low" if side == "SHORT" else "the highest high"
        pad = (" by more than %.2f ATR(14)" % buf) if buf else " with no buffer"
        return ("trigger, as the engine evaluates it: a bar whose close is beyond %s of the "
                "prior %d bars%s, so a %s breakout" % (edge, look, pad, side))
    if kind == "cross":
        return ("trigger, as the engine evaluates it: the %s(%s) crossing the %s(%s) in the "
                "direction this %s entry trades"
                % (sig.get("kind"), sig.get("fast"), sig.get("kind"), sig.get("slow"), side))
    if kind == "indicator":
        return ("trigger, as the engine evaluates it: %s(%d) %s %s on the bar, which fires the "
                "same bars for LONG and SHORT, so the side only chooses the direction traded"
                % (sig.get("name"), int(sig.get("window", 14)), sig.get("op"), sig.get("value")))
    if kind == "carry":
        return ("trigger, as the engine evaluates it: %s %s %s on the bar, a comparison rather "
                "than a price level, so the side only chooses the direction traded"
                % (sig.get("metric"), sig.get("op"), sig.get("value")))
    return "trigger, as filed: %s" % row["signal"]


def result_note(row):
    """Units the figures are in. A mean read as a total manufactures a cost inconsistency."""
    return ("Every net and excess figure below is a mean per trade over the n trades, in basis "
            "points of price, not a total. The 2x figure is the 1x figure minus one more "
            "round-trip cost of record (%.2f bp), because cost is charged per trade, not once "
            "for the run. Excess is the same trade's net minus a direction-matched passive hold "
            "of that trade's own window, entry bar open to exit bar close, at the same cost: "
            "for a short the benchmark is also short, so a short that profits while the price "
            "falls does not carry a negative benchmark." % row["cost_bp"])


def control2_note(row):
    """Say why control 2 can or cannot move a number for this row; that fact is not a hint."""
    if row["entry_rule"] == "next bar open":
        return ("control 2 note: this row already enters at next bar open, so its market-entry "
                "replay is the same replay and the two figures are equal by construction, not "
                "by result. Stage 2 runs it on every row regardless.")
    return ("control 2 note: this row enters at `%s`, so the market-entry replay is a different "
            "replay, and the difference between the two excess figures is the fill term the "
            "entry order provides." % row["entry_rule"])


def prompt_for(row):
    """The one prompt every model gets for this row; a pure function of the replay figures."""
    n = row["base"]["n"]
    grid = row["grid"]
    if grid["applicable"]:
        grid_text = ("%d cells measured of the %d that are not the rule's own bracket, %d with "
                     "excess above zero, %d with net at 2x above zero, excess range %s to %s bp"
                     % (len(grid["cells"]), len(grid["cells"]) + grid["skipped"],
                        grid["excess_positive"], grid["net2x_positive"],
                        num(grid["excess_lo"]), num(grid["excess_hi"])))
        if grid["skipped"]:
            grid_text += ("; %d of the 24 scaled cells are omitted because the rule took too few "
                          "trades under that bracket to measure" % grid["skipped"])
    else:
        grid_text = "not reported for this row: %s" % grid["why"]
    lines = [
        "You are reviewing one trading rule that has already passed two mechanical controls. "
        "Judge only from the numbers printed here. Do not ask for data that is not listed and "
        "do not add outside facts.",
        "",
        "RULE",
        "asset class %s" % row["class"],
        "entry id %s" % row["entry_id"],
        "season %s, %s, side %s" % (row["season"], row["symbol"], row["side"]),
        "round-trip cost of record %.2f bp" % row["cost_bp"],
        "signal %s" % row["signal"],
        trigger_note(row),
        "entry rule %s, filled at the next bar's open" % row["entry_rule"],
        "one position at a time, so trades are at most the signal bars and hold until an exit "
        "fires",
        "exits %s" % row["exit_rule"],
        "time stop %d bars, so at most %d trades fit a 28-bar forward window"
        % (row["time_stop_bars"], 28 // row["time_stop_bars"]),
        "",
        "RESULT, measured by replaying this season's own 200 daily bars",
        "trades %d" % n,
        result_note(row),
        "mean net per trade at 1x cost %s bp, at 2x cost %s bp"
        % (num(row["base"]["net1x_bp"]), num(row["base"]["net2x_bp"])),
        "mean excess per trade over buy and hold %s bp" % num(row["base"]["excess_bp"]),
        "of those %d trades, %d closed at the take profit, %d at the stop, %d at the %d-bar "
        "time stop"
        % (n, row["base"]["exits"]["TP"], row["base"]["exits"]["SL"],
           row["base"]["exits"]["TIME"], row["time_stop_bars"]),
        "fire rate %0.3f of bars" % row["base"]["fire_rate"],
        "",
        "CONTROL 1 always on, same exits, signal replaced by RSI 14 above 0, which fires on "
        "0.930 of bars, so it is the passive comparator for this row's exits",
        "trades %d, mean excess per trade %s bp, fire rate %.3f"
        % (row["twin"]["n"], num(row["twin"]["excess_bp"]), row["twin"]["fire_rate"]),
        "",
        "CONTROL 2 market entry, entry rule replaced by next bar open, signal and exits "
        "unchanged",
        "mean excess per trade %s bp" % num(row["market"]["excess_bp"]),
        control2_note(row),
        "",
        "EXIT GRID, the same rule with take profit and stop each scaled by 0.5, 0.75, 1.0, 1.5 "
        "and 2.0 in turn, which makes 24 cells, and the rule's own bracket left out",
        grid_text,
        "",
        "Both controls already passed: the excess is above its always-on control's excess and "
        "the market-entry replay stays positive, so Stage 2 calls this row SURVIVES. You are "
        "not re-running anything; you are judging whether that reading of these numbers is "
        "coherent.",
        "",
        "Answer in exactly four numbered lines, at most two sentences each, with no preamble "
        "and no closing summary.",
    ]
    lines.extend(q.format(n=n) for q in FOUR_LINES)
    lines.extend(["", MARKER, ""])
    return "\n".join(lines)


def prompt_sha(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


VERDICT_LINE = re.compile(r"^\s*(?:4[).:\s]|VERDICT\b)", re.I)
WORD = re.compile(r"\b(%s)\b" % "|".join(VERDICT_WORDS))


def verdict_of(text):
    """(word, source) for one answer: the fourth line first, else the last mention."""
    lines = text.splitlines()
    for line in lines:
        if VERDICT_LINE.match(line):
            hits = WORD.findall(line.upper())
            if hits:
                # The word the verdict line opens with is the verdict; a later word in the same
                # line is prose ("... too drift-conditioned to promote").
                return hits[0], "verdict line"
    hits = WORD.findall(text.upper())
    if hits:
        return hits[-1], "last mention"
    return None, None


def load_answers(path=DEFAULT_ANSWERS):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def answers_by_class(answers):
    """class -> model -> answer, refusing a duplicate: one review per model per idea."""
    out, dupes = {}, []
    for a in answers["answers"]:
        per = out.setdefault(a["class"], {})
        if a["model"] in per:
            dupes.append((a["class"], a["model"]))
        per[a["model"]] = a
    return out, dupes


def iso(text):
    return dt.datetime.strptime(text.replace("Z", "+0000"), "%Y-%m-%dT%H:%M:%S%z")


# ---- rendering -------------------------------------------------------------


def quote(text, fence="````"):
    """A fenced block that cannot be closed early by the text it holds."""
    return "%s\n%s\n%s" % (fence, text.rstrip("\n"), fence)


def facts_table(row):
    lines = ["| replay | n | net 1x bp | net 2x bp | excess bp | fire rate | exits TP/SL/TIME |",
             "|---|---:|---:|---:|---:|---:|---|"]
    for name, got in (("as filed", row["base"]), ("always-on twin", row["twin"]),
                      ("market entry", row["market"])):
        lines.append("| %s | %d | %s | %s | %s | %.3f | %d/%d/%d |" % (
            name, got["n"], num(got["net1x_bp"]), num(got["net2x_bp"]), num(got["excess_bp"]),
            got["fire_rate"], got["exits"]["TP"], got["exits"]["SL"], got["exits"]["TIME"]))
    return lines


def provenance_table(rows, answers):
    """model -> the surfaces it answered from, the rows it covered, and its capture window."""
    per = {}
    for a in answers["answers"]:
        entry = per.setdefault(a["model"], {"surface": a["surface"], "url": a["url"],
                                            "classes": [], "times": [], "chars": []})
        entry["classes"].append(a["class"])
        entry["times"].append(a["captured_at"])
        entry["chars"].append(int(a["chars"]))
    lines = ["| model | surface | rows answered | capture window UTC | answer chars |",
             "|---|---|---:|---|---:|"]
    for model, _surface, _url in REVIEWERS:
        got = per.get(model)
        if got is None:
            lines.append("| %s | — | 0 | — | — |" % model)
            continue
        lo, hi = min(got["times"], key=iso), max(got["times"], key=iso)
        lines.append("| %s | `%s` | %d | %s .. %s | %d .. %d |" % (
            model, got["surface"], len(got["classes"]), lo, hi,
            min(got["chars"]), max(got["chars"])))
    return lines


def verdict_table(rows, per_class):
    head = "| class | entry_id | " + " | ".join(m for m, _s, _u in REVIEWERS) + " |"
    lines = [head, "|---|---|" + "|".join("---" for _ in REVIEWERS) + "|"]
    for row in rows:
        cells = []
        for model, _s, _u in REVIEWERS:
            a = per_class.get(row["class"], {}).get(model)
            word = verdict_of(a["text"])[0] if a else None
            cells.append(word or "—")
        lines.append("| %s | `%s` | %s |" % (row["class"], row["entry_id"], " | ".join(cells)))
    return lines


def tally(rows, per_class):
    """model -> word -> rows, plus the rows where every model agreed."""
    counts = {m: {w: [] for w in VERDICT_WORDS} for m, _s, _u in REVIEWERS}
    unanimous = []
    for row in rows:
        words = []
        for model, _s, _u in REVIEWERS:
            a = per_class.get(row["class"], {}).get(model)
            word = verdict_of(a["text"])[0] if a else None
            words.append(word)
            if word:
                counts[model][word].append(row["class"])
        if len(set(words)) == 1 and words and words[0]:
            unanimous.append((row["class"], words[0]))
    return counts, unanimous


def render(rows, answers):
    out = []
    add = out.append
    per_class, _dupes = answers_by_class(answers)
    counts, unanimous = tally(rows, per_class)

    add("# Arena Stage 3 — the six surviving rows, read by four independent models\n")
    add("Stage 3 of the strategy debate arena (card `tcf-27`, issue "
        "[#220](https://github.com/eltonaguiar/TradingCompetitionFrameworks/issues/220)) takes "
        "the rows Stage 2 called SURVIVES and puts each one in front of models that did not "
        "produce the numbers. Every figure below is printed from "
        "`scripts/arena_stage2_controls.build`, i.e. from a `harness.engine.replay` on the "
        "season's own 200 daily bars at `scoring.cost_for(asset_class)`; the answer blocks are "
        "`research/arena-stage3-answers.json` verbatim.\n")
    add("Generated by `scripts/arena_stage3_external.py`; never edit an answer or a figure by "
        "hand. `harness/tests/test_arena_stage3_external.py` re-derives the document, checks "
        "every answer was given this document's prompt (`prompt_sha256`), and fails on one "
        "altered digit, one missing model, or one answer recorded twice. Units: every price "
        "figure is in basis points.\n")

    add("## The rule this stage is bound by, written before the first answer\n")
    add("> " + ADVISORY + "\n")
    add("Read that literally. A model can veto a row's *mechanism* — say the signal does not "
        "describe what the rule fires on, or that the excess is exit geometry rather than "
        "timing — and that veto is carried into Stage 4 as a claim to answer. A model cannot "
        "turn SURVIVES into LOST_TO_CONTROL or ENTRY_GEOMETRY: those two words are decided by "
        "the controls' measured excess, and a review cannot outvote a replay. Likewise a model "
        "that likes a row does not promote it; Stage 4 decides entry / variation / replacement "
        "/ drop and files it as a PR series.\n")

    add("## What the models were given, and what they were not\n")
    add("- **Given**: the rule as filed (`signal`, `entry_rule`, `exit_rule`, time stop, the "
        "season and symbol, the class cost of record), the three Stage 2 replays (`n`, net at "
        "1x, net at 2x, excess, fire rate, TP/SL/TIME), the exit grid's measured-cell counts, "
        "how many scaled cells were dropped for too few trades, and its excess range, the "
        "arithmetic of the forward window (`28 / time_stop_bars`), and, in the same words the "
        "document prints them, what the engine's excess is measured against, that every figure "
        "is a mean per trade, and why the market-entry control is the same replay on a row that "
        "already enters at the next bar open.")
    add("- **Not given**: the entry file's path, the season's bars, the other seven rows, the "
        "Stage 1 critiques, or any statement of what the arena hopes to conclude. Each of the "
        "six prompts is one idea and nothing else, so an answer cannot be a comparison.")
    add("- **Identical across models**: `prompt_for(row)` is a pure function of the replay "
        "figures, and the `prompt_sha256` recorded with each answer is checked against it. "
        "One idea, one prompt, four models.")
    add("- **Layout**: four numbered lines, the fourth exactly one word from PROMOTE, REFRAME "
        "or REJECT. A model that ignores the layout is still recorded; the word is then taken "
        "from its last mention of the three, and the answer block says which line the word came "
        "from.\n")
    add("Transport, so a reader can judge how live this is: BrowserOS neo (`browseros-neo` "
        "`0.0.104`) on the Windows host, reached through the SSH tunnel to its loopback MCP "
        "port; each answer came from a fresh tab on the model's own signed-in surface, and the "
        "page it came from is recorded beside it. Answers are the page's own text: a reasoning "
        "block the page rendered is kept where it rendered it, and the site's chrome "
        "(send-state labels, model badges, follow-up buttons, the composer's own draft) is cut "
        "from both ends of what the page holds. Three of the four surfaces echo the whole prompt "
        "above the reply, so on those the reply starts after the prompt's closing marker; on the "
        "fourth the reply sits outside the body's text flow, so the block that carries the "
        "answer is taken whole.\n")

    add("## This round, against the round already on main\n")
    add("`origin/main` carries `research/2026-12-25-arena-stage3-external-review.md` (PR #237), "
        "which put 6 of the same 8 carried rows to two models - `chat.deepseek.com` and "
        "`chat.qwen.ai` - as one sealed question: what single observation would make you stop "
        "believing this rule. Two falsifier families came back and nothing else, and MEMECOIN "
        "and FUTURES were never prompted. That round asks what would falsify a row; this one "
        "asks what a model makes of a row it did not produce, with the three replays and the "
        "exit grid in front of it, and takes one of three words back. Same season bars and "
        "class costs, a different question, two more models: 24 answers over 6 classes here "
        "against 14 captures over the same 6 there.\n")
    add("The two rounds are not comparable and neither supersedes the other, which is why both "
        "are on the tree. Their capture windows do not overlap - the merged round's last "
        "capture is 13:46Z and this round's first is 14:50Z - and this round was run without "
        "sight of it, so no answer here was shaped by a reading the other round recorded. Where "
        "they meet is downstream: Stage 4 answers both, the falsifiers as measurements and these "
        "readings as claims.\n")

    add("## Provenance\n")
    out.extend(provenance_table(rows, answers))
    add("")
    add("%d answers for %d ideas and %d models: %d expected."
        % (len(answers["answers"]), len(rows), len(REVIEWERS),
           len(rows) * len(REVIEWERS)))
    add("")

    add("## Verdicts as the models wrote them\n")
    out.extend(verdict_table(rows, per_class))
    add("")
    add("`—` would be a model that gave no word from the three; the test fails on it rather "
        "than printing it, so a full table is the expected state. The words are the models' "
        "own; they are inputs to Stage 4, not verdicts of this arena.\n")

    for row in rows:
        cls = row["class"]
        add("## %s — `%s`\n" % (cls, row["entry_id"]))
        add("`%s` · season `%s` · %s %s · cost of record %.2f bp · signal `%s` · entry `%s` · "
            "exits `%s` · Stage 2 verdict **%s**"
            % (row["path"], row["season"], row["symbol"], row["side"], row["cost_bp"],
               row["signal"], row["entry_rule"], row["exit_rule"],
               ", ".join(row["verdicts"]) or "—"))
        add("")
        out.extend(facts_table(row))
        add("")
        add("### The prompt, identical for every model\n")
        add(quote(prompt_for(row)))
        add("")
        for model, surface, _url in REVIEWERS:
            a = per_class.get(cls, {}).get(model)
            if a is None:
                add("### %s — not answered\n" % model)
                add("")
                continue
            word, source = verdict_of(a["text"])
            add("### %s — `%s`, page %s, captured %s, %d chars, verdict **%s** (%s)"
                % (model, surface, a.get("page", "—"), a["captured_at"], len(a["text"]),
                   word or "—", source or "no verdict word"))
            add("")
            add(quote(a["text"].rstrip("\n")))
            add("")

    add("## Where the models split\n")
    add("| model | PROMOTE | REFRAME | REJECT |")
    add("|---|---:|---:|---:|")
    for model, _s, _u in REVIEWERS:
        add("| %s | %d | %d | %d |" % (model, len(counts[model]["PROMOTE"]),
                                       len(counts[model]["REFRAME"]),
                                       len(counts[model]["REJECT"])))
    add("")
    if unanimous:
        add("Unanimous rows: %s."
            % ", ".join("`%s` %s" % (cls, word) for cls, word in unanimous))
    else:
        add("No row drew the same word from all %d models." % len(REVIEWERS))
    add("")
    reject_all = [r["class"] for r in rows
                  if all(len(counts[m]["REJECT"]) and r["class"] in counts[m]["REJECT"]
                         for m, _s, _u in REVIEWERS)]
    add("Rows every model rejected on this prompt: %s."
        % (", ".join("`%s`" % c for c in reject_all) if reject_all else "none"))
    add("")
    add("A rejection here is a claim that the printed numbers do not show what Stage 2 says "
        "they show — not a measure. Both readings travel to Stage 4, where the replay decides "
        "and the disagreement is recorded either way.\n")

    add("## What Stage 3 does not decide\n")
    add("- It does not re-run a replay, and it cannot change one: the SURVIVES word is the "
        "controls' excess, measured, and a review is a reading of it.")
    add("- It does not rank the six rows against each other: each prompt held one row and no "
        "comparison, so no answer here is evidence about relative merit.")
    add("- It does not file anything. Stage 4 writes one decision sentence per idea — entry, "
        "variation, replacement or drop, with the reason — and lands each entry as a PR.\n")
    return "\n".join(out)


# ---- verification ----------------------------------------------------------


def verify(doc=DEFAULT_DOC, answers_path=DEFAULT_ANSWERS, root=ROOT):
    """Re-derive the document: `{"problems": [...], "rows": n, ...}`, empty problems = holds."""
    problems = []
    with open(doc, encoding="utf-8") as fh:
        text = fh.read()
    outside = sorted(set(re.findall(r"/tmp/[A-Za-z0-9_./-]+", text)))
    if outside:
        problems.append("the document cites %d path(s) outside the repo, e.g. %s - a scratch "
                        "path is not reproducible" % (len(outside), outside[0]))
    answers = load_answers(answers_path)
    if answers.get("schema") != SCHEMA:
        problems.append("answers schema %r, this script writes %d"
                        % (answers.get("schema"), SCHEMA))
    for a in answers["answers"]:
        if "/tmp/" in a["text"]:
            problems.append("%s/%s: the recorded answer cites a scratch path"
                            % (a.get("class"), a.get("model")))

    rows = survivors(stage2.build(root))
    per_class, dupes = answers_by_class(answers)
    for cls, model in dupes:
        problems.append("%s/%s: two answers from one model, so one idea has two readings from "
                        "it" % (cls, model))

    models = [m for m, _s, _u in REVIEWERS]
    for name, surface, url in REVIEWERS:
        hits = [a for a in answers["answers"] if a["model"] == name]
        if not hits:
            problems.append("model %s answered nothing" % name)
        for a in hits:
            if a["surface"] != surface or a["url"] != url:
                problems.append("%s/%s: recorded surface %r at %r, this script's reviewer is "
                                "%r at %r" % (a.get("class"), name, a["surface"], a["url"],
                                              surface, url))
    stray = sorted({a["model"] for a in answers["answers"]} - set(models))
    if stray:
        problems.append("answers from model(s) %s that no reviewer row covers - a review that "
                        "is not in the provenance table cannot be read" % stray)

    for row in rows:
        cls = row["class"]
        want = prompt_for(row)
        sha = prompt_sha(want)
        for model in models:
            a = per_class.get(cls, {}).get(model)
            if a is None:
                problems.append("%s: %s gave no answer, so the row has %d of %d readings"
                                % (cls, model, len(per_class.get(cls, {})), len(models)))
                continue
            if a["entry_id"] != row["entry_id"]:
                problems.append("%s/%s: answer is about `%s`, the carried row is `%s`"
                                % (cls, model, a["entry_id"], row["entry_id"]))
            if a.get("prompt_sha256") != sha:
                problems.append("%s/%s: the recorded prompt hash is not this document's prompt "
                                "- the answer was written to different text" % (cls, model))
            if len(a["text"]) < MIN_ANSWER_CHARS:
                problems.append("%s/%s: %d chars, under the %d this stage accepts"
                                % (cls, model, len(a["text"]), MIN_ANSWER_CHARS))
            if want[:80] in a["text"]:
                problems.append("%s/%s: the recorded answer repeats the prompt's opening, so it "
                                "is an echo and not a reply" % (cls, model))
            word, _source = verdict_of(a["text"])
            if word is None:
                problems.append("%s/%s: no word from %s anywhere in the answer"
                                % (cls, model, list(VERDICT_WORDS)))
            try:
                iso(a["captured_at"])
            except (KeyError, TypeError, ValueError):
                problems.append("%s/%s: captured_at %r is not an ISO 8601 timestamp"
                                % (cls, model, a.get("captured_at")))

        block = section_of(text, cls)
        if block is None:
            problems.append("%s: no section, so the row is silently missing from the document"
                            % cls)
            continue
        problems.extend(table_problems(row, block))
        if want.strip() not in block:
            problems.append("%s: the prompt printed in the document is not the one this script "
                            "generates for the row's figures" % cls)
        for model in models:
            a = per_class.get(cls, {}).get(model)
            if a is None:
                continue
            if a["text"].strip() not in block:
                problems.append("%s/%s: the answer block in the document is not the recorded "
                                "text verbatim" % (cls, model))
            word, _source = verdict_of(a["text"])
            head = re.search(r"^### %s — .*?verdict \*\*([A-Z]+|—)\*\*" % re.escape(model),
                             block, re.M)
            if head is None:
                problems.append("%s/%s: no heading carrying this model's verdict word" % (cls, model))
            elif head.group(1) != (word or "—"):
                problems.append("%s/%s: the heading says %s, the answer's own word is %s"
                                % (cls, model, head.group(1), word or "—"))

    summary = parse_verdict_table(text)
    for row in rows:
        cells = summary.get(row["class"])
        if cells is None:
            problems.append("%s: no row in the verdict table" % row["class"])
            continue
        for model in models:
            a = per_class.get(row["class"], {}).get(model)
            word = verdict_of(a["text"])[0] if a else None
            if cells.get(model) != (word or "—"):
                problems.append("%s/%s: the verdict table says %s, the answer says %s"
                                % (row["class"], model, cells.get(model), word or "—"))
    return {"problems": problems, "rows": len(rows), "answers": len(answers["answers"]),
            "models": len(models)}


def table_problems(row, block):
    """Every digit of the replay table, against the replay that produced it."""
    want = {"as filed": row["base"], "always-on twin": row["twin"], "market entry": row["market"]}
    out, seen = [], set()
    for line in block.split("\n"):
        cells = [c.strip() for c in line.strip().strip("|").split("|")] if line.startswith("|") else []
        if len(cells) != 7 or cells[0] not in want:
            continue
        seen.add(cells[0])
        got = want[cells[0]]
        exits = "/".join(str(got["exits"][k]) for k in ("TP", "SL", "TIME"))
        expected = [str(got["n"]), num(got["net1x_bp"]), num(got["net2x_bp"]),
                    num(got["excess_bp"]), "%.3f" % got["fire_rate"], exits]
        for column, want_cell in zip(cells[1:], expected):
            if column != want_cell:
                out.append("%s: the %s replay prints %s where the replay gives %s"
                           % (row["class"], cells[0], column, want_cell))
    missing = sorted(set(want) - seen)
    if missing:
        out.append("%s: no %s replay row in the section" % (row["class"], missing[0]))
    return out


def section_of(text, cls):
    m = re.search(r"^## %s — `[^`]+`\n(.*?)(?=^## |\Z)" % re.escape(cls), text, re.M | re.S)
    return m.group(1) if m else None


def parse_verdict_table(text):
    """class -> model -> word, from the `## Verdicts as the models wrote them` table."""
    m = re.search(r"^## Verdicts as the models wrote them\n(.*?)(?=^## )", text, re.M | re.S)
    if not m:
        return {}
    models = [x for x, _s, _u in REVIEWERS]
    out = {}
    for line in m.group(1).split("\n"):
        if not line.startswith("|"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) != len(models) + 2 or cells[0] in ("class", "---"):
            continue
        out[cells[0]] = dict(zip(models, cells[2:]))
    return out


def parse_filed_row(text):
    """The `as filed` replay row of the first section, as a list of its cells, minus the label."""
    m = re.search(r"^\| as filed \|(.+)$", text, re.M)
    return [c.strip() for c in m.group(1).strip().strip("|").split("|")] if m else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=None, help="write the document here")
    ap.add_argument("--answers", default=DEFAULT_ANSWERS)
    ap.add_argument("--emit-prompts", default=None,
                    help="write one <CLASS>.txt prompt per surviving row into this directory")
    ap.add_argument("--check", action="store_true", help="re-derive the committed document")
    args = ap.parse_args()

    rows = survivors(stage2.build())
    if args.emit_prompts:
        os.makedirs(args.emit_prompts, exist_ok=True)
        for row in rows:
            path = os.path.join(args.emit_prompts, "%s.txt" % row["class"])
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(prompt_for(row))
            print("%s %s %s" % (row["class"], row["entry_id"],
                                prompt_sha(prompt_for(row))[:16]))
        print("wrote %d prompts to %s" % (len(rows), args.emit_prompts))
        return 0
    if args.check:
        report = verify(args.out or DEFAULT_DOC, args.answers)
        for problem in report["problems"]:
            print("PROBLEM " + problem)
        print("%d rows, %d answers, %d models, %d problems"
              % (report["rows"], report["answers"], report["models"],
                 len(report["problems"])))
        return 1 if report["problems"] else 0
    md = render(rows, load_answers(args.answers))
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(md + "\n")
        print("wrote %s (%d rows, %d bytes)" % (args.out, len(rows), len(md) + 1))
    else:
        print(md)
    return 0


if __name__ == "__main__":
    sys.exit(main())
