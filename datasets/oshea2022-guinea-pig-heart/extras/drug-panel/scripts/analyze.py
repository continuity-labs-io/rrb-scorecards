"""Restitution slope, split-half reliability, and the STV competitor,
control vs drug, paired by unit within one heart."""
import numpy as np, pandas as pd, sys, json

def load(tag):
    df=pd.read_parquet(f'out/{tag}_unitbeats.parquet')
    b=pd.read_csv(f'out/{tag}_beats.csv')
    return df,b

def restitution(df,b):
    """Per unit: APD80 of each S2 beat and the diastolic interval before it."""
    s2=b[b.role=='S2'][['beat','prev_iv_ms','sweep']]
    piv=df.pivot(index='unit_id',columns='beat',values='apd80_ms')
    rows=[]
    for _,r in s2.iterrows():
        i=int(r.beat); prev=i-1          # last S1 beat of the train
        if prev not in piv.columns: continue
        apd_s2=piv[i]; apd_s1=piv[prev]
        di=r.prev_iv_ms-apd_s1           # diastolic interval, per unit
        for u in piv.index:
            rows.append((u,int(r.sweep),r.prev_iv_ms,di[u],apd_s2[u],apd_s1[u]))
    return pd.DataFrame(rows,columns=['unit_id','sweep','s2_interval_ms','di_ms','apd_s2_ms','apd_s1_ms'])

def slope_of(sub):
    """OLS slope of APD80(S2) on diastolic interval. >=3 finite points required."""
    m=sub.dropna(subset=['di_ms','apd_s2_ms'])
    if len(m)<3: return np.nan
    x=m.di_ms.values; y=m.apd_s2_ms.values
    xc=x-x.mean()
    if (xc**2).sum()==0: return np.nan
    return float((xc*(y-y.mean())).sum()/(xc**2).sum())

def per_unit(rest):
    out=[]
    for u,sub in rest.groupby('unit_id'):
        sub=sub.sort_values('s2_interval_ms')
        full=slope_of(sub)
        # split-half: alternate S2 steps
        hA=slope_of(sub.iloc[0::2]); hB=slope_of(sub.iloc[1::2])
        out.append((u,full,hA,hB,sub.apd_s1_ms.median(),sub.apd_s2_ms.min(),sub.di_ms.min()))
    return pd.DataFrame(out,columns=['unit_id','slope','slope_hA','slope_hB',
                                     'apd_s1_med','apd_s2_min','di_min'])

def stv(df,b):
    """Short-term variability of APD80 over the steady S1 beats: the incumbent
    competitor. mean|APD(n+1)-APD(n)| / sqrt(2)."""
    s1=b[b.role=='S1'].beat.values
    piv=df.pivot(index='unit_id',columns='beat',values='apd80_ms')
    cols=[c for c in s1 if c in piv.columns]
    A=piv[cols]
    out=[]
    for u in A.index:
        v=A.loc[u].values
        d=np.abs(np.diff(v))
        d=d[np.isfinite(d)]
        out.append((u,np.nan if len(d)<5 else float(d.mean()/np.sqrt(2)),
                    float(np.nanmean(v))))
    return pd.DataFrame(out,columns=['unit_id','stv_ms','apd_s1_mean'])

def corr(a,b):
    m=np.isfinite(a)&np.isfinite(b)
    if m.sum()<5: return np.nan,int(m.sum())
    return float(np.corrcoef(a[m],b[m])[0,1]),int(m.sum())

res={}
tables={}
for tag,lab in [('s1s2_ctrl','Control'),('s1s2_na','Noradrenaline')]:
    df,b=load(tag)
    rest=restitution(df,b)
    pu=per_unit(rest)
    st=stv(df,b)
    t=pu.merge(st,on='unit_id')
    tables[lab]=t
    rest.to_csv(f'out/{tag}_restitution.csv',index=False)
    t.to_csv(f'out/{tag}_perunit.csv',index=False)
    r_half,n_half=corr(t.slope_hA.values,t.slope_hB.values)
    r_sa,_=corr(t.slope.values,t.apd_s1_med.values)
    res[lab]=dict(
        units=int(len(t)),
        n_s2_steps=int(rest.sweep.nunique()),
        apd_s1_med_ms=round(float(np.nanmedian(t.apd_s1_med)),1),
        slope_med=round(float(np.nanmedian(t.slope)),3),
        slope_iqr=[round(float(np.nanpercentile(t.slope,25)),3),round(float(np.nanpercentile(t.slope,75)),3)],
        slope_frac_gt1=round(float(np.nanmean(t.slope.values>1.0)),3),
        split_half_r=None if np.isnan(r_half) else round(r_half,3),
        split_half_n=n_half,
        slope_vs_apd_r=None if np.isnan(r_sa) else round(r_sa,3),
        stv_med_ms=round(float(np.nanmedian(t.stv_ms)),2),
        di_min_med_ms=round(float(np.nanmedian(t.di_min)),1),
    )

# paired, unit-by-unit, same camera geometry in the same heart
c,n=tables['Control'],tables['Noradrenaline']
mg=c.merge(n,on='unit_id',suffixes=('_c','_n'))
def dpaired(x,y):
    d=(y-x); d=d[np.isfinite(d)]
    if len(d)<5: return None
    return dict(n=int(len(d)),median_delta=round(float(np.median(d)),3),
                frac_increase=round(float((d>0).mean()),3),
                cohen_dz=round(float(d.mean()/d.std(ddof=1)),2) if d.std(ddof=1)>0 else None)
res['paired_drug_effect']=dict(
    units_matched=int(len(mg)),
    apd_s1_med=dpaired(mg.apd_s1_med_c.values,mg.apd_s1_med_n.values),
    slope=dpaired(mg.slope_c.values,mg.slope_n.values),
    stv=dpaired(mg.stv_ms_c.values,mg.stv_ms_n.values),
)
print(json.dumps(res,indent=2))
