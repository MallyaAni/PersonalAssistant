---
id: armb-forward-scorer
title: Arm B forward-trial scorer (#45)
enabled: true
owner: goal:daily-end-of-day-stock-analysis
mode: task
schedule:
  kind: weekly
  timezone: America/New_York
  time: 19:45:00
  dow: [Mon, Tue, Wed, Thu, Fri]
timeout_secs: 1800
metadata:
  originating_chat_context_json: '{"chat_id":"15b79555-4dc9-40ec-b334-41a617ce13d4","origin_provider":"main","chat_kind":"direct","event_kind":"message","require_mention":false,"device_id":"6e3fde77-e6b0-4e06-bce3-4202dc06abb7"}'
  presentation_locale: en-US
---
Arm B forward-trial scorer — test #45 (registered 2026-11-10 in experiment-register.md; Ani approved). Paper only: no orders, no account access, no live-system changes. The trial tests ONE frozen hypothesis on fresh data only: the #43 Arm B random forest (G1 desk scores + G2 risk outputs, 21 features; depth 6 / leaf 10 / max_features 0.1 / 800 trees) vs the grade vote, at the 20-session reset grid anchored 2022-10-03.

Each run:
1. Run exactly: `cd ~/workspace/goals/daily-end-of-day-stock-analysis/files/forward-tracking && .venv-armb/bin/python armb_forward.py auto` (allow it several minutes on a freeze day — it rebuilds point-in-time features and refreshes SEC facts; a normal day finishes in seconds).
2. Read the script's ARMB output lines and act ONLY as follows:
   - `ARMB NOOP` and/or `ARMB LABELS` lines only → stay completely quiet. The run's work is the state files (armb_predictions.csv / armb_labels.csv / armb_log.md) only.
   - `ARMB FREEZE <date>` → send Ani ONE short message in the main chat: the Arm B forward trial froze its predictions for that reset date (54 names, point-in-time, append-only), with the train row/date counts from the line. No scores, no rankings, no commentary on what the model likes — interim model output is not reported, by the trial's registered discipline.
   - `ARMB MILESTONE6` → the descriptive 6-date read-out exists: send Ani a brief note giving the two ICs from the line and saying it is descriptive only, no verdict until 12 matured dates. Point to forward-tracking/armb_readout_6.md.
   - `ARMB VERDICT` → deliver the verdict from forward-tracking/armb_readout_12.md in full (Arm B forward IC vs vote forward IC vs the registered bar: beat the vote on identical dates AND exceed 0.05), then disable this cron job (cron.update, id armb-forward-scorer, enabled false) — the trial is over either way. PASS earns only a proposal to Ani; FAIL closes the ranker line permanently.
   - `ARMB ERROR` → retry the command ONCE. If it errors again, send Ani a short message stating the trial scorer failed, the error text, and that no prediction was frozen or altered (the trial state is append-only, so a failed run corrupts nothing; the next weekday run catches up — a missed freeze day must be reported, not silently skipped, because an un-frozen reset can never be recreated point-in-time).
3. NEVER edit the frozen design: not the features, config, grid, label, bars, or the scripts (armb_forward.py, armb_build_extension.py). If something cannot be applied as written, report the problem instead of patching it — any design change voids the trial and needs a new registration and Ani's go-ahead. Never report interim per-date ICs or prediction contents outside the milestone files the script itself writes.
