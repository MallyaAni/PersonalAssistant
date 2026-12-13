"""Test #102 full-run data pull (129 events / 27 names). Ready to execute
when Ani pastes ThetaData key:  THETADATA_API_KEY=... python3 full_pull.py --pull
Default = estimate only (no key, no network). Throttle 25/min, disk cache,
resumable (skips cached). Key env-only, never logged/saved; delete after pull.

Phase 1 chains: per name, daily EOD chain every session from
max(2023-06-01, 252 sessions before first event) through last event exec
date (daily ATM IV seed 252 + event exec chains in one sweep).
Phase 2 hists: after picks are computed from phase-1 chains, one
contract-history request per picked contract (call+put per event, <=258):
  python3 full_pull.py --pull --phase hists --picks picks.json
picks.json: [{"sym","exp","strike","right","start","end"}, ...]
"""
import argparse, datetime, json, pathlib, sys, time
import pandas as pd

BASE = pathlib.Path(__file__).parent
CACHE = BASE / "cache"; DATA = BASE.parent / "data"
FREE_START = pd.Timestamp("2023-06-01")
_last = [0.0]
def throttle():
    w = 60 / 29 - (time.time() - _last[0])
    if w > 0: time.sleep(w)
    _last[0] = time.time()

def price_index(sym):
    df = pd.read_csv(DATA / "prices" / f"{sym}.csv", parse_dates=["Date"])
    return df.set_index("Date")["Close"].sort_index().index

def plan():
    events = json.loads((BASE / "events.json").read_text())
    by_name = {}
    for e in events: by_name.setdefault(e["name"], []).append(pd.Timestamp(e["date"]))
    rows, total, cached = [], 0, 0
    for sym, dates in sorted(by_name.items()):
        idx = price_index(sym)
        first, last = min(dates), max(dates)
        # A13 hybrid seed: weekly (every 5th) over 252 sessions before exec
        # + daily last 60 sessions + exec chain. Exec = session after trigger.
        need = set()
        for d in dates:
            p = idx.searchsorted(d); ex = p + 1
            for q in range(max(0, ex - 252), min(ex, len(idx))):
                if (ex - q) % 5 == 0 or ex - q <= 60:
                    if idx[q] >= FREE_START: need.add(idx[q])
            if ex < len(idx) and idx[ex] >= FREE_START: need.add(idx[ex])
        sessions = sorted(need); start = sessions[0] if sessions else FREE_START
        have = sum(1 for d in sessions if (CACHE / f"chain_{sym}_{d.date()}.csv").exists())
        seed_sessions_before_first = sum(1 for d in sessions if d < first)
        rows.append({"sym": sym, "events": len(dates), "first": str(first.date()),
                     "last": str(last.date()), "pull_start": str(start.date()),
                     "sessions": len(sessions), "cached": have,
                     "seed_sessions_before_first_event": seed_sessions_before_first,
                     "iv_seed_full_252": seed_sessions_before_first >= 252, "session_dates": sessions})
        total += len(sessions); cached += have
    return rows, total, cached

def estimate():
    rows, total, cached = plan()
    for r in rows: print({k:v for k,v in r.items() if k!="session_dates"})
    need = total - cached
    hists = 129 * 2
    print(f"\nPhase1 chains: {total} sessions, {cached} cached, {need} to pull")
    print(f"Phase2 contract hists: <= {hists} (call+put x 129 events)")
    print(f"Total requests <= {need + hists}; at 25/min = {(need+hists)/25:.0f} min "
          f"({(need+hists)/25/60:.1f} h) throttle-bound, resumable via cache")
    short = [r["sym"] for r in rows if not r["iv_seed_full_252"]]
    print("Names with <252 seed sessions before first event (free-data start):", short)

def client():
    sys.path.insert(0, "/home/hatch/workspace/custom-connectors/custom.thetadata/bin")
    sys.path.insert(0, str(BASE))
    from manual_grpc import make_manual_client
    c, _ = make_manual_client(); return c

