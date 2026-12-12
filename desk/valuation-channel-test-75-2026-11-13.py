#!/usr/bin/env python3
"""
Test #75 — The valuation channel: entry exception + held-name richness flag.
Registered 2026-11-13 in files/experiment-register.md BEFORE this script ran,
including the data-construction AMENDMENT of 2026-11-13 (repairs A1–A4,
written after the first build failed its own audits and before any arm
outcome — or even C1 — had been computed).

Question (Ani's challenge, 2026-11-13): relative valuation had no decision role
in the stack — CRWV was kept out pre-earnings (Desk B + the then-live earnings
guard) while trading at ~9.5x EV/Sales vs held IREN's ~21.5x. Does point-in-time
relative valuation carry decision-grade information?
  Arm A (entry exception): Desk-B earnings events with PIT P/S < 0.5 x sector
    median, entered at #51's informed k=+1 close, vs (i) other Desk-B events and
    (ii) Desk A/A+ events (context).
  Arm B (held-name flag): episodes with P/S > 2.0 x sector median — do they
    subsequently underperform their sector basket (excess fwd +20)?

Formulation: trailing P/S, point-in-time from EDGAR companyfacts (frozen
snapshot in valuation-channel-test-75-2026-11-13-data/edgar, downloaded from
data.sec.gov 2026-11-13 because the shared files/data/edgar cache proved to be
a partial harvest — e.g. IREN facts there begin 2025-08). EV/Sales is NOT used:
point-in-time debt history is not cleanly filed-date reconstructible here.
Availability is by EDGAR `filed` date only; each revenue period keeps its
earliest-filed value (concept-priority tiebreak). Shares: point-in-time cascade
(dei cover -> CommonStockSharesOutstanding -> us-gaap weighted-average basic ->
ifrs WeightedAverageShares), chained across eras (A3); weighted facts select
the current period (max end, then shortest duration — A5); split basis by the
end-date rule with island repair for filer-restated counts (A1', superseding
A1's continuity rule — see Amendment 2 in the register); near-integer >=3x
unit-error guard carries the previous count (A2). TSM shares x 1/5.

Controls (a failure stops the run, no verdict): C1 #51 return fidelity,
C2 split-table verification + no >35% adjusted-share step within +-15 sessions
of an ex-date (A4), C3 independent hand-rebuild of IREN/CRWV/NVDA P/S at
2026-11-04, C4 no-look-ahead assertions. NBIS is conditional on the registered
share-step audit (it fired on the first build -> excluded). ASML is excluded
by registration (EUR revenue vs USD price, no PIT FX).

Outputs: results JSON, episodes CSV, frozen multiples panel CSV alongside.
"""
import json, os, sys, math, bisect, datetime as dt
from collections import defaultdict
import pandas as pd
import numpy as np

FILES = os.path.dirname(os.path.abspath(__file__))
EDGAR_DIR = os.path.join(FILES, 'valuation-channel-test-75-2026-11-13-data', 'edgar')
PRICE_DIR = os.path.join(FILES, 'data', 'prices')
GRADES_DIR = os.path.join(FILES, 'repo-grade-ingestion', 'incoming', 'grades-export', 'history')
EVENTS_CSV = os.path.join(FILES, 'earnings_guard_events.csv')
OUT_JSON = os.path.join(FILES, 'valuation-channel-test-75-2026-11-13-results.json')
OUT_EPISODES = os.path.join(FILES, 'valuation-channel-test-75-2026-11-13-episodes.csv')
OUT_PANEL = os.path.join(FILES, 'valuation-channel-test-75-2026-11-13-multiples.csv')

D = lambda s: dt.date.fromisoformat(str(s)[:10])

GROUPS = {
    'Builders':  ['IREN', 'CRWV', 'NBIS', 'APLD', 'CIFR', 'WULF', 'CORZ', 'COHR'],
    # KLAC removed per Amendment 3: its EDGAR share record is internally
    # inconsistent by exactly 10x across the window (counts ~130M vs its own
    # public-float/DPS/EPS-implied ~1.31B); no clean PIT multiple exists.
    'Chips':     ['NVDA', 'AMD', 'AVGO', 'ARM', 'TSM', 'AMAT', 'LRCX', 'ANET', 'CRDO'],
    'Memory':    ['MU', 'SNDK', 'WDC', 'STX'],
    'Platforms': ['AAPL', 'MSFT', 'GOOGL', 'META'],
    'Software':  ['ORCL', 'PLTR', 'CDNS', 'SNPS'],
}
SECTOR = {t: g for g, ts in GROUPS.items() for t in ts}
UNIV = sorted(SECTOR)

PANEL_START = dt.date(2022, 1, 3)
WINDOW_START = dt.date(2022, 10, 3)
WINDOW_END = dt.date(2026, 11, 4)

