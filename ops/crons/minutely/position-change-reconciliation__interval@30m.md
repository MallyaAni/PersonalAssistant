---
id: position-change-reconciliation
title: Position-change reconciliation (Schwab eConfirms → holdings)
enabled: true
owner: goal:daily-end-of-day-stock-analysis
mode: task
schedule:
  kind: interval
  timezone: America/New_York
  at: 2026-12-02T19:02:09
  every: 30m
delivery:
  - chat_id: REDACTED
metadata:
  tags: [cron:automatic-interval-anchor]
  predicted_connector_permissions:
  - connector: gmail
    method: users.messages.get
  - connector: gmail
    method: users.messages.list
  originating_chat_context_json: '{"chat_id":"15b79555-4dc9-40ec-b334-41a617ce13d4","origin_provider":"main","chat_kind":"direct","event_kind":"message","require_mention":false,"device":"app-audio","device_id":"6e3fde77-e6b0-4e06-bce3-4202dc06abb7","voice_call_id":"97AD6F27-E230-4023-9002-C3D1D844AEBE"}'
  presentation_locale: en-US
---
POSITION-CHANGE RECONCILIATION — built Dec 2, 2026 after Ani closed his CRDO puts in the morning and no system caught it (the Dec 1 lesson repeated: a holdings record that only updates on deliberate manual reconciliation goes stale silently). This job is the standing mechanism that keeps `~/workspace/goals/daily-end-of-day-stock-analysis/hidden_files/current-holdings.json` true between Schwab reads.

Work in Ani's local time (America/New_York). Gate: run only Mon–Fri 07:00–22:00 ET; outside that window, end silently. Also end silently on NYSE holidays (use ~/hooks/scripts/market-calendar.sh if available).

Each run:
1. Read the watermark file `~/workspace/goals/daily-end-of-day-stock-analysis/hidden_files/econfirm-watermark.json` (shape {"last_econfirm_id": "...", "last_check": "..."}; create it if missing, seeding last_econfirm_id empty).
2. Search Gmail for Schwab trade confirmations newer than the watermark: query `schwab eConfirms` (from donotreply@mail.schwab.com), newest first. For every message whose id is not the watermark and not already processed, READ it in full (the confirmations are attachments/plain text inside the message) and extract every trade: account ending, date, symbol/underlying, buy/sell (open/close where stated), quantity, strike/expiry for options, price, net amount.
3. Reconcile each extracted trade against current-holdings.json and `hidden_files/executions-ledger.csv`:
   - A trade that OPENS a position not in the holdings file → ADD it to the holdings file the same run (this is the SNDK-puts failure mode: never leave a live position out of coverage).
   - A trade that CLOSES or reduces a recorded position → update the holdings entry to closed/reduced with the fill price and date.
   - A trade already recorded from Ani's own report with price "pending" → fill in the confirmed price and clear the pending note.
   - Append every reconciled trade to executions-ledger.csv (and the .md summary if the run already maintains it).
   - Dad's account …8958 eConfirms never reach this mailbox — absence of a …8958 confirm proves nothing; do not change …8958 entries from Gmail silence.
4. Advance the watermark to the newest processed message id and save it.
5. REPORTING: if any position was opened, closed, reduced, or newly discovered, send Ani ONE short message in the main chat naming the change (position, action, price) — a position change is actionable because it changes what his alerts and notes cover. If nothing changed, send nothing.
6. Never trade, never touch Schwab, never archive or delete the eConfirm emails in this job (the morning cleanup archives them only AFTER this reconciliation has read them — if an eConfirm is still unread by this job, leave it in the inbox).

Positions source hierarchy (unchanged): a live read-only Schwab browser read is authoritative; this job keeps the record current between reads; Plaid is a cross-check for shares/cash only, and a Plaid mismatch triggers a Schwab read, never a dismissal.
