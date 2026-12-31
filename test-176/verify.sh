#!/usr/bin/env bash
# Tests #172 to #176 again from public data, each compared with the committed numbers. Run test-171/run.sh first, it builds the lists. Free, nothing live. About twenty minutes, 6 GB of memory.
#   bash test-176/verify.sh
# Work files go to $WORK (default ~/test-165-work, shared with #165 to #171). THIRD: the thirty-year price file of #154 (test-154/build_google.py). Without it #175 is left out.
set -euo pipefail
cd "$(dirname "$0")/.."
W="${WORK:-$HOME/test-165-work}"; export WORK="$W"; THIRD="${THIRD:-$W/google.npz}"
P=python3; A="$W/pystock-data"; S="$W/cik-mapping/assets/cik_ticker.csv"; B=(--bars "$W/bars-fair.npz" --rows "$W/rows-fair"); F=(--fresh-bars "$W/bars-fresh.npz" --fresh-rows "$W/rows-fresh")
[ -f "$W/rows-fair-1.npz" ] || { echo "run test-171/run.sh first"; exit 1; }
[ -f "$W/bars-fresh.npz" ] || $P test-174/fresh.py bars --archive "$A" --out "$W/bars-fresh.npz"
[ -f "$W/rows-fresh-1.npz" ] || $P test-174/fresh.py rows --archive "$A" --sic "$S" --bars "$W/bars-fresh.npz" --out "$W/rows-fresh"
for t in test-172/business.py test-173/exits.py test-175/analyst.py; do $P "$t" selftest; done
O="$W/out-172-176"; mkdir -p "$O"
same() { $P - "$1" "$2" "$3" <<'PY'
import json, sys
def flat(d, p=""):
    if isinstance(d, dict): return [x for k, v in d.items() for x in flat(v, f"{p}/{k}")]
    if isinstance(d, list): return [x for k, v in enumerate(d) for x in flat(v, f"{p}/{k}")]
    return [(p, d)]
new, old = (dict(flat(json.load(open(f)))) for f in sys.argv[2:4])
off = [k for k, v in old.items() if k in new or not k.startswith("/1995") if not (v == new.get(k) or isinstance(v, float) and isinstance(new.get(k), float) and abs(v - new[k]) < 1e-3 * max(1, abs(v)))]
print(f"{sys.argv[1]}: {len(old)} figures, {len(off)} differ from the committed ones", off[:3] or "")
sys.exit(len(off) > 0)
PY
}
$P test-172/business.py run "${B[@]}" --out "$O/172" > "$O/172.txt" 2> /dev/null; same "#172" "$O/172/results.json" test-172/results.json
$P test-172/recheck.py "${B[@]}" --results "$O/172/results.json" 2> /dev/null | tail -5
$P test-173/exits.py run "${B[@]}" $([ -f "$THIRD" ] && echo --third "$THIRD") --out "$O/173" > "$O/173.txt" 2> /dev/null; same "#173" "$O/173/results.json" test-173/results.json
$P test-173/recheck.py --results "$O/173/results.json" 2> /dev/null | tail -8
$P test-174/fresh.py run --archive "$A" --sic "$S" --bars "$W/bars-fresh.npz" --rows "$W/rows-fresh" --main "$W/bars-fair.npz" --out "$O/174" > "$O/174.txt" 2> /dev/null; same "#174" "$O/174/results.json" test-174/results.json
if [ -f "$THIRD" ]; then
  $P test-175/analyst.py run "${B[@]}" "${F[@]}" --third "$THIRD" --out "$O/175" > "$O/175.txt" 2> /dev/null; same "#175" "$O/175/results.json" test-175/results.json
  $P test-175/recheck.py --bars "$W/bars-fair.npz" --results "$O/175/results.json" 2> /dev/null | tail -8
else
  echo "#175 left out: no thirty-year price file at $THIRD"
fi
$P test-176/value.py run "${B[@]}" "${F[@]}" --out "$O/176" > "$O/176.txt" 2> /dev/null; same "#176" "$O/176/results.json" test-176/results.json
echo "all verdicts:"; grep -h "^PIECE\|^FRESH" "$O"/17?.txt | sort -u