def pull_chains():
    """Range requests: one call per name-quarter, split by created date,
    save only needed session files. ~324 requests vs 8,137 single-day."""
    rows, total, cached = plan(); cl = client(); done = fail = req = 0
    for r in rows:
        need = [d for d in r["session_dates"]
                if not (CACHE / f"chain_{r['sym']}_{d.date()}.csv").exists()]
        if not need: continue
        quarters = {}
        for d in need: quarters.setdefault((d.year, (d.month - 1) // 3), []).append(d)
        for q, ds in sorted(quarters.items()):
            throttle(); req += 1
            try:
                df = cl.option_history_eod(min(ds).date(), max(ds).date(), r["sym"], "*",
                                           strike="*", right="both", max_dte=65)
            except Exception as e:
                fail += 1; print("FAIL", r["sym"], q, type(e).__name__, flush=True); continue
            if df is None or len(df) == 0:
                print("EMPTY", r["sym"], q, flush=True); continue
            df["_d"] = pd.to_datetime(df["created"], utc=True).dt.tz_convert("America/New_York").dt.date
            want = {d.date() for d in ds}
            for d, g in df.groupby("_d"):
                if d in want:
                    g.drop(columns=["_d"]).to_csv(CACHE / f"chain_{r['sym']}_{d}.csv", index=False)
                    done += 1
            print(f"{r['sym']} {q} req {req} saved_total {done} fail {fail}", flush=True)
            (BASE / "full_run_progress.md").write_text(
                f"# Test #102 full run progress\nPhase1 range pull: {done} session chains saved, "
                f"{req} requests, {fail} failed (A13 hybrid seed, {total} sessions planned)\n"
                f"Updated {datetime.datetime.now().isoformat()}\n")
    print(f"phase1 done: saved {done} requests {req} failed {fail} (re-run resumes)")

def pull_hists(picks_file):
    """Grouped: one range request per (sym, exp) strike=* both rights,
    split into per-contract hist files."""
    picks = json.loads(pathlib.Path(picks_file).read_text()); cl = client(); done = fail = req = 0
    groups = {}
    for p in picks:
        f = CACHE / f"hist_{p['sym']}_{p['exp']}_{float(p['strike'])}_{p['right']}_{p['start']}_{p['end']}.csv"
        if not f.exists(): groups.setdefault((p["sym"], p["exp"], float(p["strike"])), []).append(p)
    for (sym, exp, strike), ps in sorted(groups.items()):
        throttle(); req += 1
        try:
            df = cl.option_history_eod(datetime.date.fromisoformat(min(p["start"] for p in ps)), datetime.date.fromisoformat(max(p["end"] for p in ps)),
                                       sym, str(exp), strike=f"{strike:.3f}", right="both")
        except Exception as e:
            fail += 1; print("FAIL", sym, exp, type(e).__name__, flush=True); continue
        if df is None or len(df) == 0:
            print("EMPTY", sym, exp, flush=True); continue
        df["_r"] = df["right"].astype(str).str.upper().str[0]
        for p in ps:
            g = df[(df["strike"].astype(float) == float(p["strike"])) & (df["_r"] == p["right"])]
            f = CACHE / f"hist_{p['sym']}_{p['exp']}_{float(p['strike'])}_{p['right']}_{p['start']}_{p['end']}.csv"
            g.drop(columns=["_r"]).to_csv(f, index=False); done += 1
        print(sym, exp, "req", req, "saved", done, "fail", fail, flush=True)
    print(f"phase2 done: saved {done} requests {req} failed {fail}")

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--pull", action="store_true")
    ap.add_argument("--phase", default="chains", choices=["chains", "hists"])
    ap.add_argument("--picks", default="picks.json"); a = ap.parse_args()
    if not a.pull: estimate()
    elif a.phase == "chains": pull_chains()
    else: pull_hists(a.picks)
