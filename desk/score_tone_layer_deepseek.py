#!/usr/bin/env python3
"""
Test #46 — DeepSeek reader for the #41 tone layer (reader-swap re-run).

Scores the SAME 929 EDGAR EX-99.1 releases as test #41, with the SAME
repo prompt (release_tone/3 — tone_layer/RUBRIC.md is the prompt body
verbatim, = repo_port/reference/release_tone_prompt.md below its marker
line) and the SAME output contract as the repo's own reader
(repo_port/reference/release_tone.py: system = rendered prompt, user =
release text truncated at 24,000 chars, temperature 0.0, max_tokens 300,
JSON-schema-constrained output, values clipped per _clip/_opt).

The ONLY change vs #41 is the reader: DeepSeek (deepseek-v4.1-flash-1017,
vLLM on Ani's DGX Spark, reached over her Tailscale network through the
runtime tunnel proxy) instead of Muse. Corpus, rubric, parsing and
clipping are identical, so the downstream analysis is apples-to-apples.

Checkpointing: every scored release is appended to
tone_layer_deepseek/checkpoint.jsonl immediately; a restarted run skips
(ticker, accession) pairs already present. Failures (after retries) go
to tone_layer_deepseek/failures.jsonl and are re-attempted on the next
run. Concurrency is capped at 3 in flight (her hardware).

Usage:
  python3 score_tone_layer_deepseek.py [--limit N] [--tickers T1,T2]
                                       [--assemble-only]
"""
import argparse, json, os, sys, threading, time
import urllib.request, urllib.error
from concurrent.futures import ThreadPoolExecutor, as_completed

FILES = "/home/hatch/workspace/goals/daily-end-of-day-stock-analysis/files"
SRC_DIR = f"{FILES}/tone_layer"
OUT_DIR = f"{FILES}/tone_layer_deepseek"
CKPT = f"{OUT_DIR}/checkpoint.jsonl"
FAIL = f"{OUT_DIR}/failures.jsonl"
MODEL = "deepseek-v4.1-flash-1017"
MODEL_LABEL = "deepseek-v4.1-flash-1017 (DeepSeek via vLLM, DGX Spark)"
BASE = "https://animallya-spark1.tail5a235a.ts.net/v1"
MAX_TOKENS = 300  # repo release_tone.py default

RUBRIC = open(f"{SRC_DIR}/RUBRIC.md").read()

# The repo's JSON schema (release_tone.py _schema(), verbatim).
def _schema():
    bounded = {"type": "number", "minimum": -1, "maximum": 1}
    optional = {"type": ["number", "null"], "minimum": 0, "maximum": 1_000_000}
    net_income = {"type": ["number", "null"], "minimum": -100_000, "maximum": 1_000_000}
    margin = {"type": ["number", "null"], "minimum": -1000, "maximum": 100}
    return {
        "title": "ReleaseTone", "type": "object", "additionalProperties": False,
        "required": ["guidance", "demand", "pricing", "capex", "supply_constrained",
                     "summary", "quarter_end", "revenue_usd_m", "eps_usd",
                     "net_income_usd_m", "gross_margin_pct"],
        "properties": {
            "guidance": bounded, "demand": bounded, "pricing": bounded, "capex": bounded,
            "supply_constrained": {"type": "number", "minimum": 0, "maximum": 1},
            "summary": {"type": "string", "minLength": 5, "maxLength": 240},
            "quarter_end": {"type": ["string", "null"], "format": "date"},
            "revenue_usd_m": optional,
            "eps_usd": {"type": ["number", "null"]},
            "net_income_usd_m": net_income,
            "gross_margin_pct": margin}}

# Repo clipping (release_tone.py _clip/_opt, verbatim semantics).
def _clip(value, low, high):
    return float(min(high, max(low, float(value))))

def _opt(value, low, high):
    if value is None:
        return None
    return float(min(high, max(low, float(value))))

def _proxy_opener():
    hp = os.environ["HTTPS_PROXY"]
    tunnel = hp.rsplit(":", 1)[0] + ":3130"  # same host/creds, tunnel port
    return urllib.request.build_opener(
        urllib.request.ProxyHandler({"http": tunnel, "https": tunnel}))

_lock = threading.Lock()
_mode = {"schema_ok": True}  # flips to json_object fallback on a 400

def call_deepseek(text):
    """One repo-contract chat call; returns the parsed payload dict."""
    body = {
        "model": MODEL, "temperature": 0.0, "max_tokens": MAX_TOKENS,
        "messages": [{"role": "system", "content": RUBRIC},
                     {"role": "user", "content": text}]}
    if _mode["schema_ok"]:
        body["response_format"] = {"type": "json_schema", "json_schema": {
            "name": "ReleaseTone", "schema": _schema(), "strict": True}}
    else:
        body["response_format"] = {"type": "json_object"}
    req = urllib.request.Request(
        f"{BASE}/chat/completions",
        data=json.dumps(body).encode(),
        headers={"Authorization": "Bearer local",
                 "Content-Type": "application/json"})
    with _proxy_opener().open(req, timeout=600) as resp:
        out = json.loads(resp.read())
    content = out["choices"][0]["message"]["content"]
    return json.loads(content)

