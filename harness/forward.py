"""Forward bars: post-open bars appended beside an immutable frozen snapshot.

A season's snapshot under data/season-<SEASON>/ is immutable (freeze_snapshot.py
refuses to overwrite a manifest, COMPETITION_RULES.md s10). Bars that print after
the snapshot was taken therefore cannot go into it: they live in a sibling
directory, data/season-<SEASON>-forward/, in one chunk per append, and are joined
here at read time - the same shape harness/funding.py already uses for the
supplemental funding series.

Each append is its own directory with its own hashes, and the manifest hashes the
append list: appending a new day never rewrites a byte that an earlier leaderboard
was computed against, and anyone holding the frozen snapshot can check that the
forward bars added since are exactly the ones recorded.

Layout:

  data/season-OMS-1-forward/
    FORWARD_MANIFEST.json          season, snapshot hash, appends[] (hashed)
    appends/20261224T090000Z/BTCUSDT.json
    appends/20261225T090000Z/BTCUSDT.json

Nothing here writes: scripts/append_forward_bars.py is the only writer, and it
refuses to change a recorded append.
"""
from __future__ import annotations

import hashlib
import json
import os

FORWARD_SUFFIX = "-forward"
MANIFEST_NAME = "FORWARD_MANIFEST.json"
APPENDS_DIR = "appends"
SNAPSHOT_MANIFEST = "SNAPSHOT_MANIFEST.json"
FUNDING_FIELD = "funding_8h_bps"
FORWARD_SUPPLEMENTAL_NAME = "funding_8h_bps.json"


class ForwardDataError(ValueError):
    """The forward directory disagrees with its own manifest, or with the snapshot."""


def forward_dir(data_root, season):
    return os.path.join(data_root, "season-" + season + FORWARD_SUFFIX)


def manifest_path(data_root, season):
    return os.path.join(forward_dir(data_root, season), MANIFEST_NAME)


def file_hash(path):
    """SHA-256 of the file as committed: LF bytes, whatever the checkout's endings.

    The writer emits LF (see freeze_snapshot_fut.dump), and every other hash in
    this repo is taken over those bytes, so CRLF is normalised away first.
    """
    with open(path, "rb") as fh:
        return hashlib.sha256(fh.read().replace(b"\r\n", b"\n")).hexdigest()


def combine_hash(pairs):
    """SHA-256 over sorted (name, hash) pairs, the recipe freeze_snapshot.py uses.

    Reimplemented rather than imported: harness/ must not depend on scripts/.
    Same bytes in, same digest out - verified in harness/tests/test_forward_bars.py.
    """
    h = hashlib.sha256()
    for name, fhash in sorted(pairs):
        h.update(name.encode())
        h.update(fhash.encode())
    return h.hexdigest()


def load_manifest(data_root, season):
    """The forward manifest, or None when the season has no appended bars yet."""
    path = manifest_path(data_root, season)
    if not os.path.exists(path):
        return None
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def snapshot_manifest(data_root, season):
    """The frozen snapshot's manifest (bar files are named by its ``universe``)."""
    path = os.path.join(data_root, "season-" + season, SNAPSHOT_MANIFEST)
    if not os.path.exists(path):
        return None
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def verify_manifest(data_root, season):
    """(ok, errors) for the forward directory against its own record.

    Re-hashes every appended file on disk - a recorded hash is never trusted -
    recomputes each append's combined hash and the appends hash, and checks the
    snapshot it was built on is still the snapshot on disk. Empty errors = ok.
    """
    errors = []
    doc = load_manifest(data_root, season)
    if doc is None:
        return True, []
    if doc.get("season") != season:
        errors.append("manifest names season %r, not %r" % (doc.get("season"), season))
    snap = snapshot_manifest(data_root, season)
    if snap is None:
        errors.append("no %s beside the frozen season" % SNAPSHOT_MANIFEST)
    elif doc.get("snapshot_combined_sha256") != snap.get("combined_sha256"):
        errors.append("append chain was built on snapshot %s, frozen season is %s" % (
            doc.get("snapshot_combined_sha256"), snap.get("combined_sha256")))
    root = forward_dir(data_root, season)
    ids = [a.get("append_id") for a in doc.get("appends") or []]
    if ids != sorted(ids):
        errors.append("appends are not in append_id order: %s" % ", ".join(map(str, ids)))
    if len(set(ids)) != len(ids):
        errors.append("duplicate append_id in the manifest")
    for rec in doc.get("appends") or []:
        aid = rec.get("append_id")
        hashes = []
        for symbol, rel in sorted((rec.get("files") or {}).items()):
            path = os.path.join(root, rel)
            if not os.path.exists(path):
                errors.append("%s/%s: MISSING" % (aid, symbol))
                continue
            actual = file_hash(path)
            recorded = (rec.get("file_sha256") or {}).get(symbol)
            if actual != recorded:
                errors.append("%s/%s: hash %s != recorded %s" % (aid, symbol, actual, recorded))
            hashes.append((symbol, actual))
        if combine_hash(hashes) != rec.get("combined_sha256"):
            errors.append("%s: combined hash %s != recorded %s" % (
                aid, combine_hash(hashes), rec.get("combined_sha256")))
    if combine_hash([(a["append_id"], a.get("combined_sha256") or "")
                     for a in doc.get("appends") or []]) != doc.get("appends_sha256"):
        errors.append("appends_sha256 does not cover the recorded appends")
    return not errors, errors


