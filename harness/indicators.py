"""Indicator and candlestick pattern implementations used by the TCF-1 harness.

Pure functions over lists of bars: no I/O, no globals, no randomness.
A bar is a dict with keys: ts, open, high, low, close, volume.
"""
from __future__ import annotations

import math


# --------------------------------------------------------------------- helpers
def sma(values, window):
    return [None] * (window - 1) + [
        sum(values[i - window + 1:i + 1]) / window
        for i in range(window - 1, len(values))
    ]


def ema(values, window):
    out = [None] * len(values)
    if len(values) < window:
        return out
    k = 2.0 / (window + 1)
    out[window - 1] = sum(values[:window]) / window
    for i in range(window, len(values)):
        out[i] = values[i] * k + out[i - 1] * (1 - k)
    return out


def rsi(closes, window=14):
    out = [None] * len(closes)
    if len(closes) <= window:
        return out
    gains, losses = [], []
    for i in range(1, window + 1):
        d = closes[i] - closes[i - 1]
        gains.append(max(d, 0.0))
        losses.append(max(-d, 0.0))
    avg_g = sum(gains) / window
    avg_l = sum(losses) / window
    for i in range(window, len(closes)):
        if i > window:
            d = closes[i] - closes[i - 1]
            avg_g = (avg_g * (window - 1) + max(d, 0.0)) / window
            avg_l = (avg_l * (window - 1) + max(-d, 0.0)) / window
        if avg_l == 0:
            out[i] = 100.0
        else:
            rs = avg_g / avg_l
            out[i] = 100.0 - 100.0 / (1.0 + rs)
    return out


def true_range(bar, prev_close):
    if prev_close is None:
        return bar["high"] - bar["low"]
    return max(bar["high"] - bar["low"],
               abs(bar["high"] - prev_close),
               abs(bar["low"] - prev_close))


def atr(bars, window=14):
    out = [None] * len(bars)
    if len(bars) <= window:
        return out
    trs = []
    prev_close = None
    for b in bars:
        trs.append(true_range(b, prev_close))
        prev_close = b["close"]
    avg = sum(trs[1:window + 1]) / window
    out[window] = avg
    for i in range(window + 1, len(bars)):
        avg = (avg * (window - 1) + trs[i]) / window
        out[i] = avg
    return out


def rolling_max(values, window):
    return [None] * (window - 1) + [
        max(values[i - window + 1:i + 1]) for i in range(window - 1, len(values))
    ]


def rolling_min(values, window):
    return [None] * (window - 1) + [
        min(values[i - window + 1:i + 1]) for i in range(window - 1, len(values))
    ]


# ------------------------------------------------------- candlestick patterns
# Canonical TA-Lib-style definitions, evaluated one bar at a time.
def _body(b):
    return abs(b["close"] - b["open"])


def _range(b):
    return max(b["high"] - b["low"], 1e-12)


def _upper_shadow(b):
    return b["high"] - max(b["close"], b["open"])


def _lower_shadow(b):
    return min(b["close"], b["open"]) - b["low"]


def _is_bull(b):
    return b["close"] > b["open"]


def _is_bear(b):
    return b["close"] < b["open"]


def cdl_hammer(b):
    body = _body(b)
    return (body > 0 and _lower_shadow(b) >= 2.0 * body and _upper_shadow(b) <= body
            and _range(b) > 0)


def cdl_inverted_hammer(b):
    body = _body(b)
    return (body > 0 and _upper_shadow(b) >= 2.0 * body and _lower_shadow(b) <= body
            and _range(b) > 0)


def cdl_engulfing(bars, i):
    if i < 1:
        return False
    p, c = bars[i - 1], bars[i]
    return (_is_bear(p) and _is_bull(c)
            and c["close"] >= p["open"] and c["open"] <= p["close"]
            and _body(c) > _body(p))


def cdl_piercing(bars, i):
    if i < 1:
        return False
    p, c = bars[i - 1], bars[i]
    mid = (p["open"] + p["close"]) / 2.0
    return (_is_bear(p) and _is_bull(c) and c["open"] < p["close"]
            and c["close"] > mid and c["close"] < p["open"])


def cdl_morningstar(bars, i):
    if i < 2:
        return False
    a, b, c = bars[i - 2], bars[i - 1], bars[i]
    return (_is_bear(a) and _body(b) < _body(a) * 0.5
            and _is_bull(c) and c["close"] > (a["open"] + a["close"]) / 2.0)


def cdl_three_white_soldiers(bars, i):
    if i < 2:
        return False
    a, b, c = bars[i - 2], bars[i - 1], bars[i]
    return all(_is_bull(x) for x in (a, b, c)) and b["close"] > a["close"] and c["close"] > b["close"]


def cdl_harami(bars, i):
    if i < 1:
        return False
    p, c = bars[i - 1], bars[i]
    return (_body(p) > _body(c) > 0
            and max(c["open"], c["close"]) <= max(p["open"], p["close"])
            and min(c["open"], c["close"]) >= min(p["open"], p["close"]))


def cdl_dragonfly_doji(b):
    body = _body(b)
    return (body <= _range(b) * 0.1 and _lower_shadow(b) >= 2.0 * _range(b) * 0.3
            and _upper_shadow(b) <= _range(b) * 0.1)


def cdl_shooting_star(b):
    """Bearish shooting star - a bearish reversal pattern (used for SHORT entries).

    The mirror of the hammer: a long UPPER shadow with a small lower one.
    This used to test the lower shadow, which made it identical to
    cdl_hammer - so the "bearish" pattern fired on bullish bars.
    """
    body = _body(b)
    return (body > 0 and _upper_shadow(b) >= 2.0 * body and _lower_shadow(b) <= body
            and _range(b) > 0)

def cdl_evening_star(bars, i):
    """Bearish evening star - 3-bar bearish reversal (mirror of morning star).

    Day 1: bullish body. Day 2: small-bodied (gap optional). Day 3: bearish close
    below the midpoint of day 1's body. This is the canonical bearish counterpart
    of cdl_morningstar.
    """
    if i < 2:
        return False
    a, b, c = bars[i - 2], bars[i - 1], bars[i]
    return (_is_bull(a) and _body(b) < _body(a) * 0.5
            and _is_bear(c) and c["close"] < (a["open"] + a["close"]) / 2.0)

def cdl_tristar(bars, i):
    if i < 2:
        return False
    a, b, c = bars[i - 2], bars[i - 1], bars[i]
    def _doji(x):
        return _body(x) <= _range(x) * 0.1
    return _doji(a) and _doji(b) and _doji(c) and _is_bull(c)


CANDLE_PATTERNS = {
    "CDLHAMMER": lambda bars, i: cdl_hammer(bars[i]),
    "CDLINVERTEDHAMMER": lambda bars, i: cdl_inverted_hammer(bars[i]),
    "CDLENGULFING": cdl_engulfing,
    "CDLPIERCING": cdl_piercing,
    "CDLMORNINGSTAR": cdl_morningstar,
    "CDL3WHITESOLDIERS": cdl_three_white_soldiers,
    "CDLHARAMI": cdl_harami,
    "CDLDRAGONFLYDOJI": lambda bars, i: cdl_dragonfly_doji(bars[i]),
    "CDLTRISTAR": cdl_tristar,
    "CDLSHOOTINGSTAR": lambda bars, i: cdl_shooting_star(bars[i]),
    "CDLEVENINGSTAR": cdl_evening_star,
}


def pattern_fires(name, bars, i):
    fn = CANDLE_PATTERNS.get(name)
    if fn is None:
        raise ValueError("unknown candlestick pattern: %s" % name)
    return bool(fn(bars, i))