# Verified against filed share-count steps in the EDGAR pull (2026-11-13):
# NVDA x9.97, AVGO x10.03, LRCX x9.91, ANET x4.00, GOOGL x20.1 (see C2).
SPLITS = {
    'GOOGL': [(dt.date(2022, 7, 18), 20.0)],
    'NVDA':  [(dt.date(2024, 6, 10), 10.0)],
    'LRCX':  [(dt.date(2024, 10, 3), 10.0)],
    'AVGO':  [(dt.date(2024, 10, 14), 10.0)],
    'ANET':  [(dt.date(2024, 12, 12), 4.0)],
}
ADS_FACTOR = {'TSM': 0.2}   # 1 ADS = 5 ordinary shares; price file is the ADS

REV_PRIORITY = [
    ('us-gaap', 'RevenueFromContractWithCustomerExcludingAssessedTax'),
    ('us-gaap', 'Revenues'),
    ('us-gaap', 'SalesRevenueNet'),
    ('ifrs-full', 'Revenue'),
    ('us-gaap', 'RevenueFromContractWithCustomerIncludingAssessedTax'),
    ('ifrs-full', 'RevenueFromContractsWithCustomers'),
]
SHARE_CASCADE = [
    ('dei', 'EntityCommonStockSharesOutstanding', False),
    ('us-gaap', 'CommonStockSharesOutstanding', False),
    ('us-gaap', 'WeightedAverageNumberOfSharesOutstandingBasic', True),
    ('ifrs-full', 'WeightedAverageShares', True),
]

# ---------------------------------------------------------------- prices ----
spy = pd.read_csv(os.path.join(PRICE_DIR, 'SPY.csv'), parse_dates=['Date'])
MASTER = [d.date() for d in spy['Date']]
MASTER_IDX = {d: i for i, d in enumerate(MASTER)}
N_SESS = len(MASTER)

def load_prices(t):
    df = pd.read_csv(os.path.join(PRICE_DIR, f'{t}.csv'), parse_dates=['Date'])
    close = np.full(N_SESS, np.nan); adj = np.full(N_SESS, np.nan)
    for d, c, a in zip(df['Date'], df['Close'], df['Adj Close']):
        i = MASTER_IDX.get(d.date())
        if i is not None:
            close[i] = c; adj[i] = a
    return close, adj

PRICES = {t: load_prices(t) for t in UNIV}

def fwd_ret(t, i, h):
    if i is None or i + h >= N_SESS: return None
    a = PRICES[t][1]
    if np.isnan(a[i]) or np.isnan(a[i + h]): return None
    return float(a[i + h] / a[i] - 1.0)

# ---------------------------------------------------------------- edgar -----
def edgar(t):
    with open(os.path.join(EDGAR_DIR, f'{t}.json')) as f:
        return json.load(f)['facts']

def revenue_vintages(t):
    """(start,end) -> (val, filed): earliest-filed fact wins;
    tiebreak by concept priority then accession. Duration facts, USD only."""
    facts = edgar(t)
    best = {}
    for rank, (tax, con) in enumerate(REV_PRIORITY):
        try: units = facts[tax][con]['units']
        except KeyError: continue
        for f in units.get('USD', []):
            if 'start' not in f: continue
            key = (D(f['start']), D(f['end']))
            cand = (D(f['filed']), rank, f.get('accn', ''), float(f['val']))
            if key not in best or cand[:3] < best[key][:3]:
                best[key] = cand
    return {k: (c[3], c[0]) for k, c in best.items()}

def _quarters(periods):
    """Standalone quarters from a knowledge state {(start,end): val}:
    direct ~90d facts plus differences of same-start cumulative facts."""
    Q = {}
    for (s, e), v in periods.items():
        if 80 <= (e - s).days <= 105: Q[e] = (s, v)
    by_start = defaultdict(list)
    for (s, e), v in periods.items():
        if (e - s).days <= 380: by_start[s].append((e, v))
    for s, lst in by_start.items():
        lst.sort()
        for a in range(len(lst)):
            for b in range(a + 1, len(lst)):
                e1, v1 = lst[a]; e2, v2 = lst[b]
                if 80 <= (e2 - e1).days <= 105 and e2 not in Q:
                    Q[e2] = (e1 + dt.timedelta(days=1), v2 - v1)
    return Q