def load_forward_bars(data_root, season):
    """(bars per symbol, manifest) for the appended bars, chronological.

    Every appends/<id>/<SYMBOL>.json in manifest order, concatenated. A missing
    file or a hash that no longer matches raises ForwardDataError: a forward
    book built on bars nobody can check is not a forward book.

    Padded bars (XM-1 restates a market that had no session onto the shared axis)
    are returned as stored; harness.engine.replay never fills on one.
    """
    doc = load_manifest(data_root, season)
    if doc is None:
        return {}, None
    ok, errors = verify_manifest(data_root, season)
    if not ok:
        raise ForwardDataError("; ".join(errors[:5]))
    root = forward_dir(data_root, season)
    out = {}
    for rec in doc.get("appends") or []:
        for symbol, rel in sorted((rec.get("files") or {}).items()):
            with open(os.path.join(root, rel), encoding="utf-8") as fh:
                bars = json.load(fh)
            if not isinstance(bars, list) or not bars:
                raise ForwardDataError("%s/%s is not a non-empty bar list" % (
                    rec.get("append_id"), symbol))
            out.setdefault(symbol, []).extend(bars)
    for symbol, bars in out.items():
        stamps = [b.get("ts") for b in bars]
        if any(a >= b for a, b in zip(stamps, stamps[1:])):
            raise ForwardDataError("%s: appended bars are not in strictly increasing ts order"
                                   % symbol)
    return out, doc


def funding_supplement_path(data_root, season):
    return os.path.join(data_root, "season-%s-forward-supplemental" % season,
                        FORWARD_SUPPLEMENTAL_NAME)


def load_funding_supplement(data_root, season):
    """The forward funding supplemental document, or None when absent."""
    path = funding_supplement_path(data_root, season)
    if not os.path.exists(path):
        return None
    try:
        with open(path, encoding="utf-8") as fh:
            doc = json.load(fh)
    except (OSError, ValueError) as exc:
        raise ForwardDataError("cannot read forward funding supplement: %s" % exc) from None
    if not isinstance(doc, dict) or doc.get("season") != season:
        raise ForwardDataError("forward funding supplement does not name season %r" % season)
    if not isinstance(doc.get("bars") or {}, dict):
        raise ForwardDataError("forward funding supplement bars must be a mapping")
    return doc


def apply_funding_supplement(forward, doc, field=FUNDING_FIELD):
    """Fill missing forward funding from a validated supplement; never mutate input.

    A stored forward value wins and must agree with the supplement. At least one
    stored forward print must reconcile when the supplement supplies values, so a
    document that agrees with nothing cannot silently fill the series.
    """
    if not doc:
        return forward
    bars_doc = doc.get("bars") or {}
    out = {}
    checked = supplied = 0
    mismatches = []
    for symbol, bars in forward.items():
        series = bars_doc.get(symbol)
        if series is None:
            series = {}
        if not isinstance(series, dict):
            raise ForwardDataError("forward funding supplement for %s must be a mapping" % symbol)
        new_bars = []
        for bar in bars:
            bar = dict(bar)
            value = series.get(bar.get("ts"))
            if value is not None:
                try:
                    value = float(value)
                except (TypeError, ValueError):
                    raise ForwardDataError("forward funding supplement for %s/%s is not numeric"
                                           % (symbol, bar.get("ts"))) from None
                if bar.get(field) is not None:
                    checked += 1
                    if abs(float(bar[field]) - value) > 1e-6:
                        mismatches.append("%s/%s stored %s != supplement %s"
                                          % (symbol, bar.get("ts"), bar[field], value))
                elif not bar.get("padded"):
                    bar[field] = value
                    supplied += 1
            new_bars.append(bar)
        out[symbol] = new_bars
    if mismatches:
        raise ForwardDataError("forward funding supplement disagrees with stored bars: %s"
                               % "; ".join(mismatches[:5]))
    if supplied and checked == 0:
        raise ForwardDataError("forward funding supplement has no stored forward print to reconcile against")
    return out


