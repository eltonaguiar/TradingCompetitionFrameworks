"""TCF-1 entry validator and rule replay engine.

Validates a submission JSON against the entry schema, then replays its rule on a
frozen bar snapshot. Deterministic: same entry + same bars = same result.

Paper only. No network, no order execution.
"""
from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping

from . import indicators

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
# that can fire on one (see seasons/FUT-1/README.md).
ROLL_SENSITIVE_SIGNALS = ("breakout", "cross")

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

WARN_PREFIXES = (WARN_PREFIX, WARN_DIRECTION_PREFIX)


def is_warning(item):
    """True for an intake notice (roll or direction), False for an error string."""
    return item.startswith(WARN_PREFIXES)


def errors(entry, **kwargs):
    """The findings that make an entry invalid: ``validate_entry`` minus the notices.

    The one call for "does this entry pass intake": notices are reports about a
    valid entry, so comparing ``validate_entry(...)`` to ``[]`` rejects every
    `indicator`/`carry` rule on a notice it was always meant to carry.
    """
    return [x for x in validate_entry(entry, **kwargs) if not is_warning(x)]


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

    if bars is not None and not errors and isinstance(sig, dict) \
            and sig.get("type") in ROLL_SENSITIVE_SIGNALS and roll_flagged(bars):
        errors.append("%s %s %s reads a price across bars on %s, whose bar file holds "
                      "%d roll_flag bar(s) (large overnight jumps of an unadjusted "
                      "continuous contract) and %d thin_flag bar(s) (volume under a "
                      "tenth of the median: not a real market); state in `why` that "
                      "the rule accepts that risk" % (
                          WARN_PREFIX, entry.get("side"), sig["type"], entry.get("symbol"),
                          sum(1 for b in bars if b.get("roll_flag")),
                          sum(1 for b in bars if b.get("thin_flag"))))
    return errors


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
}

# For an indicator whose name is not in that vocabulary: the shape error is
# reported separately, so the notice must still render.
GENERIC_READING = {"LONG": "a low value", "SHORT": "a high value"}


def signal_implied_side(signal):
    """The side a comparison signal's threshold implies: LONG for `<`, SHORT for `>`.

    Only `indicator` and `carry` are comparison signals -- candlestick, breakout
    and cross carry their own direction and are decided by the pattern or the
    price action, so they return None here.
    """
    if not isinstance(signal, Mapping):
        return None
    if signal.get("type") not in ("indicator", "carry"):
        return None
    return OP_IMPLIED_SIDE.get(signal.get("op"))


# The side an op/side pair has to land on to trade its reading as a continuation
# rather than a fade: `<` SHORT and `>` LONG both sell an oversold print or buy
# an overbought one, in the direction that reading points.
CONTINUATION_SIDE = {"<": "SHORT", "<=": "SHORT", ">": "LONG", ">=": "LONG"}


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
    return "carry %s %s %s" % (signal.get("metric"), op, shown)


def _reading_text(signal, implied):
    """How the signal's op-named reading is described: `an oversold print`."""
    kind = signal.get("name") if signal.get("type") == "indicator" else "carry"
    return READING_TEXT.get(kind, GENERIC_READING)[implied]


def _is_comparison(signal):
    """True for the signal types that compare a number to a threshold."""
    return isinstance(signal, Mapping) and signal.get("type") in ("indicator", "carry")


def side_inert_notice(entry):
    """The notice for an entry whose signal ignores `side`, else None.

    Emitted for every `indicator` and `carry` entry: those fire on the same bars
    whichever side is declared, so `side` sets the trade direction only. A reader
    who trusts the rule's name to describe its mechanism is reading a claim the
    rule never made.
    """
    signal = entry.get("signal")
    if not _is_comparison(signal):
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
    """
    signal = entry.get("signal")
    if not _is_comparison(signal) or not _names_a_fade(entry):
        return None
    side = entry.get("side")
    if CONTINUATION_SIDE.get(signal.get("op")) != side:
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

        if "tp_atr" in exit_rule:
            tp = entry_px + side * exit_rule["tp_atr"] * a
        else:
            tp = entry_px * (1.0 + side * exit_rule["tp_pct"] / 100.0)
        if "sl_atr" in exit_rule:
            sl = entry_px - side * exit_rule["sl_atr"] * a
        else:
            sl = entry_px * (1.0 - side * exit_rule["sl_pct"] / 100.0)
        time_stop = max(1, int(exit_rule.get("time_stop_bars", 10) or 1))

        # invalidation (no look-ahead): if the entry bar OPENS beyond the stop we
        # would fill at the open, worse than the stop - the pick is void. Using the
        # bar low/high would be look-ahead (feedback: pi 2026-12-19 sec 94).
        if side > 0 and bars[entry_idx]["open"] <= sl:
            i += 1
            continue
        if side < 0 and bars[entry_idx]["open"] >= sl:
            i += 1
            continue

        exit_idx, exit_px, reason = None, None, None
        for j in range(entry_idx, min(entry_idx + time_stop, n)):
            b = bars[j]
            hit_sl = (b["low"] <= sl) if side > 0 else (b["high"] >= sl)
            hit_tp = (b["high"] >= tp) if side > 0 else (b["low"] <= tp)
            # stop-first precedence when both are inside the same bar
            if hit_sl:
                # if the bar opens beyond the stop, the realistic fill is the
                # open (worse than the stop), never the stop price itself
                sl_px = sl
                if side > 0 and b["open"] < sl:
                    sl_px = b["open"]
                elif side < 0 and b["open"] > sl:
                    sl_px = b["open"]
                exit_idx, exit_px, reason = j, sl_px, "SL"
                break
            if hit_tp:
                exit_idx, exit_px, reason = j, tp, "TP"
                break
        if exit_idx is None:
            # The time limit ends the trade at a bar's close. An untrusted bar
            # (padded non-session, or thin near-zero volume) has no close the
            # market set, so the exit waits for the next real bar.
            exit_idx = min(entry_idx + time_stop - 1, n - 1)
            while exit_idx + 1 < n and untrusted_bar(bars[exit_idx]):
                exit_idx += 1
            exit_px, reason = bars[exit_idx]["close"], "TIME"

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