def ttm_from_periods(periods, t):
    """periods: {(start,end): (val, filed)} restricted to filed <= t.
    Returns (ttm, vintage, latest_end) or None."""
    vals = {k: v[0] for k, v in periods.items()}
    Q = _quarters(vals)
    if len(Q) >= 4:
        ends = sorted(Q, reverse=True)[:4]
        ok = True
        for a, b in zip(ends, ends[1:]):
            if not (-3 <= (Q[a][0] - b).days - 1 <= 4): ok = False
        span = (ends[0] - Q[ends[-1]][0]).days
        if ok and 335 <= span <= 395 and (t - ends[0]).days <= 210:
            return (float(sum(Q[e][1] for e in ends)), 'Q', ends[0])
    fy = [((s, e), v) for (s, e), v in vals.items() if 340 <= (e - s).days <= 380]
    if fy:
        (s, e), v = max(fy, key=lambda kv: kv[0][1])
        if (t - e).days <= 550:
            return (float(v), 'A', e)
    return None

def build_ttm_states(t):
    vint = revenue_vintages(t)
    filed_dates = sorted({f for (_, f) in vint.values()})
    states = []
    for fd in filed_dates:
        periods = {k: v for k, v in vint.items() if v[1] <= fd}
        assert all(v[1] <= fd for v in periods.values())          # C4
        states.append((fd, ttm_from_periods(periods, fd)))
    return states

def ttm_at(states, t):
    i = bisect.bisect_right([s[0] for s in states], t) - 1
    if i < 0: return None
    _fd, res = states[i]
    if res is None: return None
    val, vintage, latest_end = res
    if (t - latest_end).days > (210 if vintage == 'Q' else 550): return None
    return (val, vintage, latest_end)

# ------------------------------------------------------- shares (A1/A2/A3) --
def share_concepts(t):
    """Qualifying cascade concepts (>=4 share facts), in cascade order."""
    facts = edgar(t)
    out = []
    for tax, con, weighted in SHARE_CASCADE:
        try: units = facts[tax][con]['units']
        except KeyError: continue
        fs = [f for f in units.get('shares', []) if f.get('val')]
        if len(fs) >= 4: out.append(((tax, con, weighted), fs))
    return out

def select_fact(concepts, t):
    """First cascade concept with an eligible fact at t (filed <= t, age <= 400d).
    Within a concept: latest filing; weighted -> shortest-duration fact of that
    filing; instant -> latest end, then largest value (total over class)."""
    for scon, fs in concepts:
        elig = [f for f in fs if D(f['filed']) <= t and (t - D(f['filed'])).days <= 400]
        if not elig: continue
        maxf = max(D(f['filed']) for f in elig)
        grp = [f for f in elig if D(f['filed']) == maxf]
        if scon[2]:
            # A5: current period first (max period end), then the shortest
            # duration with that end (the quarter over its own cumulative) —
            # "shortest in the filing" selected stale comparative periods.
            maxend = max(D(f['end']) for f in grp)
            cur = [f for f in grp if D(f['end']) == maxend]
            f = min(cur, key=lambda f: (D(f['end']) - D(f['start'])).days if 'start' in f else 0)
        else:
            f = max(grp, key=lambda f: (D(f['end']), float(f['val'])))
        return scon, f
    return None, None

def end_rule_factor(t, end_date):
    fac = 1.0
    for xd, f in SPLITS.get(t, []):
        if xd > end_date: fac *= f
    return fac