def funding_gaps(frozen, forward, field=FUNDING_FIELD):
    """Real appended bars missing funding that the frozen series carries.

    Padded bars are exempt: they carry no session and never fill. A symbol whose
    frozen bars have no funding is not required to carry any forward.
    """
    gaps = []
    for symbol in sorted(set(frozen) & set(forward)):
        frozen_has = any(b.get(field) is not None for b in frozen.get(symbol) or [])
        if not frozen_has:
            continue
        missing = [b.get("ts") for b in forward[symbol]
                   if not b.get("padded") and b.get(field) is None]
        if missing:
            gaps.append("%s: %d appended real bar(s) lack %s (%s%s)" % (
                symbol, len(missing), field, ", ".join(missing[:3]),
                ", ..." if len(missing) > 3 else ""))
    return gaps


def concat_forward(frozen, forward, funding_doc=None):
    """(combined bars per symbol, offsets) - frozen first, appends after.

    ``offsets[symbol]`` is the index of the first appended bar in the combined
    series: the place a rule may start reading without touching snapshot bars.
    A symbol with forward bars but no frozen bars is an error (an append is a
    continuation, never a new series), and so is an append that does not start
    strictly after the frozen tail. Forward funding is reconciled before the
    join: a symbol whose frozen series carries funding must carry it on every
    real appended bar, or carry rules would read a different input series on the
    two halves of the replay.
    """
    if funding_doc is not None:
        forward = apply_funding_supplement(forward, funding_doc)
    combined, offsets = {}, {}
    for symbol, bars in frozen.items():
        extra = forward.get(symbol) or []
        offsets[symbol] = len(bars)
        combined[symbol] = list(bars) + list(extra)
    stray = sorted(set(forward) - set(frozen))
    if stray:
        raise ForwardDataError("appended bars for %s, which the frozen snapshot does not hold"
                               % ", ".join(stray))
    for symbol, extra in forward.items():
        if not extra:
            continue
        last_frozen = frozen[symbol][-1]["ts"] if frozen[symbol] else None
        if last_frozen is not None and not extra[0]["ts"] > last_frozen:
            raise ForwardDataError("%s: first appended bar %s does not follow the frozen tail %s"
                                   % (symbol, extra[0]["ts"], last_frozen))
    gaps = funding_gaps(frozen, forward)
    if gaps:
        raise ForwardDataError("forward funding is unreconciled: %s" % "; ".join(gaps))
    return combined, offsets


def submission_bar_index(bars, submitted_at):
    """Index of the first bar that OPENS at or after ``submitted_at``.

    COMPETITION_RULES.md s3 makes the embargo "strictly after submission": a rule
    may not see the bar that was already printing when it arrived. Bars carry
    their open time, so the first bar with ``ts >= submitted_at`` is the first one
    that started after receipt.

    ``None`` when no receipt is known (the rule is not scored forward at all),
    and ``len(bars)`` when no bar opens that late (nothing is left to trade).
    """
    if not submitted_at:
        return None
    for i, bar in enumerate(bars):
        if bar.get("ts", "") >= submitted_at:
            return i
    return len(bars)


def axis_end_day(bars_by_symbol):
    """The last day any symbol's series covers, ``YYYY-MM-DD``; None when empty."""
    days = [b[-1]["ts"][:10] for b in bars_by_symbol.values() if b]
    return max(days) if days else None

def load_scored_forward_bars(data_root, season):
    """Frozen+forward bars, with the supplemental funding series reconciled.

    Mirrors harness.scoring.load_scored_bars but applies the funding supplement
    to the combined series. The supplemental series only covers frozen
    timestamps (it is checked against the frozen snapshot in stored_agreement);
    forward bars keep whatever funding they already carry, and no unverified
    value is applied to them. Returns (combined_bars, offsets, manifest).
    """
    import sys, os
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from harness import funding, scoring
    frozen = funding.load_season_bars(data_root, season)
    fwd, doc = load_forward_bars(data_root, season)
    combined, offsets = concat_forward(frozen, fwd)
    # Apply the supplemental funding to the FROZEN half only, via a copy of the
    # combined bars where forward bars are masked to None so apply_to_bars skips
    # them (it only fills None fields, but the frozen values must win).
    sup = funding.load_supplemental(data_root, season)
    if sup is not None:
        # Build a frozen-only view to run stored_agreement against.
        checked, mismatches, _ = funding.stored_agreement(frozen, sup)
        if not mismatches and checked:
            # Apply to frozen copy, then splice into combined.
            filled_frozen = funding.apply_to_bars(frozen, sup)
            for symbol, bars in combined.items():
                ff = filled_frozen.get(symbol) or []
                off = offsets[symbol]
                for i, bar in enumerate(bars[:off]):
                    if i < len(ff) and ff[i].get("funding_8h_bps") is not None:
                        bar["funding_8h_bps"] = ff[i].get("funding_8h_bps")
    return combined, offsets, doc

