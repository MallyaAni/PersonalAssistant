"""ThetaData smoke test: auth, subscriptions, IREN+SNDK EOD chain fields, depth probes."""
import datetime, sys
from manual_grpc import make_manual_client
client, auth = make_manual_client()
u = auth.get("user", {})
print("subscriptions stock/options/index:", u.get("stockSubscription"),
      u.get("optionsSubscription"), u.get("indicesSubscription"))
for sym in ["IREN", "SNDK"]:
    exps = client.option_list_expirations(sym)
    print(sym, "expirations:", len(exps), exps.head(3).to_dict("records") if hasattr(exps,"head") else exps[:3])
for sym, d in [("IREN","2023-06-15"),("IREN","2023-12-15"),("IREN","2024-06-14"),
               ("SNDK","2024-06-14"),("SNDK","2025-06-16"),("IREN","2025-12-10"),("SNDK","2025-12-10")]:
    dt = datetime.date.fromisoformat(d)
    try:
        df = client.option_history_eod(dt, dt, sym, "*", strike="*", right="both", max_dte=65)
        cols = list(df.columns)
        print(sym, d, "rows", len(df), "cols", cols)
        if len(df): print(df.head(2).to_dict("records"))
    except Exception as e:
        print(sym, d, "ERROR", type(e).__name__, str(e)[:200])