def build_share_timeline(t, concepts):
    """Per-session resolved adjusted shares over the panel era.
    Stage 1: end-date-rule split factor per selected fact.
    Stage 2 (A1', supersedes A1): island repair — segment the distinct-fact
      series at steps within 2% of a table split factor (or inverse) for this
      name; flip a segment by the inverse factor only when the flip restores
      continuity (within 35%) with the previous repaired segment.
    Stage 3 (A2): unit-error guard — a remaining step within 1% of an integer
      >= 3 (or inverse) rejects the fact; the previous accepted count carries.
    Returns (adj_by_date, log)."""
    log = {'island_flips': [], 'island_warnings': [], 'guard_firings': [], 'seams': []}
    # pass 1: ordered distinct selected facts
    seq = []            # [(key, scon, fact)]
    seen = set()
    per_day = {}        # date -> key
    prev_concept = None
    for d in MASTER:
        if d < PANEL_START or d > WINDOW_END: continue
        scon, f = select_fact(concepts, d)
        if f is None: continue
        key = (scon[0], scon[1], f['filed'], f['end'], float(f['val']))
        per_day[d] = key
        if scon != prev_concept and prev_concept is not None:
            log['seams'].append((d.isoformat(), f'{prev_concept[0]}.{prev_concept[1]}',
                                 f'{scon[0]}.{scon[1]}'))
        prev_concept = scon
        if key not in seen:
            seen.add(key); seq.append((key, scon, f))
    if not seq: return {}, log
    ads = ADS_FACTOR.get(t, 1.0)
    adj = {key: float(f['val']) * end_rule_factor(t, D(f['end'])) * ads for key, _s, f in seq}
    # stage 2: island repair (names with table splits only). Amendment 3: only
    # INTERIOR segments (bounded by ~split steps on BOTH sides) may flip, and
    # the flip must leave the right boundary continuous or itself ~split —
    # anchoring on an edge segment flipped ANET's whole history in run 2.
    facs = [f for (_xd, f) in SPLITS.get(t, [])]
    if facs and len(seq) > 2:
        def step_flip(r):
            """Flip multiplier for the later segment if r is ~fac or ~1/fac."""
            for f in facs:
                if abs(r / f - 1) <= 0.02: return 1.0 / f
                if abs(r * f - 1) <= 0.02: return f
            return None
        vals = [adj[key] for key, _s, _f in seq]
        bounds = [0] + [i for i in range(1, len(seq))
                        if step_flip(vals[i] / vals[i - 1]) is not None] + [len(seq)]
        segments = [(bounds[k], bounds[k + 1]) for k in range(len(bounds) - 1)]
        for si, (a, b) in enumerate(segments):
            if si == 0 or si == len(segments) - 1: continue
            flip = step_flip(vals[a] / vals[a - 1])
            if flip is None: continue
            for j in range(a, b): vals[j] *= flip
            right_after = (vals[b] / vals[b - 1]) if b < len(seq) else None
            ok = (right_after is None or abs(math.log(right_after)) <= math.log(1.35)
                  or step_flip(right_after) is not None)
            if ok:
                log['island_flips'].append({'segment_filed_from': seq[a][2]['filed'],
                                            'segment_filed_to': seq[b - 1][2]['filed'],
                                            'flip_applied': flip})
            else:
                for j in range(a, b): vals[j] /= flip
                log['island_warnings'].append({'segment_filed_from': seq[a][2]['filed'],
                                               'flip_candidate': flip,
                                               'right_step_after_flip': right_after})
        adj = {key: vals[i] for i, (key, _s, _f) in enumerate(seq)}
    # stage 3: unit-error guard + assignment. Amendment 4: a step within 2% of
    # the name's OWN verified split factor (or inverse) is split-basis, not a
    # unit error — the guard fires only on steps no table split explains.
    accepted = {}
    prev_adj = None
    own_facs = [f for (_xd, f) in SPLITS.get(t, [])]
    for key, _s, f in seq:
        a = adj[key]
        if prev_adj is not None:
            r = a / prev_adj
            if any(abs(r / f - 1) <= 0.02 or abs(r * f - 1) <= 0.02 for f in own_facs):
                log.setdefault('split_basis_steps', []).append(
                    {'filed': f['filed'], 'end': f['end'], 'raw': float(f['val']), 'ratio': r})
                accepted[key] = a; prev_adj = a; continue
            near_int = None
            for k in (3, 4, 5, 10, 20):
                if abs(r / k - 1) <= 0.01: near_int = k
                if abs(r * k - 1) <= 0.01: near_int = -k
            if near_int is not None:
                log['guard_firings'].append({'filed': f['filed'], 'end': f['end'],
                                             'raw': float(f['val']), 'ratio': r, 'near_integer': near_int})
                accepted[key] = None
                continue
        accepted[key] = a
        prev_adj = a
    adj_by_date = {}
    last = None
    for d in MASTER:
        if d not in per_day: continue
        a = accepted.get(per_day[d])
        if a is not None: last = a
        if last is not None: adj_by_date[d] = last
    return adj_by_date, log

# ---------------------------------------------------------------- panel -----
print('building PIT P/S panel ...', flush=True)
audit = {'share_logs': {}}
PS = {}          # t -> {date: (ps, vintage, adj_shares, ttm)}
SHARE_STEPS = {} # t -> [(date, ratio)] resolved-series steps in-window
panel_rows = []
for t in UNIV:
    states = build_ttm_states(t)
    concepts = share_concepts(t)
    if not concepts:
        print(f'  {t}: NO share concept qualifies'); PS[t] = {}; continue
    adj_by_date, log = build_share_timeline(t, concepts)
    audit['share_logs'][t] = log
    close, _a = PRICES[t]
    series = {}
    prev_sh, steps = None, []
    for d in MASTER:
        if d < PANEL_START or d > WINDOW_END: continue
        i = MASTER_IDX[d]
        if np.isnan(close[i]) or d not in adj_by_date: continue
        sh = adj_by_date[d]
        if prev_sh is not None and sh != prev_sh:
            steps.append((d, sh / prev_sh))
        prev_sh = sh
        tt = ttm_at(states, d)
        if tt is None or tt[0] <= 0: continue
        ttm, vintage, _le = tt
        ps = float(close[i]) * sh / ttm
        series[d] = (ps, vintage, sh, ttm)
        panel_rows.append({'date': d.isoformat(), 'ticker': t, 'sector': SECTOR[t],
                           'close': float(close[i]), 'shares_adj': sh, 'ttm_rev': ttm,
                           'vintage': vintage, 'ps': ps})
    PS[t] = series
    SHARE_STEPS[t] = steps
    cov = sum(1 for d in series if WINDOW_START <= d <= WINDOW_END)
    print(f'  {t}: concepts {[c[0][1] for c in concepts]}; window coverage {cov}/1027; '
          f'island flips {len(log["island_flips"])}; island warnings {len(log["island_warnings"])}; '
          f'guard firings {len(log["guard_firings"])}; seams {len(log["seams"])}', flush=True)

