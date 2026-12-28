"""Restitution slope evaluated at MATCHED diastolic intervals, so the drug
comparison is not confounded by how short an interval each run reached."""
import numpy as np, pandas as pd, json
from scipy.optimize import curve_fit
rng=np.random.default_rng(7)
def mono(di,A,B,tau): return A-B*np.exp(-di/tau)
GRID=[25.0,30.0,40.0,50.0]

def fits(tag):
    r=pd.read_csv(f'out/{tag}_restitution.csv')
    dimed=r.groupby('s2_interval_ms').di_ms.median()
    piv=r.pivot_table(index='unit_id',columns='s2_interval_ms',values='apd_s2_ms')
    di=dimed.reindex(piv.columns).values.astype(float)
    rows=[]
    for u in piv.index:
        a=piv.loc[u].values.astype(float)
        m=np.isfinite(di)&np.isfinite(a)
        if m.sum()<4: continue
        d,y=di[m],a[m]
        try:
            p,_=curve_fit(mono,d,y,p0=[y.max(),(y.max()-y.min())+1,25.0],maxfev=20000,
                          bounds=([0,0,2],[400,400,300]))
            A,B,tau=p
        except Exception: continue
        rec=dict(unit_id=u,A=A,B=B,tau=tau,di_min=d.min(),apd_plateau=A)
        for G in GRID: rec[f'slope_di{int(G)}']=float(B/tau*np.exp(-G/tau))
        rows.append(rec)
    return pd.DataFrame(rows)

res={}; store={}
for tag,lab in [('s1s2_ctrl','Control'),('s1s2_na','Noradrenaline')]:
    t=fits(tag); store[lab]=t
    d=dict(units=int(len(t)),di_min_med=round(float(t.di_min.median()),1),
           tau_med=round(float(t.tau.median()),1))
    for G in GRID:
        c=f'slope_di{int(G)}'; v=t[c].values; v=v[np.isfinite(v)]
        b=[np.median(rng.choice(v,len(v),replace=True)) for _ in range(2000)]
        d[c]=dict(med=round(float(np.median(v)),3),
                  ci95=[round(float(np.percentile(b,2.5)),3),round(float(np.percentile(b,97.5)),3)],
                  frac_gt1=round(float((v>1).mean()),3))
    res[lab]=d
c,n=store['Control'],store['Noradrenaline']
mg=c.merge(n,on='unit_id',suffixes=('_c','_n'))
res['paired']={}
for G in GRID:
    col=f'slope_di{int(G)}'
    dd=(mg[col+'_n']-mg[col+'_c']).values; dd=dd[np.isfinite(dd)]
    res['paired'][col]=dict(n=int(len(dd)),median_delta=round(float(np.median(dd)),3),
        frac_decrease=round(float((dd<0).mean()),3),
        dz=round(float(dd.mean()/dd.std(ddof=1)),2))
dd=(mg.apd_plateau_n-mg.apd_plateau_c).values; dd=dd[np.isfinite(dd)]
res['paired']['apd_plateau']=dict(n=int(len(dd)),median_delta=round(float(np.median(dd)),2),
    dz=round(float(dd.mean()/dd.std(ddof=1)),2))
print(json.dumps(res,indent=2))
for lab,t in store.items(): t.to_csv(f"out/fitgrid_{lab.lower()[:4]}.csv",index=False)