def score_one(item):
    """Score one release with retries; returns (record, error_or_None)."""
    t, rel = item
    text = open(f"{SRC_DIR}/inputs/{t}__{rel['accession']}.txt").read()
    last_err = None
    for attempt in range(4):
        try:
            p = call_deepseek(text)
            qe = p.get("quarter_end")
            if qe is not None:
                try:
                    import datetime as _dt
                    _dt.date.fromisoformat(str(qe))
                except Exception:
                    qe = None
            rec = {
                "ticker": t, "accession": rel["accession"],
                "reaction_date": rel["reaction_date"],
                "guidance": _clip(p["guidance"], -1, 1),
                "demand": _clip(p["demand"], -1, 1),
                "pricing": _clip(p["pricing"], -1, 1),
                "capex": _clip(p["capex"], -1, 1),
                "supply_constrained": _clip(p["supply_constrained"], 0, 1),
                "summary": str(p["summary"])[:240],
                "quarter_end": qe,
                "revenue_usd_m": _opt(p.get("revenue_usd_m"), 0, 1_000_000),
                "eps_usd": _opt(p.get("eps_usd"), -1000, 100_000),
                "net_income_usd_m": _opt(p.get("net_income_usd_m"), -100_000, 1_000_000),
                "gross_margin_pct": _opt(p.get("gross_margin_pct"), -1000, 100),
                "truncated": bool(rel.get("truncated", False))}
            return rec, None
        except urllib.error.HTTPError as e:
            last_err = f"HTTP {e.code}: {e.read()[:200]!r}"
            if e.code == 400 and _mode["schema_ok"]:
                with _lock:
                    _mode["schema_ok"] = False
                print("NOTE: json_schema mode rejected (400) — falling back "
                      "to json_object mode for all subsequent calls", flush=True)
                continue
            time.sleep(2 * (attempt + 1))
        except Exception as e:  # transport errors, JSON parse failures
            last_err = f"{type(e).__name__}: {e}"
            time.sleep(2 * (attempt + 1))
    return None, last_err

def corpus(only_tickers=None):
    items = []
    for fn in sorted(os.listdir(SRC_DIR)):
        if not fn.endswith("_releases.json"):
            continue
        t = fn[:-len("_releases.json")]
        if only_tickers and t not in only_tickers:
            continue
        doc = json.load(open(f"{SRC_DIR}/{fn}"))
        for rel in doc["releases"]:
            if rel.get("text"):
                items.append((t, rel))
    return items

def load_done():
    done = {}
    if os.path.exists(CKPT):
        for line in open(CKPT):
            line = line.strip()
            if line:
                r = json.loads(line)
                done[(r["ticker"], r["accession"])] = r
    return done

def assemble(done):
    """Write tone_layer_deepseek/<T>.json in #41's format, releases-file order."""
    by_ticker = {}
    for (t, _acc), r in done.items():
        by_ticker.setdefault(t, {})[r["accession"]] = r
    total = 0
    for fn in sorted(os.listdir(SRC_DIR)):
        if not fn.endswith("_releases.json"):
            continue
        t = fn[:-len("_releases.json")]
        doc = json.load(open(f"{SRC_DIR}/{fn}"))
        recs = []
        for rel in doc["releases"]:
            if rel.get("text") and rel["accession"] in by_ticker.get(t, {}):
                r = by_ticker[t][rel["accession"]]
                recs.append({k: r[k] for k in (
                    "accession", "reaction_date", "guidance", "demand", "pricing",
                    "capex", "supply_constrained", "summary", "quarter_end",
                    "revenue_usd_m", "eps_usd", "net_income_usd_m",
                    "gross_margin_pct", "truncated")})
        if recs:
            with open(f"{OUT_DIR}/{t}.json", "w") as f:
                json.dump({"ticker": t, "model": MODEL_LABEL,
                           "prompt_version": "release_tone/3",
                           "records": recs}, f, indent=1)
            total += len(recs)
    return total

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--tickers", type=str, default=None)
    ap.add_argument("--assemble-only", action="store_true")
    args = ap.parse_args()
    os.makedirs(OUT_DIR, exist_ok=True)
    done = load_done()
    if args.assemble_only:
        print(f"assembled {assemble(done)} records from {len(done)} checkpoint rows")
        return
    only = set(args.tickers.split(",")) if args.tickers else None
    items = corpus(only)
    todo = [(t, r) for (t, r) in items if (t, r["accession"]) not in done]
    if args.limit:
        todo = todo[:args.limit]
    print(f"corpus {len(items)} releases; already scored {len(done)}; "
          f"to score now {len(todo)}", flush=True)
    n_ok = n_fail = 0
    with open(CKPT, "a") as ck, ThreadPoolExecutor(max_workers=3) as ex:
        futs = {ex.submit(score_one, it): it for it in todo}
        for fut in as_completed(futs):
            t, rel = futs[fut]
            rec, err = fut.result()
            if rec is not None:
                with _lock:
                    ck.write(json.dumps(rec) + "\n"); ck.flush()
                n_ok += 1
                if n_ok % 25 == 0:
                    print(f"  scored {n_ok} (fails {n_fail})", flush=True)
            else:
                with open(FAIL, "a") as ff:
                    ff.write(json.dumps({"ticker": t, "accession": rel["accession"],
                                         "error": err}) + "\n")
                n_fail += 1
                print(f"  FAIL {t} {rel['accession']}: {err}", flush=True)
    done = load_done()
    total = assemble(done)
    print(f"DONE scoring: ok {n_ok}, fail {n_fail}; checkpoint rows {len(done)}; "
          f"assembled records {total}", flush=True)

if __name__ == "__main__":
    main()