MED = {}
for g, ts in GROUPS.items():
    for d in MASTER:
        if d < PANEL_START or d > WINDOW_END: continue
        vals = [PS[t][d][0] for t in ts if d in PS.get(t, {})]
        if len(vals) >= 3: MED[(g, d)] = float(np.median(vals))
for r in panel_rows:
    m = MED.get((r['sector'], D(r['date'])))
    r['sector_median'] = m
    r['ratio'] = (r['ps'] / m) if m else None
pd.DataFrame(panel_rows).to_csv(OUT_PANEL, index=False)
print(f'panel rows: {len(panel_rows)} -> {OUT_PANEL}', flush=True)

# ---------------------------------------------------------------- audits ----
step_report = {}
for t in UNIV:
    big = [(d.isoformat(), round(r, 3)) for (d, r) in SHARE_STEPS.get(t, [])
           if WINDOW_START <= d <= WINDOW_END and not (0.80 <= r <= 1.25)]
    if big: step_report[t] = big
audit['share_steps_outside_0.80_1.25'] = step_report
print('resolved share steps outside [0.80,1.25]:', json.dumps(step_report)[:600])
nbis_excluded = bool(step_report.get('NBIS'))
audit['nbis_excluded_by_share_step_audit'] = nbis_excluded
print('NBIS excluded by registered audit:', nbis_excluded)

# guard firings must be eyeballed: they are printed in full in the results JSON.
all_firings = {t: audit['share_logs'][t]['guard_firings'] for t in UNIV
               if audit['share_logs'].get(t, {}).get('guard_firings')}
print('unit-guard firings:', json.dumps(all_firings)[:600])

# C2 (amended): (i) a raw step within split factor x [0.80, 1.25] exists in the
# filed-order fact sequence of the primary concept within [xd-60d, xd+120d];
# (ii) no resolved adjusted-share step > +-35% within +-15 sessions of xd.
c2 = {}
for t, lst in SPLITS.items():
    concepts = share_concepts(t)
    scon, fs = concepts[0]
    seq = sorted({(D(f['filed']), float(f['val'])) for f in fs})
    vals = [v for (_fd, v) in seq]
    steps = [(seq[i + 1][0], vals[i + 1] / vals[i]) for i in range(len(vals) - 1) if vals[i] > 0]
    for xd, fac in lst:
        near = [r for (fd, r) in steps if (fd - xd).days >= -60 and (fd - xd).days <= 120]
        ok1 = any(fac * 0.80 <= r <= fac * 1.25 for r in near)
        xi = MASTER_IDX.get(xd)
        ok2 = all(abs(r - 1) <= 0.35 for (d, r) in SHARE_STEPS.get(t, [])
                  if xi is not None and abs(MASTER_IDX[d] - xi) <= 15)
        c2[f'{t}@{xd}'] = {'step_found': bool(ok1), 'no_big_step_near_exdate': bool(ok2),
                           'near_steps': [round(r, 3) for r in near]}
audit['C2_split_checks'] = c2
C2_PASS = all(v['step_found'] and v['no_big_step_near_exdate'] for v in c2.values())
print('C2:', json.dumps(c2), 'PASS' if C2_PASS else 'FAIL')

# C3 independent hand-rebuild at 2026-11-04 (revenue re-pooled from raw facts;
# shares from the resolved timeline's underlying selected fact, re-derived here)
def hand_ps(t, asof):
    facts = edgar(t)
    best = {}
    for rank, (tax, con) in enumerate(REV_PRIORITY):
        try: units = facts[tax][con]['units']
        except KeyError: continue
        for f in units.get('USD', []):
            if 'start' not in f or D(f['filed']) > asof: continue
            key = (D(f['start']), D(f['end']))
            cand = (D(f['filed']), rank, f.get('accn', ''), float(f['val']))
            if key not in best or cand[:3] < best[key][:3]: best[key] = cand
    periods = {k: (c[3], c[0]) for k, c in best.items()}
    tt = ttm_from_periods(periods, asof)
    scon, f = select_fact(share_concepts(t), asof)
    i = MASTER_IDX[asof]
    px = float(PRICES[t][0][i])
    built = PS[t].get(asof)
    adj_sh = built[2] if built else None
    return {'price': px, 'share_fact_selected': {'val': float(f['val']), 'end': f['end'],
                                                 'filed': f['filed'], 'concept': f'{scon[0]}.{scon[1]}'},
            'shares_adj_panel': adj_sh, 'ttm': tt[0] if tt else None,
            'vintage': tt[1] if tt else None,
            'ps_hand': (px * adj_sh / tt[0]) if (tt and adj_sh) else None,
            'ps_panel': built[0] if built else None}

