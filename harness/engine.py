"""TCF-1 entry validator and rule replay engine.

Validates a submission JSON against the entry schema, then replays its rule on a
frozen bar snapshot. Deterministic: same entry + same bars = same result.

Paper only. No network, no order execution.
"""
from __future__ import annotations

import calendar
import datetime
import hashlib
import json
from collections.abc import Mapping

from . import indicators, power

ASSET_CLASSES = {"CRYPTO", "MEMECOIN", "EQUITY", "ETF", "FOREX", "FUTURES",
                 "COMMODITY", "BOND", "PENNY_STOCK", "MUTUAL_FUND", "OPTIONS"}

# Class of record for the OMS-1 universe (seasons/OMS-1/README.md) and the XM-1
# multi-asset universe (seasons/XM-1/README.md): majors pay the CRYPTO cost, meme
# tokens the MEMECOIN cost, and each non-crypto symbol the measured cost of its
# own class. Extended, never guessed, per season.
SYMBOL_CLASS = {
    "BTCUSDT": "CRYPTO", "ETHUSDT": "CRYPTO", "SOLUSDT": "CRYPTO",
    "DOGEUSDT": "MEMECOIN", "SHIBUSDT": "MEMECOIN", "PEPEUSDT": "MEMECOIN",
    "WIFUSDT": "MEMECOIN", "BONKUSDT": "MEMECOIN",
    # XM-1: tickers are stored without the Yahoo Finance suffix (=X, =F)
    "AAPL": "EQUITY", "MSFT": "EQUITY", "NVDA": "EQUITY",
    "SPY": "ETF", "QQQ": "ETF", "GLD": "ETF",
    "EURUSD": "FOREX", "GBPUSD": "FOREX", "USDJPY": "FOREX",
    "GC=F": "COMMODITY", "CL=F": "COMMODITY",
    "TLT": "BOND", "IEF": "BOND",
    # FUT-1: continuous front-month contracts, stored without the Yahoo '=F' suffix
    "ES_FUT": "FUTURES", "CL_FUT": "FUTURES", "GC_FUT": "FUTURES",
    "HG_FUT": "FUTURES", "ZW_FUT": "FUTURES", "ZB_FUT": "FUTURES",
    "EURUSD_FUT": "FUTURES", "JPYUSD_FUT": "FUTURES",
}

# Signal types that read a price level across bars. On an unadjusted continuous
# contract a roll day prints a fake overnight jump, and these are the signals
# that can fire on one (see seasons/FUT-1/README.md). A `gap` and a
# `gap_reclaim` read the bar's open against the prior bar's close, so a roll gap
# can make them fire too.
ROLL_SENSITIVE_SIGNALS = ("breakout", "failed_breakout", "cross", "gap", "gap_reclaim",
                            "path_efficiency", "range_position")

# --------------------------------------------------------------- gap signals
# The overnight-gap signal type reads the discontinuity at the bar's open:
#
#   {"type": "gap", "op": "<", "value": -0.01, "reference": "prev_close"}
#
#   op        - one of <, <=, >, >=
#   value     - a number, the threshold on the gap ratio (decimal: -0.01 = -1%)
#   reference - one of prev_close, prev_high, prev_low (default prev_close)
#
# At bar i (i >= 1): gap = (open_i - reference) / abs(reference), where reference
# is the named field of bar i-1. The signal fires when the comparison holds.
# Bar 0 has no prior bar and never fires; a non-positive reference or a missing
# open never fires. It is causal: both prices are printed before bar i's close,
# and the fill is at bar i+1 open like every other type.
#
# It exists because no existing type reads the discontinuity between bars: an
# `indicator` compares RSI/SMA/EMA/ATR, a `breakout` compares the close to prior
# extremes, a `cross` compares two averages, a `candlestick` is a categorical
# pattern print, `event` reads the calendar, `bar_strength` reads the bar's own
# close location, and `streak` composes one of those. The mechanism is the
# overnight repricing between the prior session's close and the next session's
# open (the open print of a new session, a gap over a closed market).
#
# Like `indicator`, `carry`, `event` and `bar_strength`, `gap` is side-blind:
# the gap is a property of the bar, not of a direction, so `side` picks the trade
# direction only and the engine reports that through WARN_DIRECTION_PREFIX.
GAP_OPS = ("<", "<=", ">", ">=")
GAP_REFERENCES = ("prev_close", "prev_high", "prev_low")

# ------------------------------------------------------- gap-reclaim signals
# The gap-reclaim signal type reads a gap that the SAME session closed back
# across the prior close:
#
#   {"type": "gap_reclaim", "direction": "down", "min_gap": 0.005}
#   {"type": "gap_reclaim", "direction": "up", "min_gap": 0.005}
#
#   direction - "down": the bar opened at least min_gap BELOW the prior close
#               (open <= prev_close * (1 - min_gap)) and closed at or above it
#               (close >= prev_close)
#               "up":   the bar opened at least min_gap ABOVE the prior close
#               (open >= prev_close * (1 + min_gap)) and closed at or below it
#               (close <= prev_close)
#   min_gap   - a number in (0, 1): the minimum size of the initial gap as a
#               decimal fraction of the prior close
#
# It exists because `gap` only reads the open against the prior bar: it cannot
# express "the gap was reclaimed by the close". A `gap_reclaim` needs the bar's
# own close as well as its open, so it selects a different population (gaps that
# reversed within the session) rather than re-cutting the gap family.
#
# At bar i (i >= 1). Bar 0 has no prior bar and never fires; a non-positive
# prior close or a missing open/close never fires. Causal: all three prices are
# printed at bar i's close, and the fill is at bar i+1 open like every other
# type. Side-blind: the direction lives in the signal, `side` picks the trade
# direction only, and the engine reports WARN_DIRECTION_PREFIX as for `gap`.
GAP_RECLAIM_DIRECTIONS = ("down", "up")

# ------------------------------------------------ funding-acceleration signals
# The funding-acceleration signal type reads the CHANGE in the funding rate
# between consecutive bars rather than its level:
#
#   {"type": "funding_acceleration", "op": ">", "value": 0.05}
#
#   op    - one of <, <=, >, >=
#   value - a number, the threshold on the change in funding_8h_bps
#           (funding_8h_bps_t - funding_8h_bps_{t-1}, in bps; a decimal)
#
# It exists because `carry` compares the funding LEVEL to a threshold on one bar
# and cannot express a jump: late leveraged entrants being pushed into a
# position by a funding spike move the rate from t-1 to t. Both values are
# printed before bar t's close, so it is causal; fill at bar t+1 open like every
# other type. Missing funding on either bar never fires. Side-blind like `carry`.
FUNDING_ACCEL_OPS = ("<", "<=", ">", ">=")


def roll_sensitive(signal):
    """True for a signal whose trigger reads a price across bars.

    A ``streak`` inherits it from its inner condition: a streak of breakouts or of
    moving-average crosses reads prices across bars exactly as the bare type does,
    so the roll-span notice applies to it for the same reason.
    """
    if not isinstance(signal, Mapping):
        return False
    if signal.get("type") == "streak":
        return roll_sensitive(signal.get("condition"))
    return signal.get("type") in ROLL_SENSITIVE_SIGNALS

# --------------------------------------------------------------- event signals
# The dated-calendar signal type. Every other type in the vocabulary reads a
# price or a funding print and compares it to a threshold; none of them can say
# "the last session of the quarter" or "the third Friday", because a calendar
# condition is not a number on a bar. A rule whose payer is a dated event (window
# dressing at a quarter end, a roll, an expiry) had no way to be written down,
# so the whole family was untestable rather than unprofitable.
#
# The closed set of events, each computable from the bar's OWN `ts`:
#
#   third_friday  - the third Friday of the month (option and quarterly expiry)
#   last_friday   - the last Friday of the month (monthly expiry, WMR fix week)
#   month_end     - the last calendar session of the month
#   month_start   - the first calendar session of the month
#   quarter_end   - the last calendar session of a March/June/September/December
#
# The qualifier set, each a condition on the SAME bar and each computed only
# from data available at that bar's close:
#
#   volume_ratio  - the bar's own volume divided by the MEDIAN volume of the
#                   trailing `volume_window` bars, which EXCLUDES this bar. The
#                   signal fires when that ratio is >= `volume_ratio`. The
#                   threshold is therefore known before the bar prints and
#                   cannot read its own volume into the comparison.
#   range_ratio   - the bar's own (high - low) divided by the MEDIAN true range
#                   of the trailing `range_window` bars, which EXCLUDES this
#                   bar. The signal fires when that ratio is <= `range_ratio`,
#                   i.e. a compressed session.
#
# No AND/OR: one event plus one optional qualifier, exactly one signal per
# entry. A rule that needs two qualifiers files two rules.
EVENT_KINDS = ("third_friday", "last_friday", "month_end", "month_start",
               "quarter_end")
EVENT_QUALIFIERS = ("volume_ratio", "range_ratio")

# --------------------------------------------------------------- streak signals
# The streak signal type detects N consecutive bars where a condition holds.
# It exists because every other type in the vocabulary reads ONE bar: an
# `indicator` compares a single value, an `event` tests a single date, a
# `cross` needs only the last two bars. None of them can say "the funding rate
# has been positive for three straight sessions" or "this repricing has
# persisted" -- the mechanism that lives in the SEQUENCE rather than in one
# bar. Without this type such a mechanism could not be written down at all, so
# the family was unreachable rather than dead.
#
# A streak is CLOSED and contains exactly ONE inner signal:
#
#   {"type": "streak",
#    "condition": {"type": "indicator", "name": "RSI", "op": "<",
#                  "value": 30, "window": 14},
#    "bars": 3,
#    "direction": "either"}
#
#   condition  - a CLOSED, existing signal expression (indicator / breakout /
#                cross / carry / candlestick / event), validated by the
#                existing validators. No new primitive is smuggled in here.
#   bars       - int >= 2. The number of CONSECUTIVE bars the streak covers,
#                ending at the signal bar. Bar i itself is part of the streak;
#                the entry is at bar i+1 open as for every other type.
#   direction  - one of:
#       either  the condition holds (fires) on all `bars` consecutive sessions
#       same    the condition's boolean result is the SAME on all `bars`
#               sessions (all firing, or all not firing -- a same-state run)
#       flip    the run ENDS on this bar: it held for `bars`-1 sessions and
#               then stopped. The condition must be true for the `bars`-1
#               older bars and false on the newest -- the "fade the streak"
#               side.
#
# The streak is causal: bars <= i only. It is NOT a second condition ANDed
# with the first (that would be two signals in one entry), and it permits no
# AND/OR -- exactly one inner condition, exactly one signal per entry.
#
# Like `indicator`, `carry` and `event`, a streak whose inner condition is
# side-blind fires on the same bars whichever side is declared, so `side` only
# picks the trade direction; that is reported through the same
# WARN_DIRECTION_PREFIX notice, with no second warning vocabulary.
STREAK_DIRECTIONS = ("either", "same", "flip")

# ------------------------------------------------------- bar-strength signals
# The Internal Bar Strength (IBS) signal type reads WHERE a bar closed inside
# its own range:
#
#   {"type": "bar_strength", "op": "<", "value": 0.25}
#
#   op    - one of <, <=, >, >=
#   value - a number in [0, 1], the threshold on the close location value
#
# At bar i: ibs = (close - low) / (high - low), a number in [0, 1]. The signal
# fires when the comparison holds. A bar with no range (high == low) has no
# defined close location and does not fire -- it is neither weak nor strong.
#
# It exists because no existing type reads a bar's own high/low geometry as a
# continuous number: an `indicator` compares RSI/SMA/EMA/ATR, a `breakout`
# compares the close to prior extremes, a `candlestick` is a categorical pattern
# print with no threshold, and `event` reads the calendar plus volume/range
# ratios. The mechanism lives in the intraday close position: a long liquidation
# or programmatic sell leaves the close pinned at the low (a tiny IBS), and a
# short squeeze leaves it pinned at the high.
#
# The location is a property of the bar, not of a direction, so `bar_strength`
# is side-blind exactly like `indicator`, `carry` and `event`: `side` picks the
# trade direction only, and the engine reports that through the same
# WARN_DIRECTION_PREFIX notice. It is causal: bar i's own high/low/close are
# known at bar i's close; the fill is at bar i+1 open like every other type.
BAR_STRENGTH_OPS = ("<", "<=", ">", ">=")
BAR_STRENGTH_RANGE = (0.0, 1.0)

# ------------------------------------------------------- relative-volume signals
# The relative-volume signal type reads the bar's own volume against the trailing
# volume already printed before it:
#
#   {"type": "relative_volume", "op": ">", "value": 2.0, "window": 20}
#
#   op     - one of <, <=, >, >=
#   value  - a number > 0: the threshold on the ratio
#   window - int >= 2 (default 20): number of TRAILING bars in the median
#
# At bar i (i >= window): ratio = volume_i / MEDIAN(the last `window` bars with
# volume > 0 before bar i). The median excludes bar i (and zero-volume padded
# rows), so the threshold is known before the bar prints; a missing/zero volume
# on bar i, fewer than `window` positive-volume bars before it, or a median <= 0
# never fires. The ratio is a positive number, so op "<" with value <= 1 is a
# volume DROUGHT and op ">" with value >= 1 is a volume SPIKE. It exists because
# no signal type reads relative volume at all: volume appears only as an
# optional qualifier of `event` (which also needs a calendar date), and every
# price indicator reads price.
#
# The ratio is a property of the bar, not of a direction, so `relative_volume`
# is side-blind exactly like `indicator`, `carry` and `bar_strength`. It is
# causal: bar i's volume and the trailing median are known at bar i's close;
# fill at bar i+1 open like every other type.
RELATIVE_VOLUME_OPS = ("<", "<=", ">", ">=")
RELATIVE_VOLUME_DEFAULT_WINDOW = 20

# ------------------------------------------------------- failed-breakout signals
# The failed-breakout signal type reads a sweep beyond the prior range that the
# SAME bar's close gave back (the "turtle soup" / liquidity sweep reclaim):
#
#   {"type": "failed_breakout", "lookback": 20, "buffer_atr": 0.0}
#
#   lookback   - int >= 2: the number of prior bars whose extreme the bar must exceed
#   buffer_atr - a number >= 0 (default 0): extra distance in ATR(14) beyond that extreme
#
# At bar i (i >= lookback):
#   SHORT (failed breakout / bull trap): high_i > max(high of bars i-lookback..i-1) +
#       buffer_atr * ATR(14)_i  AND  close_i < max(high of bars i-lookback..i-1)
#   LONG  (failed breakdown / bear trap): low_i < min(low of bars i-lookback..i-1) -
#       buffer_atr * ATR(14)_i  AND  close_i > min(low of bars i-lookback..i-1)
# `side` selects the direction exactly like `breakout`: LONG trades the failed
# breakdown, SHORT the failed breakout. Unlike `breakout` (which reads the close
# beyond the range and continues), this type reads the bar's HIGH/LOW beyond the
# range and its CLOSE back inside it -- the opposite population.
# It exists because no existing type reads the bar's own extreme against the prior
# range at all. It is causal (bar i's high/low/close and ATR(14) are known at bar
# i's close; fill at bar i+1 open) and roll-sensitive like `breakout`.

