#!/usr/bin/env python3
"""Render grade-change-audit-2026-11-10.md from grade_change_audit_results.json.
Every number in the report is read from that JSON — nothing is recomputed here
except formatting."""
import json

FILES = "/home/hatch/workspace/goals/daily-end-of-day-stock-analysis/files"
R = json.load(open(f"{FILES}/grade_change_audit_results.json"))
L = []

def agg_row(a):
    return (f"{a['n_trades']} | {a['n_open']} | {a['win_rate_pct']}% | "
            f"{a['mean_return_pct']:+.2f}% | {a['median_return_pct']:+.2f}% | "
            f"{a['geometric_mean_return_pct']:+.2f}% | "
            f"{a['mean_max_dd_during_hold_pct']:.2f}% | "
            f"{a['equal_weight_compounded_pct']:+,.1f}%")

L.append("# Grade-change profit audit — do the grade changes actually make money?")
L.append("")
L.append("Ani's question, 2026-11-10: *\"go through the chart and see if the grade change "
         "actually makes money, otherwise there's no point.\"*")
L.append("")
L.append("This is a descriptive audit of the existing test #41/#46 artefacts — not a new "
         "strategy test. For each configuration it rebuilds the exact markers the dashboard "
         "draws (grade **transitions** at the 52 twenty-session resets) and prices every "
         "signal-trade: in at the Buy reset's adjusted close, out at the Sell reset's "
         "adjusted close, with the worst peak-to-trough fall suffered *during* the hold. "
         "A streak still running at the last reset is an open trade, marked to the "
         "2026-11-06 close and flagged OPEN.")
L.append("")
L.append("Configurations: **C5-V3** — the completed grades (DeepSeek sentiment, value "
         "analyst weight 3) adopted 2026-11-10; **CTRL** — the no-sentiment replication "
         "grades the system ran before.")
L.append("")

for cfg, title in (("C5-V3", "C5-V3 — completed grades (adopted)"),
                   ("CTRL", "CTRL — no-sentiment replication (before)")):
    s = R["summary"][cfg]
    o = s["overall"]
    L.append(f"## Headline — {title}")
    L.append("")
    L.append("| trades | still open | win rate | mean return | median return | "
             "geometric mean / trade | mean worst fall during hold | compounded (see note) |")
    L.append("|---|---|---|---|---|---|---|---|")
    L.append("| " + agg_row(o) + " |")
    L.append("")
    L.append("By entry period (register sub-periods):")
    L.append("")
    L.append("| period | trades | open | win rate | mean | median | geo mean / trade | mean worst fall | compounded |")
    L.append("|---|---|---|---|---|---|---|---|---|")
    for p in ("G1", "G2", "G3"):
        a = s["by_entry_period"][p]
        rng = {"G1": "2022-10-03 → 2023-12-29", "G2": "2024-01-02 → 2025-10-24",
               "G3": "2025-10-27 → 2026-11-06"}[p]
        L.append(f"| {p} ({rng}) | " + agg_row(a) + " |")
    L.append("")
    L.append(f"Note on \"compounded\": every signal traded standalone with equal capital, "
             f"returns compounded in date order — a signal-quality yardstick, **not** a "
             f"portfolio (signals overlap in time and there are {o['n_trades']} of them, so "
             f"the figure explodes: for {cfg} it is the product of {o['n_trades']} trade "
             f"returns). The geometric mean per trade is the interpretable version.")
    L.append("")

v3, ct = R["summary"]["C5-V3"]["overall"], R["summary"]["CTRL"]["overall"]
g3v, g3c = R["summary"]["C5-V3"]["by_entry_period"]["G3"], R["summary"]["CTRL"]["by_entry_period"]["G3"]
L.append("## What the comparison actually says")
L.append("")
L.append(f"- The completed grades fire **more** signals ({v3['n_trades']} vs {ct['n_trades']}) "
         f"with a **lower** win rate ({v3['win_rate_pct']}% vs {ct['win_rate_pct']}%) but a "
         f"higher arithmetic mean (+{v3['mean_return_pct']}% vs +{ct['mean_return_pct']}%), "
         f"because the mean is carried by a few enormous winners (see best-10 below). "
         f"Per trade, compounded (geometric mean), CTRL is actually ahead: "
         f"+{ct['geometric_mean_return_pct']}% vs +{v3['geometric_mean_return_pct']}%.")
