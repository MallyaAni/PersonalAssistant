---
id: h3-paper-trading-update
title: H3 paper-trading update
enabled: true
owner: goal:daily-end-of-day-stock-analysis
mode: task
schedule:
  kind: weekly
  timezone: America/New_York
  time: 20:00:00
  dow: [Mon, Tue, Wed, Thu, Fri]
timeout_secs: 1800
metadata:
  originating_chat_context_json: '{"chat_id":"15b79555-4dc9-40ec-b334-41a617ce13d4","origin_provider":"main","chat_kind":"direct","event_kind":"message","require_mention":false,"device_id":"6e3fde77-e6b0-4e06-bce3-4202dc06abb7"}'
  presentation_locale: en-US
---
H3 forward paper-trading daily update — paper only, no real money, no orders, no account access.

Definition (fixed in advance): ~/workspace/goals/daily-end-of-day-stock-analysis/files/h3-paper-trading/DEFINITION.md — read it before the first run and whenever the rules are in doubt. Portfolio: $10,000 notional, 80% SPY / 20% H2 grade-system sleeve, daily rebalance, reset every 20 trading sessions from Mon Nov 9, 2026 (first reset Tue Dec 8, 2026), costs 7.5 bps/side on sleeve entry/exit trades only. Formal judgement Mon May 3, 2027 (first trading day of May 2027) vs the same gate; no verdict before then.

Each run:
1. Run `~/workspace/goals/daily-end-of-day-stock-analysis/files/.venv-grades/bin/python ~/workspace/goals/daily-end-of-day-stock-analysis/files/h3-paper-trading/h3_paper_update.py` from the workspace. It fetches closes via yfinance, marks the portfolio to market, rebalances, and on reset days re-grades all names and applies the entry/exit rule. It appends to ledger.csv and log.md in the same folder and writes status.json there.
2. Read status.json. If `report_needed` is false, stay quiet — do not message Ani; the run's work is the log entry only.
3. If `report_needed` is true, report to Ani in the main chat using `report_text` from status.json (reset decisions — new entries/exits, including the MU exit, which is the first real out-of-sample event — or a monthly progress note). Keep the message short and factual: what changed, prices, new position, next reset date. Do not add a verdict, a recommendation to trade live, or any judgement of the system — the formal evaluation is May 3, 2027 only.
4. If `judgement_due` is true, the run's report IS the formal evaluation: deliver the verdict from `judgement_text` in full, then disable this cron job (cron.update with enabled false on id h3-paper-trading-update) so the paper trade ends. Do not extend it without Ani explicitly asking.
5. If the script reports a data failure (yfinance or SEC EDGAR unavailable), do not message Ani about a single missed day — the script retries on the next run and re-processes missed days in order. Message her only if data has been unavailable for 3 consecutive runs, stating which source failed and that the ledger is paused, not fabricated.

Never place orders, never touch any brokerage, never invent a price or a filing. If a grade computation fails on a reset day, the position stays unchanged (the script does this); note it in the log, do not trade around it.