# ----------------------------------------------------- path-efficiency signals
# The path-efficiency signal type reads how much of a window's total movement
# survived as net displacement, and in which direction (signed Kaufman
# Efficiency Ratio):
#
#   {"type": "path_efficiency", "op": ">=", "value": 0.6, "window": 20}
#
#   op     - one of <, <=, >, >=
#   value  - a number in [-1, 1]: the threshold on the signed ratio
#   window - int >= 2 (default 20): number of close-to-close intervals
#
# At bar i (i >= window):
#   net   = close_i - close_{i-window}
#   path  = sum(|close_k - close_{k-1}|) for k = i-window+1..i
#   ratio = net / path, in [-1, 1]; a zero path (all closes identical) has no
# ratio and the signal never fires there. +1 is a clean one-way up move, -1 a
# clean one-way down move, 0 a round trip that ended where it started. It
# exists because no existing type reads an accumulated path length at all:
# `breakout` and `failed_breakout` compare one close against prior extremes,
# `cross` compares two averages, `bar_strength` reads one bar's own range, and
# `relative_volume` reads volume. The ratio is a property of the close path,
# not of a direction, so it is side-blind like `indicator`: `side` picks the
# trade direction. Causal (closes up to bar i are printed at bar i's close;
# fill at bar i+1 open).
PATH_EFFICIENCY_OPS = ("<", "<=", ">", ">=")
PATH_EFFICIENCY_DEFAULT_WINDOW = 20
PATH_EFFICIENCY_RANGE = (-1.0, 1.0)

# ------------------------------------------------------ range-position signals
# The range-position signal type reads where the close sits inside the recent
# high/low envelope (a stochastic %K-like position):
#
#   {"type": "range_position", "op": "<", "value": 0.2, "window": 20}
#
#   op     - one of <, <=, >, >=
#   value  - a number in [0, 1]: the threshold on the position
#   window - int >= 2 (default 20): number of bars in the envelope
#
# At bar i (i >= window - 1):
#   hi  = max(high_k) for k = i-window+1..i
#   lo  = min(low_k)  for k = i-window+1..i
#   pos = (close_i - lo) / (hi - lo), in [0, 1]; a flat window (hi == lo) has
# no range and the signal never fires there. 1 is a close at the window's high,
# 0 at its low. It exists because `bar_strength` reads one bar's own range: no
# existing type compares the close to an envelope built from several bars. The
# position is a property of the bar, not of a direction, so it is side-blind
# like `indicator`: `side` picks the trade direction. Roll-sensitive like
# `breakout` (the envelope spans several bars' highs and lows). Causal (bars up
# to i are known at bar i's close; fill at bar i+1 open).
# ------------------------------------------------------- close-slope signals
# The close-slope signal type reads the normalized slope of a least-squares line
# through the last `window` closes, in ATR(14) units per bar:
#
#   {"type": "close_slope", "op": ">", "value": 0.25, "window": 20}
#
#   op     - one of <, <=, >, >=
#   value  - a number: the threshold on the slope in ATR(14) per bar
#   window - int >= 2 (default 20): number of closes in the fit
#
# At bar i (i >= window - 1):
#   k   = 0..window-1 over closes close_{i-window+1}..close_i
#   b   = sum((k - mean_k) * (close - mean_close)) / sum((k - mean_k)^2)
#   v   = b / ATR14_i
# It exists because `cross` and `indicator` SMA/EMA compare LEVELS (an average
# to another average or to a constant); none of them reads the fitted TREND of
# the closes, and a level comparison can fire on a flat average while the
# closes are still falling. The slope is a property of the path, not of a
# direction, so it is side-blind like `indicator`: `side` picks the trade
# direction. A roll day's jump does distort the fit. Causal (closes up to bar i
# are printed at bar i's close; fill at bar i+1 open). A missing close or a
# non-positive ATR never fires.
CLOSE_SLOPE_OPS = ("<", "<=", ">", ">=")
CLOSE_SLOPE_DEFAULT_WINDOW = 20

RANGE_POSITION_OPS = ("<", "<=", ">", ">=")
RANGE_POSITION_DEFAULT_WINDOW = 20
RANGE_POSITION_RANGE = (0.0, 1.0)

# Prefix of the roll notice validate_entry appends. It is not an error: an entry
# that carries it is still valid, and callers that must tell the two apart
# filter on this prefix.
WARN_PREFIX = "WARN roll:"

# Prefix of the direction notice. `indicator` and `carry` signals read a number
# and compare it to a threshold, so `side` cannot gate firing: the same bars
# fire for LONG and SHORT, and `side` only chooses which way the trade goes.
# Two things follow, and both are reported rather than rewritten -- the replay
# is untouched and the entry stays accepted. (1) For every such rule, `side` is
# inert, so the rule's name cannot be trusted to describe the mechanism it
# actually trades. (2) A rule whose name claims a `fade` while its op/side pair
# resolves to the continuation is misnamed outright: shortening an oversold
# print trades that print in the direction it points.
WARN_DIRECTION_PREFIX = "WARN direction:"

# Every diagnostic gate owns its own prefix so a caller can log, count or filter
# a single gate without parsing the prose. They are notices, never errors: an
# entry that carries one still validates and still replays byte-identically.
COVERAGE_WARN_PREFIX = "WARN coverage:"
UNTRUSTED_WARN_PREFIX = "WARN untrusted:"
ROLL_SPAN_WARN_PREFIX = "WARN roll-span:"

WARN_PREFIXES = (WARN_PREFIX, WARN_DIRECTION_PREFIX, COVERAGE_WARN_PREFIX,
                 UNTRUSTED_WARN_PREFIX, ROLL_SPAN_WARN_PREFIX)


def is_warning(item):
    """True for an intake notice (roll, direction, coverage, untrusted, roll-span),
    False for an error string."""
    return item.startswith(WARN_PREFIXES)


def errors(entry, **kwargs):
    """The findings that make an entry invalid: ``validate_entry`` minus the notices.

    The one call for "does this entry pass intake": notices are reports about a
    valid entry, so comparing ``validate_entry(...)`` to ``[]`` rejects every
    `indicator`/`carry` rule on a notice it was always meant to carry.
    """
    return [x for x in validate_entry(entry, **kwargs) if not is_warning(x)]


# Gate thresholds (see the gate functions for why each sits where it does).
#
# 40% is the point at which a rule stops describing a signal and starts
# describing exposure: the measured FUTURES defect is nine bullish patterns at
# min_count 1, which fire on 41.5% of bars, and an always-long control with the
# same exits already earns 14.7 of their 24.4 bp. Nothing between a 40% and a
# 50% trigger is a defensible line, so 40% is used for both the intake notice and
# the replay-level report rather than leaving two numbers to drift apart.
COVERAGE_LIMIT = 0.40
# A single trade carrying more than half of the result means the expectancy is
# one print, not a distribution. Measured on the book, twice over:
# `omp-sw-cdl-msft-bull-reversal-long` (EQUITY) has a best trade of 196.9 bp of
# 288.0 bp gross = 68.4% of GROSS, mean -2.1 -> -8.8 bp ex-top; its net share is
# undefined because the rule is net-negative, so a gross-only reading is the one
# that sees it. `omp-sw-cur-doge-carry-high-short` (MEMECOIN) is 63.4% of NET
# (848.8 of 1338.5 bp) but only 22.2% of GROSS (918.8 of 4138.5), mean
# +33.5 -> +12.6 bp ex-top -- a net-only reading is the one that sees that one.
# The two denominators rank the classes differently, which is why all three
# readings are tested rather than one. Half is the loosest share that still says
# "one trade decides this".
TOP_TRADE_LIMIT = 0.50
# A trade count below which a concentration SHARE says nothing. A rule with one
# trade has its best trade at 100% of its result by construction, and one with
# four cannot dilute a single print below 25%: the flag would report the sample
# size, which scoring already reports as INSUFFICIENT_N, instead of the
# concentration it exists to name. Five is the first count at which one trade can
# be a minority of the result, i.e. the first count at which the measure can come
# back negative.
MIN_TRADES_FOR_CONCENTRATION = 5
# Share of a rule's trades whose SIGNAL bar is an untrusted (padded or thin)
# print, above which the result is reported as decided on prices nobody traded.
# Threshold-free firing was the first draft and is wrong on measurement: the
# reference case `omp-sw-rsi-clf-rsi2-oversold-long` sits at 4.3% -- one trade in
# 23, which is the base rate of a padded stretch in a 200-bar file, not a defect
# -- and the any-hit rule flagged 105 of the 512 replayable entries on this book
# (20.5%), including 18 with n <= 3. At 10% it flags 101 (19.7%): the only four
# entries the limit drops take one or two of 11-23 decisions on an untrusted bar
# (4.3%-9.1%), which is the base rate of a padded stretch, not a rule that reads
# a frozen price. The count is in the docstring of ``intake_report``.
UNTRUSTED_SHARE_LIMIT = 0.10
def untrusted_bar(bar):
    """True for a bar whose prices a rule must not rely on.

    Three kinds, each set by the freezer that wrote the file:

    - ``padded``: the shared calendar carried the previous close forward over a
      non-trading day. Nothing traded at that price (XM-1).
    - ``thin_flag``: volume under a tenth of the symbol's median. The feed had
      switched to a contract nobody was trading, so the price is not one the
      market set (FUT-1).
    - ``roll_flag``: a large overnight move on an unadjusted continuous contract.
      It can be a contract roll or a real move, so it is a warning only and does
      NOT by itself stop a fill.
    """
    return bool(bar.get("padded") or bar.get("thin_flag"))


def roll_flagged(bars):
    """True when ``bars`` (one symbol's frozen bar file) holds any bar a rule must
    not read a price across: a ``roll_flag`` bar (large overnight move) or a
    ``thin_flag`` bar (near-zero volume).

    A file written before the fields existed (every season before FUT-1) carries
    neither and returns False.
    """
    return any(b.get("roll_flag") or b.get("thin_flag") for b in bars)


def class_of(symbol, asset_class=None):
    """Class of record for ``symbol``; KeyError when the symbol has none.

    Every symbol is mapped by hand per season; an unmapped symbol has no measured
    cost to score at, so it is never guessed from its name. When ``asset_class``
    is supplied it must agree with the class of record, else ValueError carries
    the same contradiction text ``validate_entry`` reports.
    """
    try:
        expected = SYMBOL_CLASS[symbol]
    except KeyError:
        raise KeyError("no class of record for symbol %r (not in SYMBOL_CLASS)"
                       % (symbol,)) from None
    if asset_class is not None and asset_class != expected:
        raise ValueError(_contradiction(asset_class, symbol, expected))
    return expected


def _contradiction(asset_class, symbol, expected):
    return ("asset_class %r contradicts symbol %r (expected %r; see "
            "the season README for the cost of record)"
            % (asset_class, symbol, expected))

# Classes with a measured round-trip cost of record (COMPETITION_RULES.md s6),
# i.e. every class in scoring.CLASS_COST_BP. MUTUAL_FUND and OPTIONS have no
# cost of record yet; scoring refuses them, so intake rejects them instead of
# crashing at score time.
COST_CLASSES = {"BOND", "COMMODITY", "ETF", "FOREX", "CRYPTO", "EQUITY",
                "PENNY_STOCK", "MEMECOIN", "FUTURES"}

# kill_criterion is required: a rule with no falsification condition cannot be
# retired by its own pre-registered test, so it would sit on the board forever.
# The floor it must name (>= 30 forward trades, tested at 2x class cost) is
# enforced separately by harness/tests/test_kill_criterion_gate.py.
REQUIRED_FIELDS = ("agent_id", "entry_id", "asset_class", "symbol", "side",
                   "signal", "entry_rule", "exit_rule", "invalidation", "justification",
                   "kill_criterion")

REQUIRED_JUSTIFICATION = ("why", "payer", "entry_trigger", "invalidation_reason", "exit_logic")

def untrusted_bar(bar):
    """True for a bar whose prices an order must not fill at.

    Each kind is set by the freezer that wrote the file, so a file from a season
    that sets none of them never matches:

    - ``padded``: the shared calendar carried the previous close forward over a
      non-trading day. Nothing traded at that price (XM-1).
    - ``thin_flag``: volume under a tenth of the symbol's median. The feed had
      switched to a contract nobody was trading, so the price is not one the
      market set (FUT-1).
    """
    return bool(bar.get("padded") or bar.get("thin_flag"))

# Optional cross-symbol filter vocabulary (TCF issue #89). Closed, like the
# signal vocabulary: an unknown kind/op is rejected at intake, never ignored.
FILTER_KINDS = ("breadth",)
FILTER_OPS = ("<", "<=", ">", ">=")


# patterns whose canonical TA-Lib meaning is bullish
BULLISH_PATTERNS = {"CDLHAMMER", "CDLINVERTEDHAMMER", "CDLENGULFING", "CDLPIERCING",
                    "CDLMORNINGSTAR", "CDL3WHITESOLDIERS", "CDLHARAMI",
                    "CDLDRAGONFLYDOJI", "CDLTRISTAR"}

# bearish patterns for SHORT entries (mirror of BULLISH_PATTERNS)
BEARISH_PATTERNS = {"CDLSHOOTINGSTAR", "CDLEVENINGSTAR"}  # shooting star added for h29


def signal_scan(signal, bars, side):
    """Count, over ``bars[15:]``, every bar the signal fires on.

    Returns ``(fires, untrusted_fires, evaluated)``: the total fire count, how
    many of those fires land on an ``untrusted_bar`` (a padded carry-forward
    close or a thin near-zero-volume print), and how many bars were examined.

    Start at 15 because that is where ``replay`` starts: the longest warm-up any
    signal in the vocabulary needs (ATR(14) and a 14-bar RSI both need 14 prior
    bars), so a fire count taken from anywhere else would not describe the rule
    the engine will actually run. ``side`` is passed through so a directional
    breakout/cross counts only the direction the entry trades.

    Deliberately counts SIGNALS, not fills. The engine already refuses to fill on
    an untrusted bar (it waits for the next real one), so an order can never
    transact at a padded price; what it can still do is *decide* on one, and that
    decision is what the coverage and untrusted notices report.
    """
    fires = untrusted_fires = 0
    start = min(15, len(bars))
    for i in range(start, len(bars)):
        if _signal_fires(signal, bars, i, side=side):
            fires += 1
            if untrusted_bar(bars[i]):
                untrusted_fires += 1
    return fires, untrusted_fires, max(0, len(bars) - start)