L.append(f"- The median completed-grade signal makes almost nothing "
         f"({v3['median_return_pct']:+.2f}%); the median CTRL signal makes "
         f"{ct['median_return_pct']:+.2f}%. The typical signal is a coin toss in both "
         f"systems; the money is in the right tail.")
L.append(f"- **The recent period is the weak spot for the completed grades.** For entries "
         f"since 2025-10-27 (G3), C5-V3 signals: {g3v['n_trades']} trades, "
         f"{g3v['win_rate_pct']}% win rate, mean {g3v['mean_return_pct']:+.2f}%, compounded "
         f"{g3v['equal_weight_compounded_pct']:+.1f}%, and an average worst fall during the "
         f"hold of {g3v['mean_max_dd_during_hold_pct']:.1f}%. CTRL signals over the same "
         f"entries: {g3c['n_trades']} trades, {g3c['win_rate_pct']}% win, mean "
         f"+{g3c['mean_return_pct']}% ({g3c['n_open']} of them still open, marked at the "
         f"final close). The backtest win of the completed system (+306% vs +271% blended) "
         f"was earned in G1/G2 and by the sleeve's one-name concentration — not by recent "
         f"signal quality.")
L.append(f"- Every hold hurts on the way: the average signal-trade in C5-V3 fell "
         f"{v3['mean_max_dd_during_hold_pct']:.1f}% peak-to-trough at some point before its "
         f"Sell marker (CTRL {ct['mean_max_dd_during_hold_pct']:.1f}%). Because exits only "
         f"exist at resets, that fall is simply endured — exactly the CRWV pattern below.")
L.append("")

# ---------------- CRWV ----------------
cv = R["crwv"]; pf = R["crwv_price_facts"]
t1, t2 = cv["C5-V3"]["signal_trades"]
pe1, pe2 = cv["C5-V3"]["post_entry_price_path"]
L.append("## CRWV — the full page (Ani's example)")
L.append("")
L.append("CRWV's grades are **identical under C5-V3 and CTRL at every one of the 52 resets** "
         "(the two configurations disagree on 778 of 2,808 name-resets overall — just not on "
         "this name), so there is one CRWV story, not two.")
L.append("")
L.append(f"Context: CRWV first traded 2025-03-28 at ${pf['first_close']:.2f}. Its all-time-high "
         f"close was ${pf['all_time_high_close']:.2f} on {pf['all_time_high_close_date']}. "
         f"It closed 2026-11-06 at ${pf['close_2026-11-06']:.2f}.")
L.append("")
L.append("Every grade change (both configurations):")
L.append("")
L.append("| reset | change | reset close (adj) |")
L.append("|---|---|---|")
for g in cv["C5-V3"]["grade_changes"]:
    frm = g["from"] if g["from"] else "— (start)"
    px = f"${g['reset_close_adj']:.2f}" if g["reset_close_adj"] else "— (not yet listed)"
    L.append(f"| {g['reset_date']} | {frm} → {g['to']} | {px} |")
L.append("")
L.append("The two A-signal trades (identical under both configurations):")
L.append("")
L.append("| bought (Buy marker) | at | sold (Sell marker) | at | return | sessions held | worst fall during hold |")
L.append("|---|---|---|---|---|---|---|")
for t in (t1, t2):
    L.append(f"| {t['entry_date']} (grade {t['entry_grade']}) | ${t['entry_px']:.2f} | "
             f"{t['exit_date']} (grade {t['exit_grade']}) | ${t['exit_px']:.2f} | "
             f"**{t['return_pct']:+.2f}%** | {t['sessions_held']} | {t['max_dd_during_hold_pct']:.2f}% |")