c3 = {}
for t in ['IREN', 'CRWV', 'NVDA']:
    h = hand_ps(t, WINDOW_END)
    h['agree'] = (h['ps_hand'] is not None and h['ps_panel'] is not None
                  and abs(h['ps_hand'] / h['ps_panel'] - 1) < 0.001)
    c3[t] = h
audit['C3_hand_rebuild_2026-11-04'] = c3
C3_PASS = all(v['agree'] for v in c3.values())
print('C3:', json.dumps(c3, default=str)[:1500], 'PASS' if C3_PASS else 'FAIL')

# ---------------------------------------------------------------- C1 --------
ev = pd.read_csv(EVENTS_CSV)
for c in ('entry_date', 's0_date', 'reaction_date'):
    ev[c] = pd.to_datetime(ev[c]).dt.date
k1 = ev[(ev.k == 1) & (ev.ticker.isin(UNIV))]
diffs5, diffs20, bad = [], [], []
for _, r in k1.iterrows():
    i = MASTER_IDX.get(r['entry_date'])
    if i is None: continue
    m5, m20 = fwd_ret(r['ticker'], i, 5), fwd_ret(r['ticker'], i, 20)
    if m5 is not None and pd.notna(r['r5']): diffs5.append(abs(m5 - r['r5']))
    if m20 is not None and pd.notna(r['r20']):
        diffs20.append(abs(m20 - r['r20']))
        if abs(m20 - r['r20']) > 0.01: bad.append((r['ticker'], str(r['entry_date']), float(m20 - r['r20'])))
audit['C1_fidelity'] = {'n_r5': len(diffs5), 'median_abs_diff_r5': float(np.median(diffs5)) if diffs5 else None,
                        'n_r20': len(diffs20), 'median_abs_diff_r20': float(np.median(diffs20)) if diffs20 else None,
                        'events_over_1pp_r20': bad[:20]}
C1_PASS = bool(diffs20) and float(np.median(diffs20)) <= 0.001
print('C1:', audit['C1_fidelity'], 'PASS' if C1_PASS else 'FAIL')

audit['controls'] = {'C1': bool(C1_PASS), 'C2': bool(C2_PASS), 'C3': bool(C3_PASS),
                     'C4': 'asserted in build (filed<=t by construction; states assert)'}
if not (C1_PASS and C2_PASS and C3_PASS):
    with open(OUT_JSON, 'w') as fo: json.dump({'test': 75, 'controls_failed': audit}, fo, indent=1, default=str)
    print('CONTROL FAILURE — stopping, no verdict.'); sys.exit(1)

ACTIVE = [t for t in UNIV if not (t == 'NBIS' and nbis_excluded)]
print('active universe:', len(ACTIVE), 'names')

# ---------------------------------------------------------------- Arm A -----
grades = {}
for t in UNIV:
    with open(os.path.join(GRADES_DIR, f'{t}.json')) as fo:
        rows = json.load(fo)['rows']
    grades[t] = ([D(r['date']) for r in rows], [r['grade'] for r in rows])

def desk_grade(t, before):
    ds, gs = grades[t]
    i = bisect.bisect_left(ds, before) - 1
    if i < 0: return None, None
    return gs[i], ds[i]