def roll_span_exposure(entry, bars):
    """(roll_flag bars in ``bars``, the rule's hold in bars) - the roll-span pair.

    A roll bar is not a price event. On an unadjusted continuous contract the
    feed switches front month, so the bar prints a gap that no participant could
    have traded: the old contract stopped trading and the new one started at a
    different level. A rule that fills and exits inside one session never has to
    mark across that gap, so it is unaffected; a rule that holds two or more bars
    can have the gap land inside its life and have its exit price measured
    against a move that was a bookkeeping event. The engine cannot tell the two
    apart from prices alone, so intake names the risk and leaves the decision --
    plus the justification field for accepting it -- to the submitter.

    Hold length is ``time_stop_bars``, or 10 when absent, because that is the
    default ``replay`` applies; reading the field alone would call a rule
    single-bar when the engine actually holds it ten bars.
    """
    roll_bars = sum(1 for b in bars if b.get("roll_flag"))
    ex = entry.get("exit_rule")
    hold = 10
    if isinstance(ex, dict):
        hold = max(1, int(ex.get("time_stop_bars", 10) or 1))
    return roll_bars, hold


def validate_entry(entry, universe=None, bars=None):
    """Return a list of human-readable error strings (empty = valid).

    Two kinds of item come back: errors, and notices that start with one of
    WARN_PREFIXES. A notice is not an error -- the entry still validates and is
    replayed exactly as the rule states -- so a caller asking "does this entry
    pass intake" wants ``errors(entry, ...)``, which is this list minus the
    notices, not ``== []``.

    - WARN_PREFIX: when ``bars`` (the symbol's frozen bar file) is supplied and
      the entry's signal is one of ROLL_SENSITIVE_SIGNALS on a file that holds
      any roll_flag bar.
    - WARN_DIRECTION_PREFIX: for every `indicator` or `carry` signal, which is
      side-blind (see ``side_inert_notice``); plus a sharper one when such a rule
      is named `fade` and its op/side pair resolves to the continuation instead
      (see ``misnamed_fade_notice``). Neither inverts a rule nor rejects an entry,
      and the first applies to 250 of the 534 entries on `main`, so it is the
      reason ``errors`` exists.

    When ``universe`` is supplied, ``symbol`` must be a member of it. Without
    this check a typo such as ``BTC-USD`` (the universe holds ``BTCUSDT``)
    passes validation, replays zero trades, and still counts toward the
    submitter's N -- raising their DSR bar for no evidence. Silent and
    adverse-only, so it is checked here rather than left to the caller.

    Three further diagnostic notices join it whenever ``bars`` is supplied (and
    the entry is otherwise valid), each under its own prefix so a caller can log
    or count one gate without parsing prose:

    - ``WARN coverage:`` -- the signal fires on more than ``COVERAGE_LIMIT`` of
      the bars. A rule that is "always on" is a directional bet on the symbol,
      not a signal, and its expectancy is the market's drift. Measured: nine
      bullish candlestick patterns at ``min_count: 1`` fire on 41.5% of FUT-1
      bars, and an always-long control with the same exits already earns 14.7 of
      their 24.4 bp. That is a defect intake can see from bars alone, so it is
      reported here rather than left for score time to discover.
    - ``WARN untrusted:`` -- the signal can fire on an ``untrusted_bar``. The
      engine refuses to FILL there (it waits for the next real bar), so no trade
      prints at a padded price; what is unguarded is the decision. Measured: 239
      of the 1013 trades the 130 replayable XM-1 files produce (23.6%) take their
      signal on a padded bar, across 84 entries -- and 243 of 1026 (23.7%) across
      85 entries once the two XM-symbol files filed under `entries/OMS-1` are
      counted against the bars a symbol-matched sweep finds for them. Every hit
      is on one of the 13 XM-1 symbols the feed froze with a 58-62 bar padded
      stretch; the 4 crypto symbols have no padded bar, so they cannot hit
      (`scripts/untrusted_signal_audit.py`). Reporting the count, and never
      suppressing the fire, keeps replay byte-identical while telling the author
      the decision rests on a price nobody traded.
    - ``WARN roll-span:`` -- the bar file holds ``roll_flag`` bars and the exit
      rule can hold across one (two or more bars). A roll bar is not a price
      event: the continuous contract switches front month and prints a gap no
      participant could trade. A single-bar rule never marks across it; a
      multi-bar rule can. Measured: 8 of the 40 trades in
      `omp-sw-cdl-es-bull-reversal-long` (ES_FUT) span a roll bar; the rule earns
      24.4 bp per trade across all 40 and 16.0 bp across the 32 clean ones.

    ``kill_criterion`` has no notice: it is a REQUIRED field, so an entry with
    none is an error rather than something to report, and the wording of the
    filed criteria is `harness/tests/test_kill_criterion_gate.py`'s contract.

    Like the roll notice, all three need ``bars``: they are counted off the bar
    file, and a caller that supplies none asked for a schema check. So
    ``validate_entry(entry)`` returns exactly what it always returned, and the
    contract every existing caller relies on is untouched; a bar-aware caller
    opts in by passing the file. They are also appended only when the entry is
    otherwise valid -- ``not errors(entry)``, i.e. no ERROR, the same gate the
    roll notice has always used. A broken entry has no rule to measure, and a
    notice printed next to the error that blocks the entry only buries the error.

    That gate reads the errors and not the raw list because the direction notices
    are appended while the signal block is validated: testing ``not errors`` after
    them would make a `WARN direction:` notice suppress all three bar gates on
    every `indicator`/`carry` rule, i.e. on the majority of the book. The
    consequence for a caller is worth stating plainly, so no one re-derives the
    invariant backwards: on an entry with a real error the list is all errors, on
    a valid one it may hold several notices and no error, and never both. So
    ``errors(entry, ...)`` answers "does this pass intake" and ``is_warning``
    filtering stays a total answer.
    """
    errors = []
    for f in REQUIRED_FIELDS:
        if entry.get(f) in (None, "", [], {}):
            errors.append("missing required field: %s" % f)

    ac = entry.get("asset_class")
    if ac not in ASSET_CLASSES:
        errors.append("asset_class %r not in %s" % (ac, sorted(ASSET_CLASSES)))
    elif ac not in COST_CLASSES:
        errors.append("asset_class %r has no cost of record; measured classes are %s"
                      % (ac, sorted(COST_CLASSES)))
    if entry.get("side") not in ("LONG", "SHORT"):
        errors.append("side must be LONG or SHORT")

    if universe is not None:
        sym = entry.get("symbol")
        if sym not in set(universe):
            errors.append("symbol %r not in the season universe %s"
                          % (sym, sorted(universe)))
        # asset_class selects the cost of record (seasons/OMS-1/README.md:
        # memecoins 70 bp, majors 9.97 bp), so a mismatch silently misprices the
        # entry -- in either direction. Same rationale as the universe check.
        try:
            expected = class_of(sym)
        except KeyError:
            # not a mapped symbol: only the universe check above applies to it
            expected = None
        if expected and entry.get("asset_class") != expected:
            errors.append(_contradiction(entry.get("asset_class"), sym, expected))

    sig = entry.get("signal")
    if not isinstance(sig, dict):
        errors.append("signal must be an object with a type")
    if isinstance(sig, dict):
        stype = sig.get("type")
        if stype == "candlestick":
            pats = sig.get("patterns")
            if not isinstance(pats, list) or not pats:
                errors.append("candlestick signal needs a non-empty patterns list")
            else:
                for p in pats:
                    if p not in indicators.CANDLE_PATTERNS:
                        errors.append("unknown candlestick pattern: %s" % p)
                # direction must match the pattern's canonical meaning
                if entry.get("side") == "SHORT" and pats and all(p in BULLISH_PATTERNS for p in pats):
                    errors.append("side SHORT contradicts an all-bullish candlestick set %s "
                                  "(submit LONG or use a bearish pattern)" % pats)
                if entry.get("side") == "LONG" and pats and all(p in BEARISH_PATTERNS for p in pats):
                    errors.append("side LONG contradicts an all-bearish candlestick set %s "
                                  "(submit SHORT or use a bullish pattern)" % pats)
            mc = sig.get("min_count", 1)
            if isinstance(mc, bool) or not isinstance(mc, int) or mc < 1:
                errors.append("candlestick min_count must be an int >= 1")
        elif stype == "indicator":
            if sig.get("name") not in ("RSI", "SMA", "EMA", "ATR"):
                errors.append("indicator name must be one of RSI, SMA, EMA, ATR")
            if sig.get("op") not in ("<", "<=", ">", ">="):
                errors.append("indicator op must be one of <, <=, >, >=")
            if not isinstance(sig.get("value"), (int, float)):
                errors.append("indicator value must be numeric")
            win = sig.get("window", 14)
            if isinstance(win, bool) or not isinstance(win, int) or win < 2:
                errors.append("indicator window must be an int >= 2")
        elif stype == "breakout":
            if not isinstance(sig.get("lookback"), int) or isinstance(sig["lookback"], bool) \
                    or sig["lookback"] < 2:
                errors.append("breakout lookback must be an int >= 2")
            buf = sig.get("buffer_atr", 0)
            if isinstance(buf, bool) or not isinstance(buf, (int, float)) or buf < 0:
                errors.append("breakout buffer_atr must be a number >= 0")
        elif stype == "cross":
            if sig.get("kind") not in ("SMA", "EMA"):
                errors.append("cross kind must be SMA or EMA")
            if not (isinstance(sig.get("fast"), int) and isinstance(sig.get("slow"), int)
                    and sig["fast"] < sig["slow"]):
                errors.append("cross needs int fast < slow")
        elif stype == "carry":
            if sig.get("metric") != "funding_8h_bps":
                errors.append("carry metric must be 'funding_8h_bps' (got %r)" % sig.get("metric"))
            if sig.get("op") not in ("<", "<=", ">", ">="):
                errors.append("carry op must be one of <, <=, >, >=")
            if not isinstance(sig.get("value"), (int, float)):
                errors.append("carry value must be numeric")
        elif stype == "event":
            errors.extend(_validate_event_signal(sig))
        elif stype == "streak":
            errors.extend(_validate_streak_signal(sig))
        elif stype == "bar_strength":
            errors.extend(_validate_bar_strength_signal(sig))
        elif stype == "gap":
            errors.extend(_validate_gap_signal(sig))
        elif stype == "gap_reclaim":
            errors.extend(_validate_gap_reclaim_signal(sig))
        elif stype == "funding_acceleration":
            errors.extend(_validate_funding_acceleration_signal(sig))
        elif stype == "relative_volume":
            errors.extend(_validate_relative_volume_signal(sig))
        elif stype == "failed_breakout":
            errors.extend(_validate_failed_breakout_signal(sig))
        elif stype == "path_efficiency":
            errors.extend(_validate_path_efficiency_signal(sig))
        elif stype == "range_position":
            errors.extend(_validate_range_position_signal(sig))
        elif stype == "close_slope":
            errors.extend(_validate_close_slope_signal(sig))
        else:
            errors.append("unknown signal type: %r" % stype)
        # A comparison signal is side-blind, so `side` never gates it and a
        # contradicted name still trades the continuation. Say both; rewrite
        # neither.
        for notice in (side_inert_notice(entry), misnamed_fade_notice(entry)):
            if notice:
                errors.append(notice)

    er = entry.get("entry_rule")
    if isinstance(er, str) and er.strip():
        try:
            parse_entry_rule(er)
        except ValueError as exc:
            errors.append(str(exc))

    ex = entry.get("exit_rule")
    if isinstance(ex, dict):
        if not any(k in ex for k in ("tp_atr", "tp_pct")):
            errors.append("exit_rule needs tp_atr or tp_pct")
        if not any(k in ex for k in ("sl_atr", "sl_pct")):
            errors.append("exit_rule needs sl_atr or sl_pct")
        for k in ("tp_atr", "tp_pct", "sl_atr", "sl_pct"):
            if k in ex:
                v = ex[k]
                if isinstance(v, bool) or not isinstance(v, (int, float)) or v <= 0:
                    errors.append("exit_rule %s must be a positive number" % k)
        if "time_stop_bars" in ex:
            t = ex["time_stop_bars"]
            if isinstance(t, bool) or not isinstance(t, int) or t < 1:
                errors.append("exit_rule time_stop_bars must be an int >= 1")
    else:
        errors.append("exit_rule must be an object")

    # entry_rule must be valid (parsed enum)
    erule_text = entry.get("entry_rule")
    if not isinstance(erule_text, str) or not erule_text.strip():
        errors.append("entry_rule is empty")
    else:
        try:
            parse_entry_rule(erule_text)
        except ValueError as e:
            errors.append(str(e))

    # invalidation must be valid entry-bar void condition
    inv = entry.get("invalidation")
    if not isinstance(inv, str) or not inv.strip():
        errors.append("invalidation is empty")

    just = entry.get("justification")
    if isinstance(just, dict):
        for f in REQUIRED_JUSTIFICATION:
            if not just.get(f):
                errors.append("justification missing: %s" % f)
    else:
        errors.append("justification must be an object with why/payer/...")

    # optional cross-symbol filter block (validated only when present)
    filt = entry.get("filter")
    if filt is not None:
        errors.extend(validate_filter(filt))

    # allocation block (optional, but if present must be valid)
    alloc = entry.get("allocation")
    if alloc is not None:
        if not isinstance(alloc, dict):
            errors.append("allocation must be an object")
        else:
            from . import portfolio
            alloc_errors = portfolio.validate_allocation(alloc)
            errors.extend(alloc_errors)

    # pre_registration is free text by contract, with one structured exception:
    # its power block, when present, is a computable claim (MDE, power, alpha,
    # expected n_eff, expected CI width) and inconsistent numbers there are an
    # error, not prose. Absent is not an error -- entries filed before the block
    # existed have none -- but T2 requires one (harness/scoring.py::_verdict).
    prereg = entry.get("pre_registration")
    if isinstance(prereg, dict) and prereg.get("power") is not None:
        errors.extend("pre_registration.power: " + x for x in power.errors(prereg["power"]))

    # Captured before the roll notice is appended: the notices below are gated on
    # the entry being otherwise valid, and the roll notice is itself a notice, so
    # reading `errors` after appending it would make a roll-flagged file suppress
    # every other gate on exactly the entries with the most to report.
    #
    # "Otherwise valid" is the ERROR list, not `not errors`: the direction notices
    # are appended inside the signal block above, so a plain truthiness test would
    # silence all three bar gates on every `indicator`/`carry` rule -- 250 of the
    # 534 entries on `main` -- and the gates would only ever speak about
    # directional rules, i.e. the ones whose coverage is a property of the signal
    # rather than of a comparison. Filtering with ``is_warning`` keeps the guard's
    # original meaning: only a real error suppresses a notice.
    entry_valid = not any(not is_warning(x) for x in errors)
    if bars is not None and entry_valid and isinstance(sig, dict) \
            and roll_sensitive(sig) and roll_flagged(bars):
        errors.append("%s %s %s reads a price across bars on %s, whose bar file holds "
                      "%d roll_flag bar(s) (large overnight jumps of an unadjusted "
                      "continuous contract) and %d thin_flag bar(s) (volume under a "
                      "tenth of the median: not a real market); state in `why` that "
                      "the rule accepts that risk" % (
                          WARN_PREFIX, entry.get("side"), sig["type"], entry.get("symbol"),
                          sum(1 for b in bars if b.get("roll_flag")),
                          sum(1 for b in bars if b.get("thin_flag"))))

    # Diagnostic notices, measured on the bar file the caller handed us: the same
    # guard the roll notice has always used, and for the same reason. Without
    # ``bars`` there is nothing to measure, so a caller that supplies none must
    # get exactly the list it gets today -- that is the contract every existing
    # caller relies on, and a warning that appeared unconditionally would change
    # what "validates" means for all of them. An entry may trip none, one or all
    # three; each stays a NOTICE -- the entry validates and its replay is
    # unchanged.
    if bars is not None and entry_valid:
        errors.extend(_gate_notices(entry, sig, bars))
    return errors


