---
id: challenger-paper-trading-update
title: Challenger paper-trading update (#33 plain hybrid)
enabled: true
owner: goal:daily-end-of-day-stock-analysis
mode: task
schedule:
  kind: weekly
  timezone: America/New_York
  time: 16:05:00
  dow: [Mon, Tue, Wed, Thu, Fri]
timeout_secs: 1800
delivery: []
metadata:
  originating_chat_context_json: '{"chat_id":"15b79555-4dc9-40ec-b334-41a617ce13d4","origin_provider":"main","chat_kind":"direct","event_kind":"message","require_mention":false,"device_id":"6e3fde77-e6b0-4e06-bce3-4202dc06abb7"}'
  presentation_locale: en-US
---
NOTE (2026-11-13): the script/ledger switched to the #72 subsector-rotation rules effective the Fri Nov 13, 2026 session, per Ani's adoption of #72 as the live system of record (2026-11-12 ~23:10); the ledger is continuous (no reset) and #33 plain hybrid continues as a parallel paper track / backtest comparator. The #33 description below records the track's pre-switch era; the run instructions are unchanged.

Challenger forward paper-trading daily update — system of record: test #33 plain hybrid (unscaled) from Thu Nov 12, 2026 (era 1, sessions Nov 10–11, 2026, ran under test #35 vol-scaled hybrid). This track is the paper track of record (promoted 2026-11-09 — the live system of record). Paper only, no real money, no orders, no account access.

Definition (frozen in advance): ~/workspace/goals/daily-end-of-day-stock-analysis/files/challenger-paper-trading/DEFINITION.md — read it before the first run and whenever the rules are in doubt. Portfolio: $10,000 notional, started as cash at the Mon Nov 9, 2026 close; first session Tue Nov 10, 2026. Frozen rules, copied from the backtest: fixed basket IREN/CRWV/NBIS/APLD/CIFR/WULF/CORZ/COHR equal-weight vs QQQ index leg; regime at each session's open (QQQ adjusted open gap ≥ 0, VIX prior close < 25 and 1-day change ≤ +10%, QQQ prior close above its 21 EMA); on risk-on days the basket weight is 1.00 in the equal-weight basket, remainder (0) in QQQ (unscaled — #33 plain; era 1 sessions Nov 10–11, 2026 used the vol-scaled weight min(1, max(0.25, 0.40 / trailing-20-session basket vol))); risk-off = 100% QQQ. Costs 7.5 bps/side on traded notional at every open rebalance. Formal judgement Mon May 3, 2027 against (a) the amended gate (absolute −40% drawdown bar — raised from −35% by Ani's override, 2026-11-11), (b) SPY and QQQ total return from the Nov 9, 2026 reference close, and (c) the H3 benchmark ledger over the same span; no verdict before then. NEVER change the rules mid-track.

Each run:
1. Run `~/workspace/goals/daily-end-of-day-stock-analysis/files/.venv-grades/bin/python ~/workspace/goals/daily-end-of-day-stock-analysis/files/challenger-paper-trading/challenger_paper_update.py`. It extends the local caches via yfinance (append-only), processes every unprocessed session in order (regime at the open, costed rebalance, mark to market at the close), appends to ledger.csv and log.md in the same folder, and writes status.json there. This run happens just after the close: all regime inputs for the session just closed are final, but if yfinance has not posted that session's bar yet the script defers it and the next run catches up — that is expected behaviour, not an error.
2. Read status.json. If `report_needed` is false, stay quiet — do not message Ani; the run's work is the log entry only.
3. If `report_needed` is true because `monthly_due` is true, report the monthly progress note from `report_text` to Ani in the main chat — short and factual (value, return since Nov 10 2026, drawdown, costs to date). Do not add a verdict or a recommendation; the formal evaluation is May 3, 2027 only.
4. If `judgement_due` is true, the run's report IS the formal evaluation: deliver `judgement_text` in full, then disable this cron job (cron.update with enabled false on id challenger-paper-trading-update) so the track ends. Note: the judgement text reads the H3 ledger as of that moment; H3's own May 3 row lands at its 20:00 run, so if the H3 comparison in the text is stamped with an earlier date, say so plainly and that the final H3 figure completes that evening. Do not extend the track without Ani explicitly asking.
5. If the script reports data problems (status.json `consecutive_data_failures`): a single deferred day is normal — stay quiet. Message Ani only if `consecutive_data_failures` reaches 3, stating that the challenger ledger is paused (not fabricated) and which data is missing.

Never place orders, never touch any brokerage, never invent a price. Never edit the strategy rules, DEFINITION.md's frozen terms, or the script's copied backtest functions; if something cannot be applied as written, log it and report the problem instead of patching the rules.
