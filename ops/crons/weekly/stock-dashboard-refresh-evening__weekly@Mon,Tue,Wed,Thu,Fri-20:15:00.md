---
id: stock-dashboard-refresh-evening
enabled: true
owner: goal:daily-end-of-day-stock-analysis
execution:
  kind: space_action
  slug: stock-dashboard
  action: refreshDashboard
  args: {}
mode: task
schedule:
  kind: weekly
  timezone: America/New_York
  time: 20:15:00
  dow: [Mon, Tue, Wed, Thu, Fri]
metadata:
  originating_chat_context_json: '{"chat_id":"15b79555-4dc9-40ec-b334-41a617ce13d4","origin_provider":"main","chat_kind":"direct","event_kind":"message","require_mention":false,"device_id":"6e3fde77-e6b0-4e06-bce3-4202dc06abb7"}'
  presentation_locale: en-US
---
Invoke the web artifact's published scheduled action and retain its run history.

PRE-DELIVERY GATE (added 2026-12-09): before treating this refresh as verified, consult hidden_files/pre-delivery-check-state.json — the pre-delivery check (files/pre-delivery-check.py) must show a passing run for the current session (the EOD run step 0g gates the note; the daily improvement run step 2B re-runs the check nightly). If the latest state shows FAILED, the refreshed board is not verified: record the failing kinds in the run history and do not present the board as checked. Never refresh over a failing gate to make the failure go away.