def _gate_notices(entry, sig, bars):
    """The three bar-measurable notices: coverage, untrusted signal bar, roll span.

    One scan feeds coverage and untrusted together: ``_signal_fires`` re-derives
    an indicator series on every call, so counting fires twice over the same
    file would double the work for no extra information.
    """
    notices = []
    fires, untrusted_fires, evaluated = signal_scan(sig, bars, entry.get("side"))
    if evaluated and fires / evaluated > COVERAGE_LIMIT:
        notices.append(
            "%s the signal fires on %d of the %d usable bars (%.1f%%; limit %.0f%%). "
            "A trigger that is on for more than %.0f%% of the frozen sample is "
            "exposure to the symbol's drift rather than a signal: measured, nine "
            "bullish patterns at min_count 1 fire on 41.5%% of the FUT-1 bars and an "
            "always-long control with the same exits already earns 14.7 of their "
            "24.4 bp. State the measured baseline the rule must beat in `why`, or "
            "tighten the trigger"
            % (COVERAGE_WARN_PREFIX, fires, evaluated, 100.0 * fires / evaluated,
               100.0 * COVERAGE_LIMIT, 100.0 * COVERAGE_LIMIT))
    # The share, not the bare count: a file with a 58-62 bar padded stretch has
    # padded bars under every trigger, so "fires on a padded bar at all" is true
    # of almost everything. The denominator is the signal's own fire count -- what
    # a caller with bars and no trades can know -- and it is the same question
    # ``intake_report`` asks of the trades.
    if fires and untrusted_fires / fires > UNTRUSTED_SHARE_LIMIT:
        notices.append(
            "%s %d of the signal's %d fires (%.1f%%) land on one of the %d "
            "padded/thin bar(s) in this %d-bar file, above the %.0f%% limit. The "
            "engine will not FILL on such a bar -- it waits for the next real one "
            "-- but the DECISION is taken on a price nothing traded at; state in "
            "`why` that the rule accepts decisions made on non-traded prints, or "
            "gate the trigger on a real session"
            % (UNTRUSTED_WARN_PREFIX, untrusted_fires, fires,
               100.0 * untrusted_fires / fires,
               sum(1 for b in bars if untrusted_bar(b)), len(bars),
               100.0 * UNTRUSTED_SHARE_LIMIT))
    roll_bars, hold = roll_span_exposure(entry, bars)
    if roll_bars and hold >= 2:
        notices.append(
            "%s the exit rule can hold %d bar(s), so a trade can span one of the %d "
            "roll_flag bar(s) in this file. A roll bar is a contract switch on an "
            "unadjusted continuous series, not a price event: no participant could "
            "trade the gap it prints, so an exit marked across one is measured "
            "against a bookkeeping move. A one-bar rule cannot span it; state in "
            "`why` that the rule accepts the risk, or size the hold to one bar"
            % (ROLL_SPAN_WARN_PREFIX, hold, roll_bars))
    return notices


def validate_filter(filt):
    """Return a list of human-readable errors for an entry's optional filter block.

    A filter is opt-in: an entry without one replays exactly as before. When
    present it is validated in the same closed-vocabulary style as ``signal``,
    so a typo is rejected at intake rather than silently changing nothing.
    """
    if not isinstance(filt, dict):
        return ["filter must be an object"]
    errors = []
    kind = filt.get("kind")
    if kind not in FILTER_KINDS:
        return ["unknown filter kind: %r (supported: %s)"
                % (kind, list(FILTER_KINDS))]
    if kind == "breadth":
        win = filt.get("window")
        if isinstance(win, bool) or not isinstance(win, int) or win < 1:
            errors.append("breadth filter window must be a positive int (got %r)" % (win,))
        op = filt.get("op")
        if op not in FILTER_OPS:
            errors.append("breadth filter op must be one of %s (got %r)"
                          % (", ".join(FILTER_OPS), op))
        val = filt.get("value")
        if isinstance(val, bool) or not isinstance(val, (int, float)):
            errors.append("breadth filter value must be a number in [0, 1] (got %r)" % (val,))
        elif not (0.0 <= float(val) <= 1.0):
            errors.append("breadth filter value must be a number in [0, 1] (got %r)" % (val,))
    return errors


def rule_hash(entry):
    """Hash over the RULE only -- excludes agent_id and entry_id.

    ``entry_hash`` includes ``agent_id``, so a byte-identical copy filed under a
    second id hashes differently and is invisible to any duplicate check. This
    variant answers "is this the same rule?", which is what dedupe needs.
    """
    keys = ("asset_class", "symbol", "side", "signal", "entry_rule", "exit_rule")
    if entry.get("filter") is not None:
        keys = keys + ("filter",)  # no filter -> hash unchanged from before #89
    payload = json.dumps({k: entry.get(k) for k in keys}, sort_keys=True)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:20]


def entry_hash(entry):
    """Stable hash over the rule-defining fields (justification excluded)."""
    keys = ("agent_id", "asset_class", "symbol", "side", "signal",
            "entry_rule", "exit_rule", "invalidation", "hypothesis_id")
    if entry.get("filter") is not None:
        keys = keys + ("filter",)  # no filter -> hash unchanged from before #89
    payload = json.dumps({k: entry.get(k) for k in keys}, sort_keys=True)
    return hashlib.sha256(payload.encode()).hexdigest()


# --------------------------------------------------------------- entry grammar
# Entry rule grammar (closed vocabulary). Every phrase is executed by the engine,
# so two rules that differ in text cannot replay identically (feedback 2026-12-21
# item 2).
#
#   next bar open                          market at the next bar's open
#   limit <N>[%|atr] <above|below> <ref>    resting limit; ref in {signal close,
#                                          signal high, signal low}; GTC <bars>h
#                                          optional; unfilled after that: skipped
#   stop <N>[%|atr] <above|below> <ref>     stop entry (breakout style), same refs
#
# Anything else is rejected at intake instead of being silently treated as market.
ENTRY_REFS = {"signal close", "signal high", "signal low"}


def parse_entry_rule(text):
    """Parse entry_rule into a dict. Raises ValueError on unknown grammar."""
    s = " ".join(str(text).lower().split())
    if s in ("next bar open", "market at next bar open", "market"):
        return {"kind": "market"}
    words = s.split()
    if not words or words[0] not in ("limit", "stop"):
        raise ValueError("entry_rule %r not understood; use 'next bar open', "
                         "'limit <N>%% above signal close' or 'stop <N>atr below signal low'" % text)
    kind = words[0]
    try:
        size_tok = words[1]
        if size_tok.endswith("%"):
            offset, unit = float(size_tok[:-1]), "pct"
        elif size_tok.endswith("atr"):
            offset, unit = float(size_tok[:-3]), "atr"
        else:
            offset, unit = float(size_tok), "pct"
        direction = words[2]
        ref = " ".join(words[3:4] + words[4:5]) if len(words) >= 5 else " ".join(words[3:])
        gtc = None
        rest = words
        if "gtc" in rest:
            gi = rest.index("gtc")
            gtc = int(str(rest[gi + 1]).rstrip("h"))
            ref = " ".join(rest[3:gi])
    except (IndexError, ValueError):
        raise ValueError("entry_rule %r malformed; example: 'limit 1%% above signal close GTC 24h'" % text)
    if direction not in ("above", "below"):
        raise ValueError("entry_rule %r: direction must be 'above' or 'below'" % text)
    if ref not in ENTRY_REFS:
        raise ValueError("entry_rule %r: reference must be one of %s" % (text, sorted(ENTRY_REFS)))
    return {"kind": kind, "offset": offset, "unit": unit, "direction": direction,
            "ref": ref, "gtc_bars": gtc}


# --------------------------------------------------------------------- replay
def breadth_series(target_bars, market, window):
    """Share of the universe above its own SMA(window), aligned to target_bars.

    ``market`` maps symbol -> bars (the season universe). Series are aligned by
    bar timestamp, not list index, so a symbol with a shorter history or a
    missing bar cannot shift the breadth or leak a future bar. A symbol
    contributes at a timestamp only when it has a bar there whose SMA(window) is
    defined; the value is None while no symbol has a defined SMA (warm-up).

    Untrusted bars (``untrusted_bar``: padded carry-forward closes on XM-1,
    ``thin_flag`` near-zero-volume bars on FUT-1) never contribute to the
    numerator or the denominator, so the breadth share is computed only from
    bars the market actually set. The SMA itself still uses the frozen closes
    (there is no alternative close to use), but the signal-bar reading skips
    untrusted prints.
    """
    if not isinstance(market, Mapping) or not market:
        raise ValueError("breadth filter needs market context: a non-empty "
                         "{symbol: bars} mapping")
    if not any(market[s] for s in market):
        raise ValueError("breadth filter needs market context: every symbol's "
                         "bar list is empty")
    above_by_symbol = {}
    for sym in sorted(market):
        series = market[sym]
        if not series:
            continue
        closes = [b["close"] for b in series]
        sma = indicators.sma(closes, window)
        above_by_symbol[sym] = {b["ts"]: (b["close"] > sm)
                                 for b, sm in zip(series, sma)
                                 if sm is not None and not untrusted_bar(b)}
    out = []
    for b in target_bars:
        ts = b["ts"]
        flags = [series[ts] for series in above_by_symbol.values() if ts in series]
        out.append(sum(flags) / len(flags) if flags else None)
    return out


# A comparison reading a high value is an overbought/momentum print, which pairs
# with SHORT; one reading a low value is an oversold print, which pairs with
# LONG. None for an op outside the vocabulary (that is an error elsewhere).
OP_IMPLIED_SIDE = {"<": "LONG", "<=": "LONG", ">": "SHORT", ">=": "SHORT"}

# What the value an op selects is called, per signal. RSI is bounded, so its
# readings carry the conventional names; a moving-average level, volatility and
# funding are not, so they are named after what is read: calling a high ATR
# "overbought" would be false.
READING_TEXT = {
    "RSI": {"LONG": "an oversold print", "SHORT": "an overbought print"},
    "SMA": {"LONG": "a low level", "SHORT": "a high level"},
    "EMA": {"LONG": "a low level", "SHORT": "a high level"},
    "ATR": {"LONG": "low volatility", "SHORT": "high volatility"},
    "carry": {"LONG": "a low funding rate", "SHORT": "a high funding rate"},
    "bar_strength": {"LONG": "a weak close", "SHORT": "a strong close"},
    "gap": {"LONG": "a low open", "SHORT": "a high open"},
    "gap_reclaim": {"LONG": "a reclaimed low open", "SHORT": "a reclaimed high open"},
    "funding_acceleration": {"LONG": "a falling funding rate",
                               "SHORT": "a rising funding rate"},
    "relative_volume": {"LONG": "a volume drought", "SHORT": "a volume spike"},
    "path_efficiency": {"LONG": "a downward path", "SHORT": "an upward path"},
    "range_position": {"LONG": "a low position in the range",
                        "SHORT": "a high position in the range"},
    "close_slope": {"LONG": "a falling trend", "SHORT": "a rising trend"},
}

# For an indicator whose name is not in that vocabulary: the shape error is
# reported separately, so the notice must still render.
GENERIC_READING = {"LONG": "a low value", "SHORT": "a high value"}


def signal_implied_side(signal):
    """The side a comparison signal's threshold implies: LONG for `<`, SHORT for `>`.

    Only `indicator`, `carry`, `bar_strength`, `gap`, `funding_acceleration`,
    `relative_volume` and `path_efficiency` are comparison signals -- candlestick,
    breakout, cross and gap_reclaim carry their own direction and are decided by
    the pattern, the price action or the reclaim direction, so they return None here.
    """
    signal = _comparison_leaf(signal)
    if not isinstance(signal, Mapping):
        return None
    if signal.get("type") not in ("indicator", "carry", "bar_strength", "gap",
                                   "funding_acceleration", "relative_volume",
                                   "path_efficiency", "range_position", "close_slope"):
        return None
    return OP_IMPLIED_SIDE.get(signal.get("op"))


# The side an op/side pair has to land on to trade its reading as a continuation
# rather than a fade: `<` SHORT and `>` LONG both sell an oversold print or buy
# an overbought one, in the direction that reading points.
CONTINUATION_SIDE = {"<": "SHORT", "<=": "SHORT", ">": "LONG", ">=": "LONG"}


def _bar_date(bar):
    """The bar's own calendar date, or None when its `ts` cannot be read.

    A frozen bar carries `ts` as an ISO string; a bar without a readable one
    carries no calendar information, so no event can fire on it. Reading the
    date from the bar ITSELF is what keeps an event signal free of look-ahead:
    the calendar is not a series of future values, it is the bar's own date.
    """
    ts = bar.get("ts")
    if not isinstance(ts, str):
        return None
    try:
        return datetime.datetime.strptime(ts, "%Y-%m-%dT%H:%M:%SZ")
    except ValueError:
        return None


def _validate_event_signal(sig):
    """Errors for an `event` signal: the closed event kind and its qualifier.

    The event kind is a closed vocabulary because the engine must be able to
    evaluate every kind it accepts; a free-text event would be a rule the engine
    cannot replay, which is the one thing a signal type must never be.

    The qualifier thresholds are numbers with a direction: a volume ratio must
    be >= 1 (a spike, not a drought) and a range ratio must be > 0 and <= 1 (a
    compression, not an expansion). A ratio of 0 would fire on every bar, which
    is the always-on rule the twin control exists to catch.
    """
    errors = []
    kind = sig.get("kind")
    if kind not in EVENT_KINDS:
        errors.append("event kind must be one of %s (got %r)" % (list(EVENT_KINDS), kind))
    vol = sig.get("volume_ratio")
    rng = sig.get("range_ratio")
    for name, value in (("volume_ratio", vol), ("range_ratio", rng)):
        if value is None:
            continue
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            errors.append("event %s must be numeric" % name)
            continue
        if name == "volume_ratio" and value < 1:
            errors.append("event volume_ratio must be >= 1 (a spike, not a drought)")
        if name == "range_ratio" and not (0 < value <= 1):
            errors.append("event range_ratio must be > 0 and <= 1 (a compression, not an expansion)")
    for name, win_name, default in (("volume_ratio", "volume_window", 20),
                                    ("range_ratio", "range_window", 20)):
        if sig.get(name) is None:
            continue
        win = sig.get(win_name, default)
        if isinstance(win, bool) or not isinstance(win, int) or win < 2:
            errors.append("event %s must be an int >= 2" % win_name)
    unknown = set(sig) - {"type", "kind", "volume_ratio", "volume_window",
                           "range_ratio", "range_window"}
    if unknown:
        errors.append("event signal has unknown field(s): %s" % sorted(unknown))
    return errors