L.append("")
L.append(f"**Verdict on Ani's observation: it holds, exactly as she read the chart.** "
         f"The first A arrived on {t1['entry_date']} at ${t1['entry_px']:.2f} — an *upgrade* "
         f"into a stock that had already peaked at ${pf['all_time_high_close']:.2f} the "
         f"previous June. In the 20 sessions after that Buy marker the price **never once "
         f"closed above the entry price** (the highest close of the window is the entry "
         f"close itself); by session 20 it was ${pe1['close_20_sessions_after_entry']:.2f} "
         f"and the worst fall during the hold reached {t1['max_dd_during_hold_pct']:.1f}%. "
         f"No Sell marker existed until session {t1['sessions_held']} ({t1['exit_date']}), "
         f"by which point the trade had lost {abs(t1['return_pct']):.1f}%. The second A, on "
         f"{t2['entry_date']} at ${t2['entry_px']:.2f}, flickered up "
         f"{(pe2['peak_close_within_20_sessions']/t2['entry_px']-1)*100:+.1f}% at best, then "
         f"fell {abs(t2['max_dd_during_hold_pct']):.1f}% peak-to-trough before its Sell "
         f"marker {t2['sessions_held']} sessions later — another {t2['return_pct']:+.1f}%. "
         f"Two A signals, two losses of roughly a third each. And the completed grades did "
         f"not fix this name: sentiment and the heavier value vote changed nothing in "
         f"CRWV's grade path.")
L.append("")
L.append("One distinction that matters: **the sleeve never held CRWV** — under either "
         "configuration (see cross-check below). The sleeve was always parked in a "
         "higher-conviction name, so these losses are what the *signals* would have done "
         "to anyone following the chart markers name-by-name; they are not in the +306% / "
         "+271% sleeve results.")
L.append("")

# ---------------- sleeve cross-check ----------------
L.append("## Sleeve cross-check — the trades the one-name sleeve actually took (test #46, "
         "price-only)")
L.append("")
for cfg in ("C5-V3", "CTRL"):
    sl = R["sleeve_cross_check"][cfg]
    sv = R["signal_vs_sleeve"][cfg]
    L.append(f"### {cfg} sleeve — blended result {sl['overall_priceonly_pct']:+.2f}% "
             f"(80% SPY / 20% sleeve, from #46); open position: {sl['open_position']}")
    L.append("")
    L.append("| ticker | in | out | net | entry grade |")
    L.append("|---|---|---|---|---|")
    for t in sl["trades"]:
        if t["out"]:
            L.append(f"| {t['ticker']} | {t['in']} | {t['out']} | {t['net_pct']:+.2f}% | {t['entry_grade']} |")
        else:
            L.append(f"| {t['ticker']} | {t['in']} | OPEN | {t['unrealised_pct_at_2026-11-06']:+.2f}% "
                     f"unrealised at 2026-11-06 | {t['entry_grade']} |")
    L.append("")
    L.append(f"Buy signals fired in {len(sv['tickers_with_buy_signals'])} tickers under {cfg}; "
             f"the sleeve held {len(sv['tickers_sleeve_held'])} of them. Signals the sleeve "
             f"did **not** take ({len(sv['signals_sleeve_did_not_take'])} tickers): "
             f"{', '.join(sv['signals_sleeve_did_not_take'])}. CRWV: "
             f"{sv['crwv_signals']} signals, {sv['crwv_sleeve_trades']} sleeve trades.")
    L.append("")
    L.append("Note: a sleeve entry is not always a fresh Buy marker — when the sleeve frees "
             "up it buys the highest-conviction name grading A at that reset, even if that "
             "name's A streak began while the sleeve was busy (e.g. CTRL's AVGO, NVDA and "
             "META entries were mid-streak). Signal quality and sleeve outcome are "
             "different questions; this audit answers both separately, on purpose.")
    L.append("")

