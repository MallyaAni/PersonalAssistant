#!/usr/bin/env python3
"""Shared dedupe for VWAP upside-stretch trim pings (Ani Dec 19, 2026).

One ping per ticker/day/stretch episode across main-cell-trim-alerts
(richer context, precedence) and iren-vwap-fade-alerts (legacy upside
extension). An episode is a run of extension >= +3% above session VWAP
separated by compression to <= +1% (re-arm). Both detectors recompute
fires from the full session's 1m bars each poll, so episode index is
deterministic: count of stretch episodes up to and including the fire.

Registry: ~/hooks/state/vwap-stretch-dedupe.json, flock-guarded
read-modify-write so the 30s and 60s polls cannot both claim.
Precedence: the legacy IREN hook checks main-cell eligibility before
waking and defers to it; whichever claims first owns the episode.
"""
import fcntl, json, os

HOME = os.path.expanduser("~")
REGISTRY = f"{HOME}/hooks/state/vwap-stretch-dedupe.json"


def episode_index(exts, fire_idx, fire_ext=0.03, rearm_ext=0.01):
    """Index (0-based) of the stretch episode containing bar fire_idx.

    exts: per-bar extension fractions for the session up to fire_idx.
    A new episode starts when ext >= fire_ext after compression
    to <= rearm_ext (or session start)."""
    ep, armed = -1, True
    for i, e in enumerate(exts[:fire_idx + 1]):
        if armed and e >= fire_ext:
            ep += 1
            armed = False
        elif not armed and e <= rearm_ext:
            armed = True
    return max(ep, 0)


def claim(ticker, date, ep, source, time_et, registry=REGISTRY):
    """Atomically claim an episode. True if granted (caller may ping),
    False if another hook already owns it. Same-source re-claim of its
    own episode is granted (idempotent across polls)."""
    key = f"{date}:{ticker}:{ep}"
    os.makedirs(os.path.dirname(registry), exist_ok=True)
    with open(registry + ".lock", "a+") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        try:
            reg = json.load(open(registry))
        except Exception:
            reg = {}
        # prune other dates
        reg = {k: v for k, v in reg.items() if k.startswith(f"{date}:")}
        owner = reg.get(key)
        if owner is None:
            reg[key] = {"source": source, "time_et": time_et}
            granted = True
        else:
            granted = owner.get("source") == source
        tmp = registry + ".tmp"
        with open(tmp, "w") as fh:
            json.dump(reg, fh)
        os.replace(tmp, registry)
        return granted


def owner(ticker, date, ep, registry=REGISTRY):
    try:
        reg = json.load(open(registry))
    except Exception:
        return None
    return reg.get(f"{date}:{ticker}:{ep}")


def self_test():
    import tempfile
    # morning stretch, compression, afternoon stretch -> episodes 0, 1
    exts = [0.0, 0.031, 0.036, 0.008, 0.02, 0.033]
    assert episode_index(exts, 1) == 0
    assert episode_index(exts, 2) == 0
    assert episode_index(exts, 5) == 1, "re-arm after compression"
    # no compression -> same episode even if ext dips to +2%
    assert episode_index([0.031, 0.02, 0.035], 2) == 0
    with tempfile.TemporaryDirectory() as d:
        reg = os.path.join(d, "reg.json")
        assert claim("IREN", "2026-12-18", 0, "main_cell", "09:48", reg)
        assert not claim("IREN", "2026-12-18", 0, "iren_vwap", "09:48", reg), \
            "second hook same episode must be denied"
        assert claim("IREN", "2026-12-18", 0, "main_cell", "09:49", reg), \
            "owner re-claim idempotent"
        assert claim("IREN", "2026-12-18", 1, "iren_vwap", "15:17", reg), \
            "new episode after compression may ping"
        assert owner("IREN", "2026-12-18", 0, reg)["source"] == "main_cell"
    print("dedupe self-test PASS")


if __name__ == "__main__":
    self_test()