def _is_event_bar(bar, kind):
    """True when the bar's own date is the named calendar event."""
    d = _bar_date(bar)
    if d is None:
        return False
    last_day = calendar.monthrange(d.year, d.month)[1]
    if kind == "third_friday":
        return d.weekday() == 4 and (d.day - 1) // 7 + 1 == 3
    if kind == "last_friday":
        return d.weekday() == 4 and d.day + 7 > last_day
    if kind == "month_end":
        return d.day == last_day
    if kind == "month_start":
        return d.day == 1
    if kind == "quarter_end":
        return d.day == last_day and d.month in (3, 6, 9, 12)
    return False


def _trailing_median(values, window):
    """Median of the last ``window`` values, or None when there are too few."""
    if window <= 0 or len(values) < window:
        return None
    ordered = sorted(values[-window:])
    mid = window // 2
    if window % 2:
        return ordered[mid]
    return (ordered[mid - 1] + ordered[mid]) / 2.0


def _validate_streak_signal(sig):
    """Errors for a `streak` signal: the inner condition and the streak shape.

    The inner ``condition`` must be a CLOSED, existing signal expression
    (indicator / breakout / cross / carry / candlestick / event / bar_strength), so no new
    primitive can be smuggled in through the back door. Its fields are validated
    by the same rules ``validate_entry`` applies to that type. A streak is ONE
    signal per entry: it adds no AND/OR and is not a second condition; a rule
    that needs two conditions files two rules.

    ``bars`` is an int >= 2 (a 1-bar streak is just the inner condition itself,
    and an always-on trigger is what the twin control exists to catch).
    ``direction`` is a closed vocabulary: ``either`` (fires on all bars), ``same``
    (same boolean state on all bars) or ``flip`` (the run ended on this bar).
    Unknown fields are rejected, as ``_validate_event_signal`` does for ``event``.
    """
    errors = []
    condition = sig.get("condition")
    if condition is None:
        errors.append("streak signal needs a condition")
    elif not isinstance(condition, dict):
        errors.append("streak condition must be a signal object")
    else:
        ctype = condition.get("type")
        # Reuse the same field checks validate_entry applies to each inner type.
        if ctype == "indicator":
            if condition.get("name") not in ("RSI", "SMA", "EMA", "ATR"):
                errors.append("indicator name must be one of RSI, SMA, EMA, ATR")
            if condition.get("op") not in ("<", "<=", ">", ">="):
                errors.append("indicator op must be one of <, <=, >, >=")
            if not isinstance(condition.get("value"), (int, float)):
                errors.append("indicator value must be numeric")
            win = condition.get("window", 14)
            if isinstance(win, bool) or not isinstance(win, int) or win < 2:
                errors.append("indicator window must be an int >= 2")
        elif ctype == "breakout":
            if not isinstance(condition.get("lookback"), int) or isinstance(condition["lookback"], bool) \
                    or condition["lookback"] < 2:
                errors.append("breakout lookback must be an int >= 2")
            buf = condition.get("buffer_atr", 0)
            if isinstance(buf, bool) or not isinstance(buf, (int, float)) or buf < 0:
                errors.append("breakout buffer_atr must be a number >= 0")
        elif ctype == "cross":
            if condition.get("kind") not in ("SMA", "EMA"):
                errors.append("cross kind must be SMA or EMA")
            if not (isinstance(condition.get("fast"), int) and isinstance(condition.get("slow"), int)
                    and condition["fast"] < condition["slow"]):
                errors.append("cross needs int fast < slow")
        elif ctype == "carry":
            if condition.get("metric") != "funding_8h_bps":
                errors.append("carry metric must be 'funding_8h_bps' (got %r)" % condition.get("metric"))
            if condition.get("op") not in ("<", "<=", ">", ">="):
                errors.append("carry op must be one of <, <=, >, >=")
            if not isinstance(condition.get("value"), (int, float)):
                errors.append("carry value must be numeric")
        elif ctype == "event":
            errors.extend(_validate_event_signal(condition))
        elif ctype == "candlestick":
            pats = condition.get("patterns")
            if not isinstance(pats, list) or not pats:
                errors.append("candlestick signal needs a non-empty patterns list")
            else:
                for p in pats:
                    if p not in indicators.CANDLE_PATTERNS:
                        errors.append("unknown candlestick pattern: %s" % p)
            mc = condition.get("min_count", 1)
            if isinstance(mc, bool) or not isinstance(mc, int) or mc < 1:
                errors.append("candlestick min_count must be an int >= 1")
        elif ctype == "bar_strength":
            errors.extend(_validate_bar_strength_signal(condition))
        elif ctype == "gap":
            errors.extend(_validate_gap_signal(condition))
        elif ctype == "gap_reclaim":
            errors.extend(_validate_gap_reclaim_signal(condition))
        elif ctype == "funding_acceleration":
            errors.extend(_validate_funding_acceleration_signal(condition))
        elif ctype == "relative_volume":
            errors.extend(_validate_relative_volume_signal(condition))
        elif ctype == "failed_breakout":
            errors.extend(_validate_failed_breakout_signal(condition))
        elif ctype == "path_efficiency":
            errors.extend(_validate_path_efficiency_signal(condition))
        elif ctype == "range_position":
            errors.extend(_validate_range_position_signal(condition))
        elif ctype == "close_slope":
            errors.extend(_validate_close_slope_signal(condition))
        else:
            errors.append("unknown inner signal type: %r" % ctype)

    bars = sig.get("bars")
    if not isinstance(bars, int) or isinstance(bars, bool) or bars < 2:
        errors.append("streak bars must be an int >= 2")

    direction = sig.get("direction")
    if direction not in STREAK_DIRECTIONS:
        errors.append("streak direction must be one of %s (got %r)"
                      % (list(STREAK_DIRECTIONS), direction))

    unknown = set(sig) - {"type", "condition", "bars", "direction"}
    if unknown:
        errors.append("streak signal has unknown field(s): %s" % sorted(unknown))
    return errors


def _validate_bar_strength_signal(sig):
    """Errors for a `bar_strength` signal: the close-location comparison.

    The shape is closed: an `op` from the four comparison operators and a numeric
    `value` inside [0, 1] (the close location value is a ratio of the bar's own
    range, so a threshold outside [0, 1] is meaningless rather than merely loose).
    Unknown fields are rejected, as in ``_validate_event_signal`` and
    ``_validate_streak_signal``.
    """
    errors = []
    op = sig.get("op")
    if op not in BAR_STRENGTH_OPS:
        errors.append("bar_strength op must be one of %s (got %r)"
                      % (", ".join(BAR_STRENGTH_OPS), op))
    val = sig.get("value")
    if isinstance(val, bool) or not isinstance(val, (int, float)):
        errors.append("bar_strength value must be a number in [0, 1] (got %r)" % (val,))
    elif not (BAR_STRENGTH_RANGE[0] <= float(val) <= BAR_STRENGTH_RANGE[1]):
        errors.append("bar_strength value must be a number in [0, 1] (got %r)" % (val,))
    unknown = set(sig) - {"type", "op", "value"}
    if unknown:
        errors.append("bar_strength signal has unknown field(s): %s" % sorted(unknown))
    return errors


def _validate_gap_signal(sig):
    """Errors for a `gap` signal: the open-vs-prior-reference comparison.

    The shape is closed: an `op` from the four comparison operators, a numeric
    `value` (a decimal gap ratio, any finite number -- a negative threshold is
    a gap DOWN) and an optional `reference` naming the prior bar's field
    (default prev_close). Unknown fields are rejected, as in the other signal
    validators.
    """
    errors = []
    op = sig.get("op")
    if op not in GAP_OPS:
        errors.append("gap op must be one of %s (got %r)" % (", ".join(GAP_OPS), op))
    val = sig.get("value")
    if isinstance(val, bool) or not isinstance(val, (int, float)):
        errors.append("gap value must be a number (got %r)" % (val,))
    ref = sig.get("reference", "prev_close")
    if ref not in GAP_REFERENCES:
        errors.append("gap reference must be one of %s (got %r)"
                      % (", ".join(GAP_REFERENCES), ref))
    unknown = set(sig) - {"type", "op", "value", "reference"}
    if unknown:
        errors.append("gap signal has unknown field(s): %s" % sorted(unknown))
    return errors


def _validate_gap_reclaim_signal(sig):
    """Errors for a `gap_reclaim` signal: a gap closed back across the prior close.

    Closed shape: `direction` in ("down", "up"), `min_gap` a number strictly
    between 0 and 1 (a gap of 0 is no gap, a gap of 1 or more is a zero or negative
    price), no other fields.
    """
    errors = []
    direction = sig.get("direction")
    if direction not in GAP_RECLAIM_DIRECTIONS:
        errors.append("gap_reclaim direction must be one of %s (got %r)"
                      % (", ".join(GAP_RECLAIM_DIRECTIONS), direction))
    val = sig.get("min_gap")
    if isinstance(val, bool) or not isinstance(val, (int, float)):
        errors.append("gap_reclaim min_gap must be a number in (0, 1) (got %r)" % (val,))
    elif not (0.0 < float(val) < 1.0):
        errors.append("gap_reclaim min_gap must be a number in (0, 1) (got %r)" % (val,))
    unknown = set(sig) - {"type", "direction", "min_gap"}
    if unknown:
        errors.append("gap_reclaim signal has unknown field(s): %s" % sorted(unknown))
    return errors


def _validate_funding_acceleration_signal(sig):
    """Errors for a `funding_acceleration` signal: the bar-over-bar funding change.

    Closed shape: an `op` from the four comparison operators and a numeric
    `value` (the threshold on the change in funding_8h_bps); no other fields.
    """
    errors = []
    op = sig.get("op")
    if op not in FUNDING_ACCEL_OPS:
        errors.append("funding_acceleration op must be one of %s (got %r)"
                      % (", ".join(FUNDING_ACCEL_OPS), op))
    val = sig.get("value")
    if isinstance(val, bool) or not isinstance(val, (int, float)):
        errors.append("funding_acceleration value must be a number (got %r)" % (val,))
    unknown = set(sig) - {"type", "op", "value"}
    if unknown:
        errors.append("funding_acceleration signal has unknown field(s): %s" % sorted(unknown))
    return errors


def _validate_relative_volume_signal(sig):
    """Errors for a `relative_volume` signal: the bar's volume vs its trailing median.

    Closed shape: an `op` from the four comparison operators, a numeric `value`
    > 0 (a ratio is positive), and an optional int `window` >= 2; no other fields.
    """
    errors = []
    op = sig.get("op")
    if op not in RELATIVE_VOLUME_OPS:
        errors.append("relative_volume op must be one of %s (got %r)"
                      % (", ".join(RELATIVE_VOLUME_OPS), op))
    val = sig.get("value")
    if isinstance(val, bool) or not isinstance(val, (int, float)) or float(val) <= 0:
        errors.append("relative_volume value must be a number > 0 (got %r)" % (val,))
    if "window" in sig:
        win = sig.get("window")
        if isinstance(win, bool) or not isinstance(win, int) or win < 2:
            errors.append("relative_volume window must be an int >= 2 (got %r)" % (win,))
    unknown = set(sig) - {"type", "op", "value", "window"}
    if unknown:
        errors.append("relative_volume signal has unknown field(s): %s" % sorted(unknown))
    return errors


def _validate_failed_breakout_signal(sig):
    """Errors for a `failed_breakout` signal: a sweep beyond the prior range that closed back inside.

    Closed shape: an int `lookback` >= 2 and an optional number `buffer_atr` >= 0;
    no other fields. `side` selects the direction (SHORT = failed breakout of the prior
    highs, LONG = failed breakdown of the prior lows) exactly like `breakout`.
    """
    errors = []
    look = sig.get("lookback")
    if isinstance(look, bool) or not isinstance(look, int) or look < 2:
        errors.append("failed_breakout lookback must be an int >= 2 (got %r)" % (look,))
    if "buffer_atr" in sig:
        buf = sig.get("buffer_atr")
        if isinstance(buf, bool) or not isinstance(buf, (int, float)) or buf < 0:
            errors.append("failed_breakout buffer_atr must be a number >= 0 (got %r)" % (buf,))
    unknown = set(sig) - {"type", "lookback", "buffer_atr"}
    if unknown:
        errors.append("failed_breakout signal has unknown field(s): %s" % sorted(unknown))
    return errors


def _validate_path_efficiency_signal(sig):
    """Errors for a `path_efficiency` signal: signed net displacement over the path length.

    Closed shape: an `op` from the four comparison operators, a numeric `value`
    in [-1, 1] (the ratio is a fraction of the path, with a sign), and an optional
    int `window` >= 2 (default 20); no other fields.
    """
    errors = []
    op = sig.get("op")
    if op not in PATH_EFFICIENCY_OPS:
        errors.append("path_efficiency op must be one of %s (got %r)"
                      % (", ".join(PATH_EFFICIENCY_OPS), op))
    val = sig.get("value")
    lo, hi = PATH_EFFICIENCY_RANGE
    if isinstance(val, bool) or not isinstance(val, (int, float)) or not (lo <= float(val) <= hi):
        errors.append("path_efficiency value must be a number in [-1, 1] (got %r)" % (val,))
    if "window" in sig:
        win = sig.get("window")
        if isinstance(win, bool) or not isinstance(win, int) or win < 2:
            errors.append("path_efficiency window must be an int >= 2 (got %r)" % (win,))
    unknown = set(sig) - {"type", "op", "value", "window"}
    if unknown:
        errors.append("path_efficiency signal has unknown field(s): %s" % sorted(unknown))
    return errors


def _validate_close_slope_signal(sig):
    """Errors for a `close_slope` signal: least-squares slope of the closes in ATR units per bar.

    Closed shape: an `op` from the four comparison operators, a numeric `value`
    (any number: the slope is unbounded in ATR units, though it is small in
    practice), and an optional int `window` >= 2 (default 20); no other fields.
    """
    errors = []
    op = sig.get("op")
    if op not in CLOSE_SLOPE_OPS:
        errors.append("close_slope op must be one of %s (got %r)"
                      % (", ".join(CLOSE_SLOPE_OPS), op))
    val = sig.get("value")
    if isinstance(val, bool) or not isinstance(val, (int, float)):
        errors.append("close_slope value must be numeric (got %r)" % (val,))
    if "window" in sig:
        win = sig.get("window")
        if isinstance(win, bool) or not isinstance(win, int) or win < 2:
            errors.append("close_slope window must be an int >= 2 (got %r)" % (win,))
    unknown = set(sig) - {"type", "op", "value", "window"}
    if unknown:
        errors.append("close_slope signal has unknown field(s): %s" % sorted(unknown))
    return errors