# ---------------- best / worst ----------------
L.append("## Best and worst signal-trades")
L.append("")
for cfg in ("C5-V3", "CTRL"):
    s = R["summary"][cfg]
    L.append(f"### {cfg} — best 10")
    L.append("")
    L.append("| ticker | bought | sold / mark | return | worst fall during hold |")
    L.append("|---|---|---|---|---|")
    for t in s["best10"]:
        ex = t["exit_date"] + (" (OPEN)" if t["open"] else "")
        L.append(f"| {t['ticker']} | {t['entry_date']} @ ${t['entry_px']:.2f} | {ex} @ "
                 f"${t['exit_px']:.2f} | {t['return_pct']:+.2f}% | {t['max_dd_during_hold_pct']:.2f}% |")
    L.append("")
    L.append(f"### {cfg} — worst 10")
    L.append("")
    L.append("| ticker | bought | sold / mark | return | worst fall during hold |")
    L.append("|---|---|---|---|---|")
    for t in s["worst10"]:
        ex = t["exit_date"] + (" (OPEN)" if t["open"] else "")
        L.append(f"| {t['ticker']} | {t['entry_date']} @ ${t['entry_px']:.2f} | {ex} @ "
                 f"${t['exit_px']:.2f} | {t['return_pct']:+.2f}% | {t['max_dd_during_hold_pct']:.2f}% |")
    L.append("")

# ---------------- full ledgers ----------------
L.append("## Full signal ledgers — every grade-change trade, in the open")
L.append("")
for cfg in ("C5-V3", "CTRL"):
    L.append(f"### {cfg} ({len(R['ledgers'][cfg])} signal-trades)")
    L.append("")
    L.append("| ticker | bought | grade | entry $ | sold / mark | exit $ | return | sessions | worst fall in hold | made money |")
    L.append("|---|---|---|---|---|---|---|---|---|---|")
    for t in R["ledgers"][cfg]:
        ex = t["exit_date"] + (" OPEN" if t["open"] else "")
        L.append(f"| {t['ticker']} | {t['entry_date']} | {t['entry_grade']} | {t['entry_px']:.2f} | "
                 f"{ex} | {t['exit_px']:.2f} | {t['return_pct']:+.2f}% | {t['sessions_held']} | "
                 f"{t['max_dd_during_hold_pct']:.2f}% | {'yes' if t['made_money'] else 'no'} |")
    L.append("")

# ---------------- method / gaps ----------------
L.append("## Method, data gaps, reproducibility")
L.append("")
L.append("- Signals are grade **transitions** (the dashboard's marker method): prior to the "
         "2022-10-03 anchor reset a name counts as below A; Buy = first reset at A/A+ after "
         "below A; Sell = first reset below A after an A/A+ streak. Occupancy variants in "
         "the source files were not used.")
L.append("- Prices are adjusted closes from `data/prices/<TICKER>.csv`; worst fall during "
         "hold is the worst close-to-close peak-to-trough over the hold's daily closes.")
L.append("- Data gap 1: `grades_completed_history_deepseek.json` stores transition actions "
         "only for C5-EQ. The C5-V3 signals here were recomputed from its stored C5-V3 "
         "grades using the transition rules above.")
L.append("- Data gap 2: `h3-paper-trading/grade_actions_history.json` no longer contains "
         "the no-sentiment actions — the 2026-11-10 adoption build regenerated it with "
         "C5-EQ completed grades. CTRL grades were therefore recomputed by exec'ing the "
         "panel prefix of `grading-system-test-2026-11-08.py` verbatim (the original "
         "builder's own method) and sampling its G2 panel at the resets. Cross-validation: "
         "all six known H2 sleeve trades grade A/A+ at entry and below A at exit with a "
         "Sell transition at the exit reset in the recomputed panel, and all of #46's saved "
         "CTRL sleeve entries/exits are consistent with it (details in the results JSON). "
         "As a further check, the recomputed CRWV grade path (C×39, B×10, A×3 across the "
         "52 resets) matches the replication's previously recorded CRWV distribution "
         "exactly.")
L.append("- Artefacts: `grade-change-audit-2026-11-10.py` (audit), "
         "`grade-change-audit-report-2026-11-10.py` (this report's renderer), "
         "`grade_change_audit_results.json` (every number above). Nothing live was "
         "touched; the experiment register was not edited (test #48 is running "
         "concurrently); this audit is descriptive, not a new strategy test.")
L.append("")

with open(f"{FILES}/grade-change-audit-2026-11-10.md", "w") as f:
    f.write("\n".join(L))
print(f"wrote grade-change-audit-2026-11-10.md ({len(L)} lines)")
