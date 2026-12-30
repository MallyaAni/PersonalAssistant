import numpy as np, pandas as pd, subprocess, json, os
rng=np.random.default_rng(1); rows=[]
for i,d in enumerate(pd.bdate_range("2012-01-03",periods=9,freq="20B")):
    for j in range(200):
        flag=j<20
        rows.append(dict(date=str(d.date()),ticker=f"T{j}",sic="3571",beta=rng.normal(1,.3),
            vol=abs(rng.normal(.02,.005)),size=rng.normal(),mom=rng.normal(),
            ret60=rng.normal(.02,.08)+(0.03 if flag else 0),insiders=2 if flag else 0))
pd.DataFrame(rows).to_csv("/tmp/t147.csv",index=False)
subprocess.run(["python3","score.py","/tmp/t147.csv","--out","/tmp/t147.json"],check=True,cwd=os.path.dirname(__file__))
r=json.load(open("/tmp/t147.json")); assert r["mean"]>1 and r["dates"]==3, r
print("selftest PASS",round(r["mean"],2),r["outcome"])