def _validate_range_position_signal(sig):
    """Errors for a `range_position` signal: the close's position inside the window's envelope.

    Closed shape: an `op` from the four comparison operators, a numeric `value`
    in [0, 1] (the position is a fraction of the envelope, so a threshold
    outside [0, 1] is meaningless rather than merely loose), and an optional int
    `window` >= 2 (default 20); no other fields.
    """
    errors = []
    op = sig.get("op")
    if op not in RANGE_POSITION_OPS:
        errors.append("range_position op must be one of %s (got %r)"
                      % (", ".join(RANGE_POSITION_OPS), op))
    val = sig.get("value")
    lo, hi = RANGE_POSITION_RANGE
    if isinstance(val, bool) or not isinstance(val, (int, float)) or not (lo <= float(val) <= hi):
        errors.append("range_position value must be a number in [0, 1] (got %r)" % (val,))
    if "window" in sig:
        win = sig.get("window")
        if isinstance(win, bool) or not isinstance(win, int) or win < 2:
            errors.append("range_position window must be an int >= 2 (got %r)" % (win,))
    unknown = set(sig) - {"type", "op", "value", "window"}
    if unknown:
        errors.append("range_position signal has unknown field(s): %s" % sorted(unknown))
    return errors


def _event_qualifier_passes(signal, bars, i):
    """Evaluate the optional qualifier of an `event` signal at bar i.

    The threshold is a MEDIAN over the trailing window that EXCLUDES bar i, so
    the comparison is made against data that was already printed when the bar
    closed. A qualifier that names a window with no room behind it fails: there
    is no median to compare against, and treating that as a fire would invent a
    signal out of nothing.
    """
    vol_ratio = signal.get("volume_ratio")
    range_ratio = signal.get("range_ratio")
    if vol_ratio is None and range_ratio is None:
        return True
    if vol_ratio is not None:
        window = int(signal.get("volume_window", 20) or 20)
        if i < window:
            return False
        med = _trailing_median([b["volume"] for b in bars[:i]], window)
        if not med:
            return False
        if bars[i]["volume"] / med < vol_ratio:
            return False
    if range_ratio is not None:
        window = int(signal.get("range_window", 20) or 20)
        if i < window:
            return False
        trs = []
        for j in range(i - window, i):
            prev_close = bars[j - 1]["close"] if j > 0 else bars[j]["open"]
            trs.append(max(bars[j]["high"] - bars[j]["low"],
                           abs(bars[j]["high"] - prev_close),
                           abs(bars[j]["low"] - prev_close)))
        med = _trailing_median(trs, window)
        if not med:
            return False
        if (bars[i]["high"] - bars[i]["low"]) / med > range_ratio:
            return False
    return True


def _signal_label(signal):
    """The signal rendered as an author wrote it: `indicator RSI(2) < 15`.

    A field the entry got wrong is rendered as the raw value: the notice must not
    raise on an entry that has a separate shape error next to it.
    """
    value = signal.get("value")
    shown = ("%g" % value) if isinstance(value, (int, float)) \
        and not isinstance(value, bool) else "%r" % (value,)
    op = signal.get("op")
    if signal.get("type") == "indicator":
        win = signal.get("window", 14)
        win_text = str(win) if isinstance(win, int) and not isinstance(win, bool) \
            else "%r" % (win,)
        return "indicator %s(%s) %s %s" % (signal.get("name"), win_text, op, shown)
    if signal.get("type") == "event":
        parts = ["event %s" % signal.get("kind")]
        if signal.get("volume_ratio") is not None:
            parts.append("volume_ratio >= %g" % signal["volume_ratio"])
        if signal.get("range_ratio") is not None:
            parts.append("range_ratio <= %g" % signal["range_ratio"])
        return " ".join(parts)
    if signal.get("type") == "streak":
        cond = signal.get("condition") if isinstance(signal.get("condition"), Mapping) else {}
        b = signal.get("bars")
        bars_txt = ("%g" % b) if isinstance(b, (int, float)) and not isinstance(b, bool) else "%r" % (b,)
        inner = _inner_signal_text(cond)
        return "streak (%s) bars %s %s" % (inner or "?", bars_txt,
                                             signal.get("direction", "either"))
    if signal.get("type") == "bar_strength":
        return "bar_strength %s %s" % (op, shown)
    if signal.get("type") == "gap":
        ref = signal.get("reference", "prev_close")
        suffix = "" if ref == "prev_close" else " vs %s" % ref
        return "gap %s %s%s" % (op, shown, suffix)
    if signal.get("type") == "gap_reclaim":
        mg = signal.get("min_gap")
        mg_txt = ("%g" % mg) if isinstance(mg, (int, float)) and not isinstance(mg, bool) \
            else "%r" % (mg,)
        return "gap_reclaim %s min_gap %s" % (signal.get("direction"), mg_txt)
    if signal.get("type") == "funding_acceleration":
        return "funding_acceleration %s %s" % (op, shown)
    if signal.get("type") == "relative_volume":
        win = signal.get("window", RELATIVE_VOLUME_DEFAULT_WINDOW)
        win_txt = str(win) if isinstance(win, int) and not isinstance(win, bool) \
            else "%r" % (win,)
        return "relative_volume(%s) %s %s" % (win_txt, op, shown)
    if signal.get("type") == "failed_breakout":
        look = signal.get("lookback")
        look_txt = str(look) if isinstance(look, int) and not isinstance(look, bool) \
            else "%r" % (look,)
        buf = signal.get("buffer_atr", 0)
        buf_txt = ("%g" % buf) if isinstance(buf, (int, float)) and not isinstance(buf, bool) \
            else "%r" % (buf,)
        return "failed_breakout lookback %s buffer %s ATR" % (look_txt, buf_txt)
    if signal.get("type") == "path_efficiency":
        win = signal.get("window", PATH_EFFICIENCY_DEFAULT_WINDOW)
        win_txt = str(win) if isinstance(win, int) and not isinstance(win, bool) \
            else "%r" % (win,)
        return "path_efficiency(%s) %s %s" % (win_txt, op, shown)
    if signal.get("type") == "range_position":
        win = signal.get("window", RANGE_POSITION_DEFAULT_WINDOW)
        win_txt = str(win) if isinstance(win, int) and not isinstance(win, bool) \
            else "%r" % (win,)
        return "range_position(%s) %s %s" % (win_txt, op, shown)
    if signal.get("type") == "close_slope":
        win = signal.get("window", CLOSE_SLOPE_DEFAULT_WINDOW)
        win_txt = str(win) if isinstance(win, int) and not isinstance(win, bool) \
            else "%r" % (win,)
        return "close_slope(%s) %s %s" % (win_txt, op, shown)
    return "carry %s %s %s" % (signal.get("metric"), op, shown)


def _inner_signal_text(cond):
    """A streak's inner condition in the vocabulary's own words.

    Reuses ``_signal_label`` for the types it already renders (indicator, event,
    streak) and renders the three directional types here, so a streak of a
    breakout or a candlestick set never prints as a `carry`.
    """
    stype = cond.get("type")
    if stype in ("indicator", "event", "streak", "bar_strength", "gap", "gap_reclaim",
                  "funding_acceleration", "relative_volume", "failed_breakout",
                  "path_efficiency", "range_position", "close_slope"):
        return _signal_label(cond)
    if stype == "breakout":
        return "breakout lookback %s buffer %s ATR" % (
            cond.get("lookback"), ("%g" % cond.get("buffer_atr", 0) or 0)
            if isinstance(cond.get("buffer_atr", 0), (int, float))
            and not isinstance(cond.get("buffer_atr", 0), bool) else "%r" % (cond.get("buffer_atr"),))
    if stype == "cross":
        return "cross %s %s/%s" % (cond.get("kind"), cond.get("fast"), cond.get("slow"))
    if stype == "candlestick":
        return "candlestick %s min_count %s" % (
            "+".join(str(p) for p in (cond.get("patterns") or [])), cond.get("min_count", 1))
    if stype == "carry":
        return _signal_label(cond)
    return str(stype or "?")


def _comparison_leaf(signal):
    """The comparison signal at the heart of ``signal``: itself, or a streak's condition.

    A ``streak`` over an indicator or a carry is a comparison in every sense the
    notices care about -- its op and side pair already trades the reading, so the
    misnamed-fade notice must be able to judge it, and read the SAME words for it.
    """
    if isinstance(signal, Mapping) and signal.get("type") == "streak":
        return _comparison_leaf(signal.get("condition"))
    return signal


def _reading_text(signal, implied):
    """How the signal's op-named reading is described: `an oversold print`."""
    signal = _comparison_leaf(signal) or {}
    if signal.get("type") == "indicator":
        kind = signal.get("name")
    elif signal.get("type") == "bar_strength":
        kind = "bar_strength"
    elif signal.get("type") == "gap":
        kind = "gap"
    elif signal.get("type") == "gap_reclaim":
        kind = "gap_reclaim"
    elif signal.get("type") == "funding_acceleration":
        kind = "funding_acceleration"
    elif signal.get("type") == "relative_volume":
        kind = "relative_volume"
    elif signal.get("type") == "path_efficiency":
        kind = "path_efficiency"
    elif signal.get("type") == "range_position":
        kind = "range_position"
    elif signal.get("type") == "close_slope":
        kind = "close_slope"
    else:
        kind = "carry"
    return READING_TEXT.get(kind, GENERIC_READING)[implied]


def _is_comparison(signal):
    """True for the signal types that compare a number to a threshold."""
    leaf = _comparison_leaf(signal)
    return isinstance(leaf, Mapping) and leaf.get("type") in ("indicator", "carry",
                                                              "bar_strength", "gap",
                                                              "funding_acceleration",
                                                              "relative_volume",
                                                              "path_efficiency",
                                                              "range_position",
                                                              "close_slope")


def _is_side_blind(signal):
    """True for the signal types that fire on the same bars whichever side is declared.

    `indicator` and `carry` compare a number to a threshold, so `side` cannot
    gate them. `event` and `bar_strength` are side-blind for the same reason: the
    calendar event and its qualifier, and the bar's close location, are properties
    of the bar, not of a direction, so `side` picks the trade direction only. A `streak` inherits side-blindness from its inner
    condition: when that condition is itself side-blind (indicator, carry,
    event, bar_strength), the whole streak fires on the same bars for LONG and SHORT, so
    `side` again only picks the trade direction.
    """
    if signal.get("type") == "streak":
        cond = signal.get("condition")
        return isinstance(cond, Mapping) and _is_side_blind(cond)
    return isinstance(signal, Mapping) and signal.get("type") in ("indicator", "carry", "event",
                                                                   "bar_strength", "gap",
                                                                   "gap_reclaim",
                                                                   "funding_acceleration",
                                                                   "relative_volume",
                                                                   "path_efficiency",
                                                                   "range_position",
                                                                   "close_slope")


def side_inert_notice(entry):
    """The notice for an entry whose signal ignores `side`, else None.

    Emitted for every `indicator`, `carry`, `event`, `bar_strength` and side-blind `streak`
    entry: those fire on the same bars whichever side is declared, so `side`
    sets the trade direction only. A reader who trusts the rule's name to
    describe its mechanism is reading a claim the rule never made.
    """
    signal = entry.get("signal")
    if not _is_side_blind(signal):
        return None
    return ("%s %s - side is inert: this rule fires on the same bars for LONG and "
            "SHORT, so `side` picks the trade direction only and the name cannot "
            "be trusted to describe the mechanism" % (
                WARN_DIRECTION_PREFIX, _signal_label(signal)))


def _names_a_fade(entry):
    """True when the entry's own naming claims a fade."""
    text = "%s %s" % (entry.get("entry_id") or "", entry.get("hypothesis_id") or "")
    return "fade" in text.lower()


def misnamed_fade_notice(entry):
    """The sharper notice for a `fade`-named rule that resolves to continuation.

    `<`/`<=` with SHORT and `>`/`>=` with LONG sell the reading or buy it exactly
    as it points -- a short of an oversold print is a continuation short. That is
    the one naming claim the op/side pair can prove wrong, so it is reported on
    its own; the other op/side pairs are coherent rules under a different name
    and get only the inert-side notice.

    Only a comparison signal can trip it: an `event` signal carries no `op`, so
    there is no direction for a name to contradict. A `streak` over a comparison
    (an indicator or carry) is judged by its inner condition's op.
    """
    signal = entry.get("signal")
    if not _is_comparison(signal) or not _names_a_fade(entry):
        return None
    side = entry.get("side")
    if CONTINUATION_SIDE.get(_comparison_leaf(signal).get("op")) != side:
        return None
    return ("%s %s with side %s is a continuation, not a fade: the rule trades "
            "%s in the direction it points, so the name misdescribes it" % (
                WARN_DIRECTION_PREFIX, _signal_label(signal), side,
                _reading_text(signal, signal_implied_side(signal))))


def _filter_passes(filt, breadth, i):
    """Evaluate a validated filter at bar index i (False when breadth is None)."""
    v = breadth[i]
    if v is None:
        return False
    target = filt["value"]
    return {"<": v < target, "<=": v <= target,
            ">": v > target, ">=": v >= target}[filt["op"]]


