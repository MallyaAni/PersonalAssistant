#!/usr/bin/env python3
"""Regression tests for catalyst_call_guard.py.

Fixture 1 is the Dec 15, 2026 SNDK failure reconstructed: a no-buy
call framing MU earnings (Dec 17) only as downside risk. It must
FAIL. The two-sided version of the same call must PASS.
Run: python3 files/catalyst_call_guard_test.py
"""
import os
import sys
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from catalyst_call_guard import (check_call_text, guard_status,
                                 load_catalysts, near_catalysts)

AS_OF = date(2026, 12, 15)
CATS = [{"date": "2026-12-17", "kind": "earnings", "ticker": "MU",
         "label": "MU earnings (AMC)"},
        {"date": "2026-12-17", "kind": "policy", "ticker": "IREN",
         "label": "Texas PUCT meeting"}]

passed = failed = 0


def check(name, cond, extra=""):
    global passed, failed
    if cond:
        passed += 1
        print(f"PASS {name}")
    else:
        failed += 1
        print(f"FAIL {name} {extra}")


# 1. The Dec 15 failure: downside-only no-buy on SNDK into MU.
one_sided = ("No buy on SNDK at $85.12. MU earnings Thursday are a "
             "read-through risk: a weak print de-rates memory and "
             "SNDK has air below to $79.65. Wait for a close above "
             "$90.62.")
f = check_call_text(one_sided, CATS, AS_OF)
check("dec15 one-sided SNDK no-buy blocked", len(f) == 1, str(f))
check("one-sided named as such",
      f and "ONE-SIDED" in f[0]["detail"], str(f))

# 2. Same call, two-sided: must pass.
two_sided = ("MU earnings Thu Dec 17 after close. Upside: a strong "
             "print and guide sends SNDK up — relief squeeze toward "
             "$90.62, it is down hard into the print. Downside: a "
             "weak print de-rates memory, SNDK gaps down toward "
             "$79.65. What changes the call: a strong MU guide "
             "flips me to buy the reclaim; a miss and I stay out. "
             "Sizing: half size at most into the print, no add "
             "before it. Verdict: hold off / no buy full size here.")
f = check_call_text(two_sided, CATS, AS_OF)
check("two-sided SNDK call passes", f == [], str(f))

# 3. Upside-only is also one-sided.
up_only = ("Buy SNDK now, MU earnings Dec 17 will send it up, "
           "relief squeeze coming. 700 shares.")
f = check_call_text(up_only, CATS, AS_OF)
check("upside-only blocked", len(f) == 1 and
      "ONE-SIDED" in f[0]["detail"], str(f))

# 4. Read-through: verdict on WDC (not MU itself) still triggers.
f = check_call_text("No buy WDC here, too extended.", CATS, AS_OF)
check("read-through MU->WDC triggers", len(f) == 1, str(f))

# 5. Policy catalyst on held name triggers.
f = check_call_text("Hold IREN, no trim today.", CATS, AS_OF)
check("policy catalyst IREN triggers", len(f) == 1, str(f))

# 6. No near catalyst -> no findings (window respected).
f = check_call_text(one_sided, CATS, date(2026, 12, 1))
check("outside 7d window passes", f == [], str(f))

# 7. No verdict language -> no findings.
f = check_call_text("SNDK closed $82.25, MU reports Dec 17.",
                    CATS, AS_OF)
check("no verdict, no finding", f == [], str(f))

# 8. Untouched name verdict passes (CLS has no near catalyst here).
f = check_call_text("Buy CLS on a dip to $201.", CATS, AS_OF)
check("untouched name passes", f == [], str(f))

# 9. Missing sizing alone blocks.
no_size = ("MU earnings Dec 17. Upside: strong print sends SNDK "
           "up. Downside: weak print, gap down. A strong guide "
           "changes the call to buy. Verdict: wait.")
f = check_call_text(no_size, CATS, AS_OF)
check("missing sizing blocked",
      len(f) == 1 and "sizing" in f[0]["detail"], str(f))

# 9b. Macro invoked one-sided blocks; macro not invoked passes.
macro = CATS + [{"date": "2026-12-18", "kind": "cpi", "ticker": None,
                 "label": "CPI"}]
f = check_call_text("No buy IREN ahead of CPI Dec 18, hot print "
                    "risk, gap down.", macro, AS_OF)
check("macro invoked one-sided blocked", len(f) >= 1, str(f))
f = check_call_text("Buy CLS on a dip to $201, 100 shares.",
                    macro, AS_OF)
check("macro not invoked passes", f == [], str(f))

# 10. Live sources load and include verified/macro catalysts.
live = load_catalysts(CATS)
check("live catalyst sources merge", len(live) > len(CATS),
      f"{len(live)} catalysts")

# 11. Single guard-events file (Dec 29, 2026): chip-law event merged
# as a market-wide policy catalyst, near for its whole armed window
# (NYSE sessions: Dec 24, 2026 through Jan 4, 2027 — same dates
# guard.ts and risk_transfer.py pin).
guard_cats = [c for c in live if c.get("guard")]
check("guard event merged from single file",
      len(guard_cats) == 1 and guard_cats[0]["date"] == "2027-01-01",
      str(guard_cats))
check("guard near on Dec 24 (armed, 8d before event)",
      any(c.get("guard") for c in near_catalysts(live, date(2026, 12, 24))))
check("guard not near on Dec 23",
      not any(c.get("guard") for c in near_catalysts(live, date(2026, 12, 23))))
check("guard near on Jan 4, clear Jan 5",
      any(c.get("guard") for c in near_catalysts(live, date(2027, 1, 4)))
      and not any(c.get("guard")
                  for c in near_catalysts(live, date(2027, 1, 5))))
check("guard status text armed",
      guard_status(date(2026, 12, 29))["text"].startswith(
          "guard on, no new buys"))
check("guard status notice after list runs out",
      guard_status(date(2027, 1, 5))["notice"]
      == "no guard event on file after 2027-01-01")

print(f"\n{passed}/{passed + failed} assertions pass")
sys.exit(1 if failed else 0)
