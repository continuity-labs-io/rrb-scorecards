import numpy as np, pandas as pd, sys, json
sys.path.insert(0,'.')
from dynamic import steps
PAIRS=[('v_ctrl','v_vera','Verapamil'),('e_ctrl','e_e4031','E4031'),('dyn_ctrl','dyn_ibut','Ibutilide')]
def tab(tag):
    df=pd.read_parquet(f'out/{tag}_unitbeats.parquet'); b=pd.read_csv(f'out/{tag}_beats.csv')
    lab,cl=steps(b); b['step']=lab
    piv=df.pivot(index='unit_id',columns='beat',values='apd80_ms')
    rows=[]
    for s,c in cl.items():
        if c>200: continue
        bs=[x for x in b[b.step==s].beat.values if x in piv.columns]
        if len(bs)<5: continue
        t=piv[bs[-min(10,len(bs)):]]; v=t.values
        for u,al in zip(t.index,np.nanmean(np.abs(np.diff(v,axis=1)),axis=1)): rows.append((u,round(c),al))
    return pd.DataFrame(rows,columns=['unit_id','cl_ms','alt_ms'])
T={t:tab(t) for t,_,_ in PAIRS}|{d:tab(d) for _,d,_ in PAIRS}
print(f"{'CRIT(ms)':>8s} " + " ".join(f"{n:>22s}" for _,_,n in PAIRS))
for CRIT in [2.0,2.5,3.0,4.0,5.0,6.0]:
    cells=[]
    for tc,td,name in PAIRS:
        vals=[]
        for tag in (tc,td):
            r=T[tag]; fl=[]
            for u,s in r.groupby('unit_id'):
                st=s.cl_ms.values[np.isfinite(s.alt_ms.values)&(s.alt_ms.values<CRIT)]
                fl.append(st.min() if len(st) else np.nan)
            fl=np.array(fl,float); vals.append(np.nanmedian(fl))
        cells.append(f"{vals[0]:5.0f}->{vals[1]:5.0f} ({vals[1]-vals[0]:+5.0f})")
    print(f"{CRIT:8.1f} " + " ".join(f"{c:>22s}" for c in cells))