def _signal_fires(signal, bars, i, side=None):
    """True when the entry's signal fires at bar i.

    ``side`` selects the direction for `breakout` and `cross`, which read a
    level and can break either way. `indicator` and `carry` are comparisons
    against a fixed threshold and ignore it: the same bar fires for either
    side, which is why validate_entry reports every such rule as side-blind
    (see ``side_inert_notice``).
    """
    stype = signal.get("type")
    if stype == "candlestick":
        hits = sum(1 for p in signal.get("patterns", [])
                   if indicators.pattern_fires(p, bars, i))
        return hits >= int(signal.get("min_count", 1))
    if stype == "indicator":
        name, window = signal.get("name"), int(signal.get("window", 14))
        closes = [b["close"] for b in bars]
        if name == "RSI":
            series = indicators.rsi(closes, window)
        elif name == "SMA":
            series = indicators.sma(closes, window)
        elif name == "EMA":
            series = indicators.ema(closes, window)
        else:  # ATR
            series = indicators.atr(bars, window)
        v = series[i]
        if v is None:
            return False
        target = signal.get("value")
        op = signal.get("op")
        return {"<": v < target, "<=": v <= target,
                ">": v > target, ">=": v >= target}[op]
    if stype == "breakout":
        look = int(signal.get("lookback", 20))
        if i < look:
            return False
        highs = [b["high"] for b in bars[i - look:i]]
        lows = [b["low"] for b in bars[i - look:i]]
        buf = float(signal.get("buffer_atr", 0) or 0.0)
        pad = 0.0
        if buf:
            a = indicators.atr(bars, 14)[i]
            if a is None or a <= 0:
                return False
            pad = buf * a
        up = bars[i]["close"] > max(highs) + pad
        down = bars[i]["close"] < min(lows) - pad
        if side == "LONG":
            return up
        if side == "SHORT":
            return down
        return up or down
    if stype == "failed_breakout":
        look = int(signal.get("lookback", 20))
        if i < look:
            return False
        highs = [b["high"] for b in bars[i - look:i]]
        lows = [b["low"] for b in bars[i - look:i]]
        buf = float(signal.get("buffer_atr", 0) or 0.0)
        pad = 0.0
        if buf:
            a = indicators.atr(bars, 14)[i]
            if a is None or a <= 0:
                return False
            pad = buf * a
        top = max(highs)
        bottom = min(lows)
        up = bars[i]["high"] > top + pad and bars[i]["close"] < top
        down = bars[i]["low"] < bottom - pad and bars[i]["close"] > bottom
        if side == "LONG":
            return down
        if side == "SHORT":
            return up
        return up or down
    if stype == "cross":
        closes = [b["close"] for b in bars]
        fn = indicators.sma if signal.get("kind") == "SMA" else indicators.ema
        fast = fn(closes, int(signal["fast"]))
        slow = fn(closes, int(signal["slow"]))
        if i < 1 or fast[i] is None or slow[i] is None or fast[i - 1] is None or slow[i - 1] is None:
            return False
        up = fast[i - 1] <= slow[i - 1] and fast[i] > slow[i]
        down = fast[i - 1] >= slow[i - 1] and fast[i] < slow[i]
        if side == "LONG":
            return up
        if side == "SHORT":
            return down
        return up
    if stype == "carry":
        v = bars[i].get("funding_8h_bps")
        if v is None:
            return False
        target = signal.get("value")
        op = signal.get("op")
        return {"<": v < target, "<=": v <= target,
                ">": v > target, ">=": v >= target}[op]
    if stype == "event":
        if not _is_event_bar(bars[i], signal.get("kind")):
            return False
        return _event_qualifier_passes(signal, bars, i)
    if stype == "bar_strength":
        b = bars[i]
        rng = b["high"] - b["low"]
        if rng <= 0:
            return False
        v = (b["close"] - b["low"]) / rng
        target = signal.get("value")
        op = signal.get("op")
        return {"<": v < target, "<=": v <= target,
                ">": v > target, ">=": v >= target}[op]
    if stype == "gap":
        if i < 1 or i >= len(bars):
            return False
        prev = bars[i - 1]
        cur = bars[i]
        ref_key = {"prev_close": "close", "prev_high": "high",
                    "prev_low": "low"}[signal.get("reference", "prev_close")]
        ref = prev.get(ref_key)
        opn = cur.get("open")
        if ref is None or opn is None or ref <= 0:
            return False
        v = (opn - ref) / abs(ref)
        target = signal.get("value")
        op = signal.get("op")
        return {"<": v < target, "<=": v <= target,
                ">": v > target, ">=": v >= target}[op]
    if stype == "gap_reclaim":
        if i < 1 or i >= len(bars):
            return False
        prev = bars[i - 1]
        cur = bars[i]
        ref = prev.get("close")
        opn = cur.get("open")
        cls_ = cur.get("close")
        if ref is None or opn is None or cls_ is None or ref <= 0:
            return False
        min_gap = signal.get("min_gap")
        if not isinstance(min_gap, (int, float)) or isinstance(min_gap, bool):
            return False
        direction = signal.get("direction")
        if direction == "down":
            return opn <= ref * (1.0 - min_gap) and cls_ >= ref
        if direction == "up":
            return opn >= ref * (1.0 + min_gap) and cls_ <= ref
        return False
    if stype == "funding_acceleration":
        if i < 1 or i >= len(bars):
            return False
        cur = bars[i].get("funding_8h_bps")
        prev = bars[i - 1].get("funding_8h_bps")
        if cur is None or prev is None:
            return False
        target = signal.get("value")
        op = signal.get("op")
        v = cur - prev
        return {"<": v < target, "<=": v <= target,
                ">": v > target, ">=": v >= target}[op]
    if stype == "relative_volume":
        window = int(signal.get("window", RELATIVE_VOLUME_DEFAULT_WINDOW))
        if i < window:
            return False
        vol = bars[i].get("volume")
        if vol is None or vol <= 0:
            return False
        vols = []
        j = i - 1
        while j >= 0 and len(vols) < window:
            vj = bars[j].get("volume")
            if vj is not None and vj > 0:
                vols.append(vj)
            j -= 1
        if len(vols) < window:
            return False
        med = _trailing_median(vols, window)
        if not med or med <= 0:
            return False
        v = vol / med
        target = signal.get("value")
        op = signal.get("op")
        return {"<": v < target, "<=": v <= target,
                ">": v > target, ">=": v >= target}[op]
    if stype == "path_efficiency":
        window = int(signal.get("window", PATH_EFFICIENCY_DEFAULT_WINDOW))
        if i < window:
            return False
        c0 = bars[i - window].get("close")
        c1 = bars[i].get("close")
        if c0 is None or c1 is None:
            return False
        path = 0.0
        for j in range(i - window + 1, i + 1):
            prev = bars[j - 1].get("close")
            cur = bars[j].get("close")
            if prev is None or cur is None:
                return False
            path += abs(cur - prev)
        if path <= 0:
            return False
        v = (c1 - c0) / path
        target = signal.get("value")
        op = signal.get("op")
        return {"<": v < target, "<=": v <= target,
                ">": v > target, ">=": v >= target}[op]
    if stype == "close_slope":
        window = int(signal.get("window", CLOSE_SLOPE_DEFAULT_WINDOW))
        if i < window - 1:
            return False
        a = indicators.atr(bars, 14)[i]
        if a is None or a <= 0:
            return False
        xs = list(range(window))
        ys = []
        for j in range(i - window + 1, i + 1):
            c = bars[j].get("close")
            if c is None:
                return False
            ys.append(c)
        mx = (window - 1) / 2.0
        my = sum(ys) / window
        num = sum((xs[k] - mx) * (ys[k] - my) for k in range(window))
        den = sum((xs[k] - mx) ** 2 for k in range(window))
        if den <= 0:
            return False
        v = (num / den) / a
        target = signal.get("value")
        op = signal.get("op")
        return {"<": v < target, "<=": v <= target,
                ">": v > target, ">=": v >= target}[op]
    if stype == "range_position":
        window = int(signal.get("window", RANGE_POSITION_DEFAULT_WINDOW))
        if i < window - 1:
            return False
        hi = lo = None
        for j in range(i - window + 1, i + 1):
            h = bars[j].get("high")
            l = bars[j].get("low")
            if h is None or l is None:
                return False
            hi = h if hi is None or h > hi else hi
            lo = l if lo is None or l < lo else lo
        c = bars[i].get("close")
        if c is None or hi == lo:
            return False
        v = (c - lo) / (hi - lo)
        target = signal.get("value")
        op = signal.get("op")
        return {"<": v < target, "<=": v <= target,
                ">": v > target, ">=": v >= target}[op]
    if stype == "streak":
        condition = signal.get("condition")
        if not isinstance(condition, dict):
            return False
        bars_required = signal.get("bars")
        if not isinstance(bars_required, int) or isinstance(bars_required, bool) or bars_required < 2:
            return False
        direction = signal.get("direction", "either")
        if direction not in STREAK_DIRECTIONS:
            return False
        if i < bars_required - 1:
            return False
        # Evaluate each bar in the streak window, oldest to newest, all bars <= i.
        held = []
        for offset in range(bars_required - 1, -1, -1):
            held.append(_signal_fires(condition, bars, i - offset, side))
        if direction == "either":
            return all(held)
        if direction == "same":
            return all(h == held[0] for h in held)
        # flip: the `bars`-1 older bars fired and the newest did not.
        return all(held[:-1]) and not held[-1]
    return False

def signal_fire_rate(entry, bars):
    """Share of ``bars`` on which the entry's signal fires; None when it cannot be read.

    This is the one definition of "how often does this rule fire" in the repo:
    the dashboard row, the per-class row and the per-class ranking all read it,
    so a rule is never an always-on market proxy on one page and a timing
    signal on another. It is the raw signal share, so it can be read before the
    rule's filters and entry logic are applied and it does not depend on
    whether any trade resolved.

    A signal the engine cannot evaluate raises rather than counting as "did not
    fire": a rate of 0 from an unreadable signal would read as a rare signal.
    """
    if not bars:
        return None
    fired = 0
    for i in range(len(bars)):
        if _signal_fires(entry["signal"], bars, i, side=entry.get("side")):
            fired += 1
    return fired / len(bars)


def _exit_levels(exit_rule, entry_px, side, atr):
    """(tp, sl, time_stop) for one position: the bracket replay() enforces."""
    if "tp_atr" in exit_rule:
        tp = entry_px + side * exit_rule["tp_atr"] * atr
    else:
        tp = entry_px * (1.0 + side * exit_rule["tp_pct"] / 100.0)
    if "sl_atr" in exit_rule:
        sl = entry_px - side * exit_rule["sl_atr"] * atr
    else:
        sl = entry_px * (1.0 - side * exit_rule["sl_pct"] / 100.0)
    time_stop = max(1, int(exit_rule.get("time_stop_bars", 10) or 1))
    return tp, sl, time_stop


def _resolve_exit(bars, entry_idx, side, tp, sl, time_stop):
    """(exit_idx, exit_px, reason) for a position open from ``entry_idx``.

    Stop-first precedence when both levels sit inside one bar, a bar that
    opens beyond the stop fills at its open (worse than the stop), and the
    time stop closes at the first trusted close at or after the limit.
    """
    n = len(bars)
    for j in range(entry_idx, min(entry_idx + time_stop, n)):
        b = bars[j]
        hit_sl = (b["low"] <= sl) if side > 0 else (b["high"] >= sl)
        hit_tp = (b["high"] >= tp) if side > 0 else (b["low"] <= tp)
        if hit_sl:
            sl_px = sl
            if side > 0 and b["open"] < sl:
                sl_px = b["open"]
            elif side < 0 and b["open"] > sl:
                sl_px = b["open"]
            return j, sl_px, "SL"
        if hit_tp:
            return j, tp, "TP"
    exit_idx = min(entry_idx + time_stop - 1, n - 1)
    while exit_idx + 1 < n and untrusted_bar(bars[exit_idx]):
        exit_idx += 1
    return exit_idx, bars[exit_idx]["close"], "TIME"


def exit_outcomes(bars, exit_rule, start_bar=0):
    """Gross returns of random-side entries held under ``exit_rule``.

    One value per (bar, side): enter at the next trusted bar's open, leave when
    the rule's TP/SL (ATR or %) or time stop closes the position, with the
    same mechanics as replay() (stop-first in one bar, a gap through the stop
    fills at the open, the time stop waits for a trusted close). A pick whose
    entry bar opens beyond its stop is void, as in replay(). Returns fractions
    (0.01 = 1%), gross of cost. This is the return pool the luck null draws
    from, so the zero-skill null carries the row's own exit geometry instead
    of a one-bar hold.
    """
    start = max(int(start_bar), 15)
    n = len(bars)
    atr_series = indicators.atr(bars, 14)
    out = []
    for i in range(start, n - 1):
        a = atr_series[i]
        if a is None or a <= 0:
            continue
        entry_idx = i + 1
        if untrusted_bar(bars[entry_idx]):
            continue
        entry_px = bars[entry_idx]["open"]
        if entry_px <= 0:
            continue
        for side in (1.0, -1.0):
            tp, sl, time_stop = _exit_levels(exit_rule, entry_px, side, a)
            if side > 0 and entry_px <= sl:
                continue
            if side < 0 and entry_px >= sl:
                continue
            _idx, exit_px, _reason = _resolve_exit(bars, entry_idx, side, tp, sl, time_stop)
            out.append(side * (exit_px - entry_px) / entry_px)
    return out


def replay(entry, bars, start_bar=0, cost_bps=0.0, *, market=None):
    """Replay one entry's rule over bars[start_bar:].

    Returns a list of closed trades: dicts with entry_idx, exit_idx,
    entry_px, exit_px, net_pct, exit_reason, plus two reference returns:

      gross_pct - the STRATEGY's own return before cost, i.e. its actual
                  fill prices (entry_px -> exit_px). Not a benchmark: it
                  embeds the strategy's entry and exit, so net_pct is
                  simply gross_pct minus cost.
      bh_pct    - a direction-matched PASSIVE hold over the identical
                  window, marked at the market: entry bar OPEN to exit bar
                  CLOSE, gross of cost. This is the buy-and-hold baseline.
                  It differs from gross_pct because the strategy may fill
                  away from the open (limit/stop) and may leave early at a
                  TP/SL level rather than the window's closing price.

    ``market`` is the optional {symbol: bars} mapping for cross-symbol filters.
    It is required only when the entry carries a "filter": an entry without one
    ignores it and replays exactly as before. A filter with missing market
    context raises ValueError rather than being silently dropped.
    """
    signal = entry["signal"]
    side = 1.0 if entry["side"] == "LONG" else -1.0
    exit_rule = entry["exit_rule"]
    erule = parse_entry_rule(entry.get("entry_rule") or "next bar open")
    filt = entry.get("filter")
    breadth = None
    if filt is not None:
        ferrs = validate_filter(filt)
        if ferrs:
            raise ValueError("invalid filter in entry %r: %s"
                             % (entry.get("entry_id"), "; ".join(ferrs)))
        if market is None:
            raise ValueError("entry %r has a filter but engine.replay() was called "
                             "without market context (pass market={symbol: bars})"
                             % (entry.get("entry_id"),))
        breadth = breadth_series(bars, market, int(filt["window"]))
    atr_series = indicators.atr(bars, 14)
    trades = []
    i = max(start_bar, 15)
    n = len(bars)
    while i < n - 1:
        if not _signal_fires(signal, bars, i, side=entry["side"]):
            i += 1
            continue
        # The filter is read at the signal bar i (the same bar the signal is
        # evaluated on), never at the entry bar i+1 - no look-ahead.
        if filt is not None and not _filter_passes(filt, breadth, i):
            i += 1
            continue
        sig_bar = bars[i]
        a = atr_series[i]
        if a is None or a <= 0:
            i += 1
            continue

        # ---- resolve the entry per the parsed grammar -------------------
        ref_px = {"signal close": sig_bar["close"],
                  "signal high": sig_bar["high"],
                  "signal low": sig_bar["low"]}.get(erule.get("ref"), sig_bar["close"])
        entry_idx, entry_px = None, None
        if erule["kind"] == "market":
            # Never fill on an untrusted bar (a padded non-session bar, or a thin
            # near-zero-volume bar): nothing traded at that price, so the fill
            # waits for the next real bar's open.
            entry_idx = i + 1
            while entry_idx < n and untrusted_bar(bars[entry_idx]):
                entry_idx += 1
            if entry_idx < n:
                entry_px = bars[entry_idx]["open"]
            else:
                entry_idx = None  # only padded bars follow: no real fill exists
        else:
            off = erule["offset"] * (a if erule["unit"] == "atr" else ref_px / 100.0)
            sign = 1.0 if erule["direction"] == "above" else -1.0
            target = ref_px + sign * off
            gtc = erule.get("gtc_bars") or 1
            for j in range(i + 1, min(i + 1 + gtc, n)):
                b = bars[j]
                # no order fills on an untrusted bar: its high/low are not
                # prices anything traded at
                if untrusted_bar(b):
                    continue
                if erule["kind"] == "limit":
                    # buy limit fills when price trades at or below target;
                    # sell limit fills when price trades at or above target
                    if side > 0 and b["low"] <= target:
                        entry_idx, entry_px = j, min(target, b["open"])
                        break
                    if side < 0 and b["high"] >= target:
                        entry_idx, entry_px = j, max(target, b["open"])
                        break
                else:  # stop entry
                    # buy stop fills at or above target; sell stop at or below
                    if side > 0 and b["high"] >= target:
                        entry_idx, entry_px = j, max(target, b["open"])
                        break
                    if side < 0 and b["low"] <= target:
                        entry_idx, entry_px = j, min(target, b["open"])
                        break
        if entry_idx is None or entry_idx >= n:
            i += 1
            continue

        tp, sl, time_stop = _exit_levels(exit_rule, entry_px, side, a)

        # invalidation (no look-ahead): if the entry bar OPENS beyond the stop we
        # would fill at the open, worse than the stop - the pick is void. Using the
        # bar low/high would be look-ahead (feedback: pi 2026-12-19 sec 94).
        if side > 0 and bars[entry_idx]["open"] <= sl:
            i += 1
            continue
        if side < 0 and bars[entry_idx]["open"] >= sl:
            i += 1
            continue

        exit_idx, exit_px, reason = _resolve_exit(bars, entry_idx, side, tp, sl, time_stop)

        gross = side * (exit_px - entry_px) / entry_px * 100.0
        net = gross - cost_bps / 100.0
        # Passive buy-and-hold over the identical window, marked at the market
        # (entry bar open -> exit bar close), gross of cost. Costs are applied
        # by the caller so strategy and baseline are compared net vs net.
        bh_open = bars[entry_idx]["open"]
        bh = (side * (bars[exit_idx]["close"] - bh_open) / bh_open * 100.0
              if bh_open > 0 else None)
        trades.append({
            "entry_idx": entry_idx,
            "exit_idx": exit_idx,
            "entry_ts": bars[entry_idx]["ts"],
            "exit_ts": bars[exit_idx]["ts"],
            "entry_px": entry_px,
            "exit_px": exit_px,
            "net_pct": net,
            "exit_reason": reason,
            "gross_pct": gross,
            "bh_pct": bh,
        })
        i = exit_idx + 1
    return trades


