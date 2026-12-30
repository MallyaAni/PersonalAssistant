"""Independent check of Test #143, written from the registration text.

Needs only this folder and plain Python:  python3 test-143/claude_check.py
Reads reset, ticker, grade, ret and qqq_ret from rows.csv and works everything
out again. Shares no code with run_test_143.py. Exits 1 on any mismatch.
"""
import csv
import json
import math
import random
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROWS = list(csv.DictReader(open(HERE / "rows.csv")))
SAID = json.load(open(HERE / "results.json"))
FILE = json.load(open(HERE / "grade-letters.json"))
MEMORY = {"MU", "SNDK", "STX", "WDC", "DRAM"}

on = defaultdict(dict)                       # date -> ticker -> (letter, return %)
qqq = {}
for r in ROWS:
    on[r["reset"]][r["ticker"]] = (r["grade"], 100 * float(r["ret"]))
    qqq[r["reset"]] = 100 * float(r["qqq_ret"])
DATES = sorted(on)


def mean(x):
    return sum(x) / len(x)


def tval(x):
    m = mean(x)
    return m / math.sqrt(sum((v - m) ** 2 for v in x) / (len(x) - 1) / len(x))


BOARD = {d: mean([v for _, v in on[d].values()]) for d in DATES}


def spread(cost=0.10, dates=DATES):
    """A/A+ average minus B/C average, one number per date, after cost."""
    out = []
    for d in dates:
        hi = [v for g, v in on[d].values() if g in ("A", "A+")]
        lo = [v for g, v in on[d].values() if g in ("B", "C")]
        out.append(mean(hi) - mean(lo) - cost)
    return out


bad = []


def same(label, mine, theirs):
    ok = abs(mine - theirs) < 1e-9
    bad.extend([] if ok else [label])
    print(f"  {label:34s} {mine:+8.3f}   reported {theirs:+8.3f}   {'same' if ok else 'DIFFERENT'}")


print("1. The rows")
where = {d: i for i, d in enumerate(FILE["resets"])}
wrong = sum(FILE["letters"][r["ticker"]][where[r["reset"]]] != r["grade"] for r in ROWS)
twice = len(ROWS) - len({(r["reset"], r["ticker"]) for r in ROWS})
memory = {r["ticker"] for r in ROWS} & MEMORY
print(f"  {len(ROWS)} rows, {len(DATES)} dates, {twice} duplicates, memory names {sorted(memory) or 'none'}, "
      f"{wrong} letters differ from the committed letters file")
if twice or memory or wrong:
    bad.append("rows")

print("2. The registered result")
p, h = spread(), len(DATES) // 2
S = SAID["primary_net_0.10pct"]
same("A/A+ minus B/C, points", mean(p), 100 * S["mean_spread_net"])
same("t", tval(p), S["t"])
same("median", sorted(p)[len(p) // 2], 100 * S["median_spread"])
same("share of dates above zero, %", 100 * mean([v > 0 for v in p]), 100 * S["win_rate_resets"])
same("first half", mean(spread(dates=DATES[:h])), 100 * SAID["first_half"]["mean_spread_net"])
same("second half", mean(spread(dates=DATES[h:])), 100 * SAID["second_half"]["mean_spread_net"])
same("at 0.25% cost", mean(spread(0.25)), 100 * SAID["stress_0.25pct"]["mean_spread_net"])
for name, pick in (("up", lambda d: qqq[d] > 0), ("down", lambda d: qqq[d] <= 0)):
    same(f"dates before QQQ went {name}", mean(spread(dates=[d for d in DATES if pick(d)])),
         100 * SAID["regime"]["qqq_fwd_" + name]["mean_spread_net"])
for g in ("A+", "A", "B", "C"):
    x = [v - BOARD[d] for d in DATES for k, v in on[d].values() if k == g]
    y = [v - qqq[d] for d in DATES for k, v in on[d].values() if k == g]
    same(f"{g} against the list ({len(x)} rows)", mean(x), 100 * SAID["buckets"][g]["board_rel_mean"])
    same(f"{g} against QQQ", mean(y), 100 * SAID["buckets"][g]["excess_qqq_mean"])

print("3. What the A+ number is made of")
cells = [(t, d, v - BOARD[d]) for d in DATES for t, (g, v) in on[d].items() if g == "A+"]
total, by_name = sum(x for *_, x in cells), defaultdict(list)
for t, _, x in cells:
    by_name[t].append(x)
print(f"  {len(cells)} rows, {len(by_name)} names, {len(cells) / len(DATES):.1f} names a date")
for t, x in sorted(by_name.items(), key=lambda kv: -sum(kv[1]))[:4]:
    print(f"  {t:5s} {len(x):3d} rows  average {mean(x):+6.1f}  share of the total {100 * sum(x) / total:3.0f}%")
t, d, x = max(cells, key=lambda c: c[2])
print(f"  best single row: {t} {d} {x:+.1f}, {100 * x / total:.0f}% of the total")


def plus(drop=(), skip=()):
    """A+ average minus the average of everything else, one number per date."""
    out = []
    for d in DATES:
        a = [v for t, (g, v) in on[d].items() if g == "A+" and t not in drop]
        b = [v for t, (g, v) in on[d].items() if g != "A+" and t not in drop]
        if a and d not in skip:
            out.append((d, mean(a) - mean(b)))
    return out


for label, x in (("all names", plus()), ("without APLD", plus(drop=("APLD",))),
                 ("without the best date", plus(skip=(d,)))):
    v = [y for _, y in x]
    e, l = [y for k, y in x if k < DATES[h]], [y for k, y in x if k >= DATES[h]]
    m, sd = mean(v), mean(v) / tval(v) * math.sqrt(len(v))
    print(f"  A+ minus the rest, {label:22s} {m:+.2f}  t {tval(v):.2f}  halves {mean(e):+.2f} / {mean(l):+.2f}"
          f"  dates to confirm it: {(2.8 * sd / m) ** 2:.0f}")

print("4. Luck")
rng, seen, best = random.Random(143), tval([y for _, y in plus()]), 0
for _ in range(1000):
    acc = defaultdict(list)
    for d in DATES:
        letters = [g for g, _ in on[d].values()]
        rng.shuffle(letters)
        s, n = defaultdict(float), Counter(letters)
        for g, (_, v) in zip(letters, on[d].values()):
            s[g] += v
        whole = sum(s.values())
        for g in n:
            acc[g].append(s[g] / n[g] - (whole - s[g]) / (len(letters) - n[g]))
    best += max(tval(x) for x in acc.values()) >= seen
print(f"  with letters dealt at random, the best of the four grades looks this good {best / 10:.0f}% of the time")

print("\nRESULT:", f"MISMATCH in {bad}" if bad else "every recomputed number matches results.json; the test FAILS as reported")
sys.exit(bool(bad))
