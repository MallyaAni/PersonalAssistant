import urllib.request, zipfile, io, os, pandas as pd
os.makedirs('/tmp/insider/z',exist_ok=True)
qs=[f"{y}q{q}" for y in range(2011,2018) for q in range(1,5) if not (y==2011 and q<3) and not (y==2017 and q>1)]
for q in qs:
    p=f'/tmp/insider/z/{q}.zip'
    if os.path.exists(p) and os.path.getsize(p)>1e6: continue
    req=urllib.request.Request(f"https://www.sec.gov/files/structureddata/data/insider-transactions-data-sets/{q}_form345.zip",headers={"User-Agent":"Buddy research animallya96@gmail.com"})
    open(p,'wb').write(urllib.request.urlopen(req,timeout=120).read()); print(q,os.path.getsize(p))
events=[]
for q in qs:
    z=zipfile.ZipFile(f'/tmp/insider/z/{q}.zip')
    sub=pd.read_csv(z.open('SUBMISSION.tsv'),sep='\t',dtype=str,usecols=['ACCESSION_NUMBER','FILING_DATE','DOCUMENT_TYPE','ISSUERTRADINGSYMBOL'])
    sub=sub[(sub.DOCUMENT_TYPE=='4')]
    own=pd.read_csv(z.open('REPORTINGOWNER.tsv'),sep='\t',dtype=str,usecols=['ACCESSION_NUMBER','RPTOWNERCIK'])
    tr=pd.read_csv(z.open('NONDERIV_TRANS.tsv'),sep='\t',dtype=str,usecols=['ACCESSION_NUMBER','TRANS_DATE','TRANS_CODE','TRANS_ACQUIRED_DISP_CD'])
    tr=tr[(tr.TRANS_CODE=='P')&(tr.TRANS_ACQUIRED_DISP_CD=='A')]
    m=tr.merge(sub,on='ACCESSION_NUMBER').merge(own,on='ACCESSION_NUMBER')
    events.append(m); print(q,len(m))
e=pd.concat(events).drop_duplicates()
e['FILING_DATE']=pd.to_datetime(e.FILING_DATE,format='%d-%b-%Y',errors='coerce')
e['TRANS_DATE']=pd.to_datetime(e.TRANS_DATE,format='%d-%b-%Y',errors='coerce')
e=e.dropna(subset=['FILING_DATE','ISSUERTRADINGSYMBOL'])
e.to_csv('/tmp/insider/events.csv',index=False); print('events',len(e),e.FILING_DATE.min(),e.FILING_DATE.max())
rows=pd.read_csv('/home/hatch/workspace/browser_downloads/sess-3648713608/browser-download-20261230T024239.062082043Z-3-test-145-rows-stage-1.csv.gz',dtype={'sic':str})
print(rows.columns.tolist(),len(rows),rows.date.min(),rows.date.max())
dates=sorted(rows.date.unique())[::3]
counts={}
for d in dates:
    t=pd.Timestamp(d); w=e[(e.FILING_DATE>=t-pd.Timedelta(days=30))&(e.FILING_DATE<t)&(e.TRANS_DATE<t)]
    c=w.groupby('ISSUERTRADINGSYMBOL').RPTOWNERCIK.nunique()
    counts[d]=c; print(d,'flagged symbols',int((c>=2).sum()))
rows=rows[rows.date.isin(dates)].copy()
rows['insiders']=[counts[d].get(t,0) for d,t in zip(rows.date,rows.ticker)]
rows.to_csv('/tmp/insider/rows149.csv.gz',index=False)
print(rows.groupby('date').apply(lambda x:(x.insiders>=2).sum(),include_groups=False))