# ------------------------------------------------------- intake report (replay)
def intake_report(entry, bars, cost_bps, market=None):
    """Replay one entry and report the defects that only a replay can see.

    ``validate_entry`` reads the file and the bars; it cannot see the trades, and
    the defects measured here are properties of the trade P&L, not of the rule's
    text. This function is the replay half of intake: it runs the
    entry through ``replay`` exactly as scoring would and returns both the
    measurements and the list of thresholds they breach. It changes nothing --
    no trade is dropped, no cost is adjusted, ``replay`` is called unchanged --
    so a caller can print it, gate a submission on it, or ignore it.

    Returns a dict:

    - ``n``: closed trades replayed.
    - ``mean_net_bp``: mean net return per trade, in bp, at ``cost_bps``.
    - ``top_trade_share``: the single largest gross P&L as a share of the total
      gross P&L, or None when that total is zero or negative. This is a share of
      GROSS, and the label is not decoration: measured, the EQUITY cell
      `omp-sw-cdl-msft-bull-reversal-long` has a best trade of 196.9 bp of
      288.0 bp gross = 68.4% (mean -2.1 -> -8.8 bp ex-top), while the MEMECOIN
      cell `omp-sw-cur-doge-carry-high-short` is 63.4% of NET read as
      best/total (62.5% by the ex-top measure documented below) but only 22.2%
      of gross. The two denominators rank the classes differently. It is only defined
      while the rule makes money overall: a share of a negative total is not a
      share of anything a reader can use, and reporting 0.0 there would say "no
      concentration" about exactly the rules where one print dominates.
      Measured example:
      `es-rsi3-70-short` has n=23, best trade +169.3 bp, total gross -258.0 bp;
      that is maximal concentration and the ratio has no honest value.
    - ``top_trade_share_of_abs``: ``top_gross / abs(total gross)``, the same
      question asked of the size of the result instead of its sign, so it is
      defined for a losing rule too. On a profitable rule it equals
      ``top_trade_share`` exactly; on a losing one it says how large the one good
      print is next to the loss the rule actually reports. `es-rsi3-70-short`:
      169.3 of -258.0 = 65.6%, flagged. Note why the denominator is the absolute
      TOTAL and not the sum of per-trade absolute grosses: for a rule whose total
      is zero or negative, the losing trades are by definition at least as large
      as the best win, so that variant can never exceed 0.5 and could never flag
      the case this measure exists for. The cost of the choice is that the number
      is not capped at 1 (cancelling trades can make it exceed total size); the
      flag is a threshold on it, so the reading "the best trade is at least half
      the result the rule reports" is unaffected.
    - ``mean_ex_top_bp``: mean net bp with that single best trade removed, i.e.
      what the rule earns on the trades that are not its outlier. The distance
      between this and ``mean_net_bp`` is the number the top-trade share is
      standing in for. A one-trade rule has no such average and reports 0.0,
      which makes its net share 100% by arithmetic -- that is why the
      concentration flag is guarded on ``MIN_TRADES_FOR_CONCENTRATION`` rather
      than on the share alone.
    - ``top_trade_share_of_net``: the same question against NET P&L,
      ``n*(mean_net - mean_ex_top) / (n*mean_net)`` = ``(best_net -
      mean_ex_top) / total_net``: how much of the net result the best trade
      supplies over and above what the other trades average, as a share of net.
      None when total net is zero or negative, for the same reason the gross share
      is. On a rule whose non-top trades average to nothing this is the literal
      ``best_net / total_net``; where they average a real amount it is smaller by
      that amount's share, which is the point -- a rule whose remaining trades are
      decent is not carried by one print even if that print is large. This is the
      measure the gross shares cannot stand in for: cost is charged per trade, so
      a rule can sit under the limit on both gross readings and still take most of
      its NET result from one print. Measured on `omp-sw-cur-doge-carry-high-short`
      (n=40, mean +33.5 bp net, best trade +848.8 bp, mean ex-top +12.6 bp):
      62.5% of net against 22.2% of gross. Exactly seven rules on the book sit
      under both gross limits and above the net one (n = 12 to 40): they are the
      false negatives only this reading sees.
    - ``signal_on_untrusted_share``: share of trades whose SIGNAL bar is an
      ``untrusted_bar`` (padded carry-forward or thin print). Threshold
      ``UNTRUSTED_SHARE_LIMIT`` (10%). Flagging on any hit at all was the first
      draft and it does not survive the book: 105 of the 512 replayable entries
      trip it (20.5%), and the reference case `omp-sw-rsi-clf-rsi2-oversold-long`
      is one of them at 4.3% -- a single trade out of 23, the base rate of a
      58-62 bar padded stretch in a 200-bar file, not a defect. 18 of the 105 have
      n <= 3, where one padded signal bar is >= 33% by construction. At 10% the
      flag keeps the 101 entries where a material share of the decisions is taken
      on a price nobody traded. Only four entries sit in the 0-10% band, and each
      of them takes one or two of 11-23 decisions on an untrusted bar (9.09%,
      4.35%, 6.67%, 9.09%): a padded stretch under a live rule, not a rule that
      reads a frozen price. The limit is where those two populations separate on
      this book, not a knob tuned to a count.
    - ``trigger_coverage``: share of usable bars the signal fires on, from the
      same 15-bar start ``replay`` uses. Threshold ``COVERAGE_LIMIT`` (40%): the
      measured FUTURES defect is 41.5% coverage, where an always-long control
      already earns most of the rule's return.
    - ``roll_spanning_trades``: trades whose life contains a ``roll_flag`` bar.
      Threshold: above zero, flagged. A roll bar is a contract switch on an
      unadjusted continuous series, not a price event; an exit marked across one
      is measured against a bookkeeping gap. Measured: 8 of the 40 trades in
      `omp-sw-cdl-es-bull-reversal-long` (and 9 of the 23 in `es-rsi3-70-short`,
      which earns -12.6 bp overall and +18.0 bp without them).
    - ``flags``: names of the breached thresholds, in a stable order:
      ``top_trade_concentration`` (any of ``top_trade_share``,
      ``top_trade_share_of_abs`` or ``top_trade_share_of_net`` above
      ``TOP_TRADE_LIMIT``, and only when ``n >= MIN_TRADES_FOR_CONCENTRATION``),
      ``signal_on_untrusted``, ``trigger_coverage``, ``roll_spanning``. The
      trade-count guard is not
      cosmetic: measured over the book, the concentration test without it flagged
      346 of the 512 replayable entries (67.6%), all 25 of the n=1 rules among
      them because a single trade is 100% of its own result, and 139 of the 189
      entries below n=5. Those are mostly the rows scoring already reports as
      INSUFFICIENT_N; the flag is meant to say "one print decides this rule",
      which needs a distribution to be a claim about. At n >= 5 it flags 207 of
      the 323 entries that have one, and all seven net-share cases above are
      inside that set.

    The ``kill_criterion`` floor is not read here: it is a required field
    (``REQUIRED_FIELDS``) and its wording is checked against the 534 filed
    criteria by `harness/tests/test_kill_criterion_gate.py`, which owns the
    "at least 30 forward trades at 2x cost" contract.

    ``market`` is passed straight to ``replay`` and is required only for an entry
    that carries a cross-symbol ``filter``. The signal bar of a trade is
    ``entry_idx - 1``: a limit or stop entry may fill several bars after the
    trigger, but the decision was still taken on the bar ``replay`` read the
    trigger on, which is the bar before the fill. That index is bounds-checked
    rather than clamped, so a trade whose signal bar falls outside the file is
    counted clean instead of being attributed to bar 0.
    """
    trades = replay(entry, bars, start_bar=0, cost_bps=cost_bps, market=market)
    nets = [t["net_pct"] * 100.0 for t in trades]
    gross = [t["gross_pct"] * 100.0 for t in trades]
    n = len(trades)

    mean_net = sum(nets) / n if n else 0.0
    gross_total = sum(gross)
    top_gross = max(gross) if gross else 0.0
    # Two measures, because a share of total gross is only meaningful while the
    # total is positive. A rule that lost money overall still concentrates: one
    # 169 bp win against 258 bp of losses is one print deciding the result, and
    # `top_share = 0.0` would report "no concentration" in exactly the case the
    # flag exists for. So the published gross-share is None when it is
    # undefined, and `top_share_of_abs` carries the same question on a scale the
    # sign of the total cannot erase.
    top_share = (top_gross / gross_total) if gross_total > 0 else None
    # The sign-independent reading: the size of the best trade against the size
    # of the result the rule reports. Equal to `top_share` whenever the rule made
    # money, defined whenever the result is non-zero at all. Deliberately NOT
    # `sum(abs(g) for g in gross)` as the denominator: when the total is zero or
    # negative the losses are at least as large as the best win by construction,
    # so that variant can never pass 0.5 and would be blind to precisely the
    # losing rules this measure exists for. abs(top_gross) because on a rule
    # where every trade loses the "best" trade is itself negative.
    top_share_of_abs = (abs(top_gross) / abs(gross_total)) if gross_total else 0.0
    mean_ex_top = ((sum(nets) - max(nets)) / (n - 1)) if n > 1 else 0.0
    # The net-denominator reading, and the one the gross measures cannot replace:
    # cost is charged per trade, so a rule whose GROSS share is modest can still
    # take most of its NET result from one print. Measured on
    # `omp-sw-cur-doge-carry-high-short` (n=40, mean +33.5 bp net): the best trade
    # is 62.5% of net and 22.3% of gross. Written as the ticket states it,
    # `n*(mean_net - mean_ex_top) / (n*mean_net)`, and guarded on a strictly
    # positive net for the same reason the gross share is: a share of a negative
    # total is not a share of anything a reader can use, and 0.0 there would
    # report "no concentration" about the rules where one print dominates.
    top_share_of_net = (((n * (mean_net - mean_ex_top)) / (n * mean_net))
                        if n and mean_net > 0 else None)

    # The signal bar of a trade is the bar before its entry bar: replay fills at
    # the next bar's open (or later, for a resting order) and always reads the
    # trigger on i, so a fill several bars later still names the same decision.
    # Bounds-checked, not clamped: an out-of-file index is not evidence of an
    # untrusted decision and must not be attributed to bar 0.
    untrusted_signals = sum(
        1 for t in trades
        if 0 <= t["entry_idx"] - 1 < len(bars)
        and untrusted_bar(bars[t["entry_idx"] - 1]))
    # The whole life of the trade, signal bar through exit bar inclusive: a roll
    # bar inside that window is one the exit was marked across.
    roll_spanning = sum(
        1 for t in trades
        if any(b.get("roll_flag") for b in bars[t["entry_idx"] - 1:t["exit_idx"] + 1]))

    sig = entry.get("signal")
    coverage = 0.0
    if isinstance(sig, dict) and bars:
        fires, _, evaluated = signal_scan(sig, bars, entry.get("side"))
        coverage = fires / evaluated if evaluated else 0.0

    # One test, on the measure that is defined for every rule: for a profitable
    # rule the two are identical, so this does not loosen or tighten the
    # published threshold, and for a losing one it is the only reading available.
    flags = []
    # All three readings, because each is blind to a shape the others catch: the
    # gross share is undefined when a rule loses overall, the absolute reading
    # cannot tell a real win from a losing rule's smallest loss, and the net share
    # is undefined when net is non-positive. Guarded on the trade count because a
    # one-trade rule is 100% concentrated by arithmetic, not by defect: without
    # the guard this flagged 346 of 512 entries, 25 of them n=1.
    if n >= MIN_TRADES_FOR_CONCENTRATION and max(
            [v for v in (top_share, top_share_of_abs, top_share_of_net)
             if v is not None] or [0.0]) > TOP_TRADE_LIMIT:
        flags.append("top_trade_concentration")
    untrusted_share = (untrusted_signals / n) if n else 0.0
    if untrusted_share > UNTRUSTED_SHARE_LIMIT:
        flags.append("signal_on_untrusted")
    if coverage > COVERAGE_LIMIT:
        flags.append("trigger_coverage")
    if roll_spanning:
        flags.append("roll_spanning")

    return {
        "n": n,
        "mean_net_bp": mean_net,
        "top_trade_share": top_share,
        "top_trade_share_of_abs": top_share_of_abs,
        "mean_ex_top_bp": mean_ex_top,
        "top_trade_share_of_net": top_share_of_net,
        "signal_on_untrusted_share": untrusted_share,
        "trigger_coverage": coverage,
        "roll_spanning_trades": roll_spanning,
        "flags": flags,
    }
