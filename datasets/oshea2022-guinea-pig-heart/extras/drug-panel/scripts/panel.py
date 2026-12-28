"""Uniform dynamic-ramp analysis across the drug panel."""
import numpy as np, pandas as pd, json, sys
rng=np.random.default_rng(5)
CRIT=3.0
sys.path.insert(0,'.')
from dynamic import steps

PAIRS=[('H02052017','v_ctrl','v_vera','Verapamil'),
       ('H11052017','e_ctrl','e_e4031','E4031'),
       ('H21022017','dyn_ctrl','dyn_ibut','Ibutilide')]
def perunit(tag):
    df=pd.read_parquet(f'out/{tag}_unitbeats.parquet')
    b=pd.read_csv(f'out/{tag}_beats.csv')
    lab,cl=steps(b); b['step']=lab
    piv=df.pivot(index='unit_id',columns='beat',values='apd80_ms')
    rows=[]
    for s,c in cl.items():
        if c>200: continue
        bs=[x for x in b[b.step==s].beat.values if x in piv.columns]
        if len(bs)<5: continue
        tail=piv[bs[-min(10,len(bs)):]]
        v=tail.values
        apd=np.nanmedian(v,axis=1); alt=np.nanmean(np.abs(np.diff(v,axis=1)),axis=1)
        for u,a,al in zip(tail.index,apd,alt): rows.append((u,round(c),a,al))
    r=pd.DataFrame(rows,columns=['unit_id','cl_ms','apd_ms','alt_ms'])
    out=[]
    for u,s in r.groupby('unit_id'):
        s=s.sort_values('cl_ms'); cls=s.cl_ms.values.astype(float); a=s.alt_ms.values
        th=np.nan
        if np.isfinite(a).any() and np.nanmax(a)>=CRIT:
            i=int(np.max(np.nonzero(a>=CRIT)[0]))
            if i==len(cls)-1: th=cls[i]
            else:
                y0,y1=a[i],a[i+1]
                th=cls[i] if y0==y1 else cls[i]+(CRIT-y0)*(cls[i+1]-cls[i])/(y1-y0)
        a164=s.loc[(s.cl_ms-164).abs()<6,'apd_ms']
        out.append((u,th,float(a164.iloc[0]) if len(a164) else np.nan))
    return r, pd.DataFrame(out,columns=['unit_id','alt_thresh_cl','apd_cl164'])

res={}
for heart,tc,td,drug in PAIRS:
    rc,pc=perunit(tc); rd,pd_=perunit(td)
    mg=pc.merge(pd_,on='unit_id',suffixes=('_c','_d'))
    def eff(col):
        dd=(mg[col+'_d']-mg[col+'_c']).values; dd=dd[np.isfinite(dd)]
        if len(dd)<5: return None
        return dict(n=int(len(dd)),median_delta=round(float(np.median(dd)),2),
                    dz=round(float(dd.mean()/dd.std(ddof=1)),2) if dd.std(ddof=1)>0 else None)
    def med(t,col): 
        v=t[col].values; v=v[np.isfinite(v)]
        return round(float(np.median(v)),1) if len(v) else None
    res[f"{drug} ({heart})"]=dict(
        units_matched=int(len(mg)),
        apd_cl164_control=med(pc,'apd_cl164'), apd_cl164_drug=med(pd_,'apd_cl164'),
        d_apd_cl164=eff('apd_cl164'),
        alt_thresh_control=med(pc,'alt_thresh_cl'), alt_thresh_drug=med(pd_,'alt_thresh_cl'),
        d_alt_thresh=eff('alt_thresh_cl'),
    )
    # alternans magnitude by cycle length, both arms
    gc=rc.groupby('cl_ms').alt_ms.median(); gd=rd.groupby('cl_ms').alt_ms.median()
    res[f"{drug} ({heart})"]['alt_by_cl']={'control':{int(k):round(float(v),2) for k,v in gc.items()},
                                           'drug':{int(k):round(float(v),2) for k,v in gd.items()}}
print(json.dumps(res,indent=2))
