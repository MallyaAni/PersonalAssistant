#!/usr/bin/env bash
# Test #171, piece 1. First the rough version again, compared with the committed numbers, then, where #160 left its raw filings, the exact version and the final word. Free, nothing live. About ten minutes, 5 GB of memory.
#   bash test-171/run.sh
# Work files go to $WORK (default ~/test-165-work, shared with #165 to #170). RAW: folder with filings.csv.gz, closes.npz and FILINGS/ciks-used.csv (default test-160).
set -euo pipefail
cd "$(dirname "$0")"
W="${WORK:-$HOME/test-165-work}"; RAW="${RAW:-../test-160}"
export WORK="$W"
O="$W/out-171"; mkdir -p "$O"
P=python3; A="$W/pystock-data"; S="$W/cik-mapping/assets/cik_ticker.csv"
[ -d "$A" ] || git clone https://github.com/eliangcs/pystock-data "$A"
git -C "$A" checkout -q 79fd5f4
[ -d "$W/cik-mapping" ] || git clone https://github.com/janlukasschroeder/cik-mapping "$W/cik-mapping"
git -C "$W/cik-mapping" checkout -q e72e075
[ -f "$W/bars-fair.npz" ] || $P ../test-170/fair.py bars --archive "$A" --out "$W/bars-fair.npz"
[ -f "$W/rows-fair-1.npz" ] || $P ../test-170/fair.py rows --archive "$A" --sic "$S" --bars "$W/bars-fair.npz" --out "$W/rows-fair"
B=(--bars "$W/bars-fair.npz" --rows "$W/rows-fair")
$P per_share.py selftest
cp typical.json "$O/typical-committed.json"
$P per_share.py look "${B[@]}" --archive "$A" --sic "$S" > "$O/old-years.txt" 2> /dev/null
cmp typical.json "$O/typical-committed.json" && echo "old years rebuilt, typical.json identical"
$P per_share.py run "${B[@]}" --out "$O" > "$O/run.txt" 2> /dev/null
$P recheck.py "${B[@]}" --results "$O/results.json" 2> /dev/null | tail -16
$P after.py "${B[@]}" --archive "$A" --sic "$S" --out "$O" > "$O/after.txt" 2> /dev/null
if [ -f "$RAW/filings.csv.gz" ]; then
  $P per_share.py exact "${B[@]}" --filings "$RAW/filings.csv.gz" --closes "$RAW/closes.npz" --ciks "$RAW/FILINGS/ciks-used.csv" --out "$O/exact" 2> /dev/null | tee "$O/exact.txt"
else
  echo "no raw filings in $RAW, so the exact version was not run"
fi
$P - "$O" <<'PY'
import json, os, sys
o = sys.argv[1]
new, old = json.load(open(f"{o}/results.json")), json.load(open("results.json"))
off = [f"{k} {n} {j}" for k in ("order", "money") for n, x in old[k].items() for j, v in x.items() if isinstance(v, float) and abs(v - new[k][n][j]) > 1e-3 * max(1, abs(v))]
print(f"rough version: {sum(len(x) for k in ('order', 'money') for x in old[k].values())} figures, {len(off)} differ from the committed ones", off[:4] or "")
if os.path.exists(f"{o}/exact/results.json"):
    e, final = json.load(open(f"{o}/exact/results.json")), []
    for n, b in old["bars"].items():
        x = e["order"][n]
        ok = all(b.values()) and x["t"] >= 2 and min(x["halves"]) > 0
        final += [n] if ok else []
        print(f"{n:18s} rough {'met all bars' if all(b.values()) else 'missed a bar'} | exact {x['value']:+.4f} (t {x['t']:+.1f}), halves {x['halves'][0]:+.3f} {x['halves'][1]:+.3f} | {'PASS' if ok else 'no pass'}")
    print("FINAL, piece 1:", "PASSES ALONE with " + ", ".join(final) if final else "DOES NOT PASS, stays open")
sys.exit(len(off) > 0)
PY