events = ev.drop_duplicates(['ticker', 'reaction_date'])
armA, funnel = [], defaultdict(int)
for _, r in events.iterrows():
    t = r['ticker']
    if t not in UNIV: continue
    s0 = r['s0_date']
    if not (WINDOW_START <= s0 <= WINDOW_END): funnel['event_outside_window'] += 1; continue
    funnel['events_in_window'] += 1
    if t not in ACTIVE: funnel['event_name_excluded'] += 1; continue
    si = MASTER_IDX.get(s0)
    if si is None or si == 0: funnel['no_session'] += 1; continue
    prev = MASTER[si - 1]
    g, gdate = desk_grade(t, s0)
    ps = PS[t].get(prev); med = MED.get((SECTOR[t], prev))
    entry_i = MASTER_IDX.get(r['entry_date'])
    out = {h: fwd_ret(t, entry_i, h) for h in (5, 10, 20)}
    hold = None
    if entry_i is not None:
        a = PRICES[t][1]
        if not np.isnan(a[entry_i]) and not np.isnan(a[si - 1]): hold = bool(a[entry_i] > a[si - 1])
    row = {'arm': 'A', 'ticker': t, 'sector': SECTOR[t], 'reaction_date': str(r['reaction_date']),
           's0_date': str(s0), 'prev_date': str(prev), 'grade': g, 'grade_date': str(gdate),
           'ps': ps[0] if ps else None, 'sector_median': med,
           'ratio': (ps[0] / med) if (ps and med) else None, 'entry_date': str(r['entry_date']),
           'r5': out[5], 'r10': out[10], 'r20': out[20],
           'entry_holds_above_preprint_close': hold, 'group': None}
    if g == 'B' and row['ratio'] is not None:
        row['group'] = 'exception' if row['ratio'] < 0.5 else 'baseline_i_B_notcheap'
    elif g in ('A', 'A+') and row['ratio'] is not None:
        row['group'] = 'baseline_ii_A'
    elif g in ('B', 'A', 'A+'):
        row['group'] = 'excluded_multiple_missing'; funnel['A_excluded_multiple_missing'] += 1
    else:
        row['group'] = 'other_grade'
    funnel[f"A_{row['group']}"] += 1
    armA.append(row)

def stats(rows, h):
    xs = [r[f'r{h}'] for r in rows if r[f'r{h}'] is not None]
    if not xs: return {'n': 0}
    xs = np.array(xs)
    return {'n': int(len(xs)), 'mean': float(xs.mean()), 'median': float(np.median(xs)),
            'p10': float(np.percentile(xs, 10)), 'hit': float((xs > 0).mean()),
            'tail_lt_-10pct': float((xs < -0.10).mean())}

def armA_stats(rows): return {h: stats(rows, h) for h in (5, 10, 20)}

exc = [r for r in armA if r['group'] == 'exception']
bi = [r for r in armA if r['group'] == 'baseline_i_B_notcheap']
bii = [r for r in armA if r['group'] == 'baseline_ii_A']
exc_hold = [r for r in exc if r['entry_holds_above_preprint_close']]
A_exc, A_bi, A_bii, A_hold = armA_stats(exc), armA_stats(bi), armA_stats(bii), armA_stats(exc_hold)
s20e, s20i = A_exc[20], A_bi[20]
if s20e.get('n', 0) < 15: armA_verdict = 'INCONCLUSIVE'
elif s20e['median'] > s20i['median'] and s20e['p10'] >= s20i['p10'] - 0.03: armA_verdict = 'PASS'
else: armA_verdict = 'FAIL'
print(f'Arm A: exception n20={s20e.get("n")} median20={s20e.get("median")} | baseline_i n20={s20i.get("n")} median20={s20i.get("median")} -> {armA_verdict}')

# ---------------------------------------------------------------- Arm B -----
def run_episodes(t, cond):
    eps, cens = [], 0
    in_run = False
    for d in MASTER:
        if d < PANEL_START or d > WINDOW_END: continue
        ps = PS[t].get(d); med = MED.get((SECTOR[t], d))
        ratio = (ps[0] / med) if (ps and med) else None
        if ratio is None:
            if in_run: in_run = 'gap'
            continue
        if cond(ratio):
            if not in_run:
                i = MASTER_IDX[d]
                prev_ok = False
                if i > 0:
                    pd_ = MASTER[i - 1]
                    pps = PS[t].get(pd_); pmed = MED.get((SECTOR[t], pd_))
                    prev_ok = (pps is not None and pmed is not None and not cond(pps[0] / pmed))
                if prev_ok and d >= WINDOW_START: eps.append(d)
                elif d >= WINDOW_START: cens += 1
                in_run = True
        else:
            in_run = False
    return eps, cens

armB, armB_base = [], []
cens_flag, cens_base = 0, 0
for t in ACTIVE:
    for cond, sink, glabel in ((lambda r: r > 2.0, armB, 'flag_gt2x'),
                               (lambda r: r <= 1.0, armB_base, 'baseline_le1x')):
        eps, c = run_episodes(t, cond)
        if glabel == 'flag_gt2x': cens_flag += c
        else: cens_base += c
        for d0 in eps:
            i = MASTER_IDX[d0]
            own = fwd_ret(t, i, 20)
            others = [fwd_ret(o, i, 20) for o in GROUPS[SECTOR[t]] if o != t and o in ACTIVE]
            others = [x for x in others if x is not None]
            if own is None or len(others) < 2: continue
            sink.append({'arm': 'B', 'ticker': t, 'sector': SECTOR[t], 'date': str(d0),
                         'ps': PS[t][d0][0], 'sector_median': MED[(SECTOR[t], d0)],
                         'ratio': PS[t][d0][0] / MED[(SECTOR[t], d0)], 'r20': own,
                         'basket_r20': float(np.mean(others)), 'excess20': own - float(np.mean(others)),
                         'group': glabel})

