"""Restitution with curvature, and reliability at the right level of grouping."""
import numpy as np, pandas as pd, json
from scipy.optimize import curve_fit
rng=np.random.default_rng(7)

def mono(di,A,B,tau): return A-B*np.exp(-di/tau)

def fit_unit(di,apd):
    m=np.isfinite(di)&np.isfinite(apd)
    if m.sum()<4: return dict(A=np.nan,B=np.nan,tau=np.nan,maxslope=np.nan,ols=np.nan)
    d,a=di[m],apd[m]
    xc=d-d.mean(); ols=float((xc*(a-a.mean())).sum()/(xc**2).sum()) if (xc**2).sum()>0 else np.nan
    try:
        p,_=curve_fit(mono,d,a,p0=[a.max(),(a.max()-a.min())+1,25.0],maxfev=20000,
                      bounds=([0,0,2],[400,400,300]))
        A,B,tau=p
        ms=float(B/tau*np.exp(-d.min()/tau))     # slope at the shortest DI tested
    except Exception:
        A=B=tau=ms=np.nan
    return dict(A=A,B=B,tau=tau,maxslope=ms,ols=ols)

out={}
store={}
for tag,lab in [('s1s2_ctrl','Control'),('s1s2_na','Noradrenaline')]:
    r=pd.read_csv(f'out/{tag}_restitution.csv')
    # common x: median DI per S2 step (removes per-unit DI noise from the x axis)
    dimed=r.groupby('s2_interval_ms').di_ms.median()
    piv=r.pivot_table(index='unit_id',columns='s2_interval_ms',values='apd_s2_ms')
    di=dimed.reindex(piv.columns).values.astype(float)
    recs=[]
    for u in piv.index:
        f=fit_unit(di,piv.loc[u].values.astype(float)); f['unit_id']=u; recs.append(f)
    t=pd.DataFrame(recs); store[lab]=t
    # preparation-level value and its reproducibility: split units into halves
    def prep_halves(col,reps=400):
        v=t[col].values; v=v[np.isfinite(v)]
        ds=[]
        for _ in range(reps):
            p=rng.permutation(len(v)); h=len(v)//2
            ds.append(np.median(v[p[:h]])-np.median(v[p[h:2*h]]))
        return float(np.std(ds))
    def boot(col,reps=2000):
        v=t[col].values; v=v[np.isfinite(v)]
        b=[np.median(rng.choice(v,len(v),replace=True)) for _ in range(reps)]
        return [round(float(np.percentile(b,2.5)),3),round(float(np.percentile(b,97.5)),3)]
    out[lab]=dict(
        units=int(len(t)),
        di_range_ms=[round(float(np.nanmin(di)),1),round(float(np.nanmax(di)),1)],
        ols_slope_med=round(float(np.nanmedian(t.ols)),3),
        maxslope_med=round(float(np.nanmedian(t.maxslope)),3),
        maxslope_iqr=[round(float(np.nanpercentile(t.maxslope,25)),3),round(float(np.nanpercentile(t.maxslope,75)),3)],
        maxslope_frac_gt1=round(float(np.nanmean(t.maxslope.values>1.0)),3),
        tau_med_ms=round(float(np.nanmedian(t.tau)),1),
        prep_maxslope_ci95=boot('maxslope'),
        prep_splithalf_sd=round(prep_halves('maxslope'),4),
        fit_ok_frac=round(float(np.isfinite(t.maxslope).mean()),3),
    )

c,n=store['Control'],store['Noradrenaline']
mg=c.merge(n,on='unit_id',suffixes=('_c','_n'))
for col in ['maxslope','ols','tau','A']:
    d=(mg[col+'_n']-mg[col+'_c']).values; d=d[np.isfinite(d)]
    out.setdefault('paired',{})[col]=dict(n=int(len(d)),
        median_delta=round(float(np.median(d)),3),
        frac_decrease=round(float((d<0).mean()),3),
        dz=round(float(d.mean()/d.std(ddof=1)),2) if d.std(ddof=1)>0 else None)
print(json.dumps(out,indent=2))
store['Control'].to_csv('out/fit_ctrl.csv',index=False); store['Noradrenaline'].to_csv('out/fit_na.csv',index=False)