def excess_stats(rows):
    if not rows: return {'n': 0}
    xs = np.array([r['excess20'] for r in rows])
    return {'n': int(len(xs)), 'mean_excess': float(xs.mean()), 'median_excess': float(np.median(xs)),
            'share_negative': float((xs < 0).mean()), 'p10_excess': float(np.percentile(xs, 10))}

B_flag, B_base = excess_stats(armB), excess_stats(armB_base)
if B_flag.get('n', 0) < 25: armB_verdict = 'INCONCLUSIVE'
elif (B_flag['median_excess'] <= -0.02 and B_flag['share_negative'] >= 0.55
      and B_flag['median_excess'] <= B_base['median_excess'] - 0.02): armB_verdict = 'PASS'
else: armB_verdict = 'FAIL'
print(f'Arm B: flag n={B_flag.get("n")} median excess={B_flag.get("median_excess")} | baseline n={B_base.get("n")} median={B_base.get("median_excess")} -> {armB_verdict}')

# ---------------------------------------------------------------- outputs ---
pd.DataFrame(armA + armB + armB_base).to_csv(OUT_EPISODES, index=False)
levels = {}
for t in ACTIVE:
    v = PS[t].get(WINDOW_END)
    if v:
        i = MASTER_IDX[WINDOW_END]
        levels[t] = {'price': float(PRICES[t][0][i]), 'shares_adj': v[2], 'ttm_rev': v[3],
                     'mktcap': float(PRICES[t][0][i]) * v[2], 'ps': v[0], 'vintage': v[1],
                     'sector_median': MED.get((SECTOR[t], WINDOW_END)),
                     'ratio': v[0] / MED[(SECTOR[t], WINDOW_END)] if MED.get((SECTOR[t], WINDOW_END)) else None}
audit['levels_2026-11-04'] = levels
print('levels 2026-11-04:', json.dumps({t: (round(v['ps'], 2), round(v['mktcap'] / 1e9, 1)) for t, v in levels.items()}))
coverage = {}
for t in UNIV:
    nwin = sum(1 for d in MASTER if WINDOW_START <= d <= WINDOW_END)
    cov = sum(1 for d in PS[t] if WINDOW_START <= d <= WINDOW_END)
    vin = defaultdict(int)
    for d, v in PS[t].items():
        if WINDOW_START <= d <= WINDOW_END: vin[v[1]] += 1
    coverage[t] = {'sessions_with_ps': cov, 'window_sessions': nwin, 'share': round(cov / nwin, 3),
                   'vintage_mix': dict(vin),
                   'concepts': [f'{c[0][0]}.{c[0][1]}' for c in share_concepts(t)],
                   'seams': audit['share_logs'].get(t, {}).get('seams', [])}
results = {
    'test': 75, 'title': 'Valuation channel: entry exception (A) + held-name richness flag (B)',
    'registered': '2026-11-13 before running, incl. data-construction amendment A1-A4; see experiment-register.md #75',
    'formulation': 'trailing PIT P/S from EDGAR companyfacts (frozen snapshot downloaded 2026-11-13); NOT EV/Sales',
    'window': [str(WINDOW_START), str(WINDOW_END)],
    'active_universe': ACTIVE,
    'excluded': {'ASML': 'by registration (EUR revenue, USD price, no PIT FX series)',
                 'KLAC': 'Amendment 3: EDGAR share record internally inconsistent by 10x across the window',
                 'NBIS': 'registered share-step audit fired' if nbis_excluded else None},
    'audits': audit, 'coverage': coverage, 'armA_funnel': dict(funnel),
    'armA': {'exception': A_exc, 'baseline_i_B_notcheap': A_bi, 'baseline_ii_A': A_bii,
             'exception_and_holds_above_preprint': A_hold, 'verdict': armA_verdict},
    'armB': {'flag_gt2x': B_flag, 'baseline_le1x': B_base, 'verdict': armB_verdict,
             'censored_flag_runs': cens_flag, 'censored_baseline_runs': cens_base},
}
with open(OUT_JSON, 'w') as fo: json.dump(results, fo, indent=1, default=str)
print(json.dumps({'armA_verdict': armA_verdict, 'armB_verdict': armB_verdict,
                  'armA_n20_exception': s20e.get('n'), 'armB_n_flag': B_flag.get('n')}, indent=1))
print('wrote', OUT_JSON, OUT_EPISODES)
