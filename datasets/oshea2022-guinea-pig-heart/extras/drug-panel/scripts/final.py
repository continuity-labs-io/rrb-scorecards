"""Consolidated panel result, with a metric that is not right-censored."""
import numpy as np, pandas as pd, json, sys
sys.path.insert(0,'.')
from dynamic import steps
CRIT=3.0
rng=np.random.default_rng(5)
PAIRS=[('H02052017','v_ctrl','v_vera','Verapamil','safe (hERG blocker, CiPA low risk)'),
       ('H11052017','e_ctrl','e_e4031','E4031','torsadogenic (IKr blocker)'),
       ('H21022017','dyn_ctrl','dyn_ibut','Ibutilide','torsadogenic (IKr blocker, clinical TdP)')]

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
        for u,a,al in zip(t.index,np.nanmedian(v,axis=1),np.nanmean(np.abs(np.diff(v,axis=1)),axis=1)):
            rows.append((u,round(c),a,al))
    return pd.DataFrame(rows,columns=['unit_id','cl_ms','apd_ms','alt_ms'])

def metrics(r):
    out=[]
    for u,s in r.groupby('unit_id'):
        s=s.sort_values('cl_ms')
        cls=s.cl_ms.values.astype(float); a=s.alt_ms.values
        ok=np.isfinite(a)
        # stable pacing floor: shortest cycle length held with alternans below CRIT
        stable=cls[ok&(a<CRIT)]
        floor=float(stable.min()) if len(stable) else np.nan
        a164=s.loc[(s.cl_ms-164).abs()<6,'apd_ms']
        a136=s.loc[(s.cl_ms-136).abs()<6,'alt_ms']
        out.append((u,floor,float(a164.iloc[0]) if len(a164) else np.nan,
                    float(a136.iloc[0]) if len(a136) else np.nan,
                    float(np.nanmin(cls)) ))
    return pd.DataFrame(out,columns=['unit_id','stable_floor_cl','apd_cl164','alt_cl136','cl_min_reached'])

res={}
for heart,tc,td,drug,klass in PAIRS:
    pc,pdd=metrics(tab(tc)),metrics(tab(td))
    mg=pc.merge(pdd,on='unit_id',suffixes=('_c','_d'))
    def eff(col):
        d=(mg[col+'_d']-mg[col+'_c']).values; d=d[np.isfinite(d)]
        if len(d)<5: return None
        return dict(n=int(len(d)),median_delta=round(float(np.median(d)),2),
                    dz=round(float(d.mean()/d.std(ddof=1)),2) if d.std(ddof=1)>0 else None)
    def m(t,c):
        v=t[c].values; v=v[np.isfinite(v)]
        return round(float(np.median(v)),1) if len(v) else None
    res[drug]=dict(heart=heart, clinical=klass, units_matched=int(len(mg)),
        ramp_shortest_cl=[m(pc,'cl_min_reached'),m(pdd,'cl_min_reached')],
        apd_cl164=[m(pc,'apd_cl164'),m(pdd,'apd_cl164')], d_apd=eff('apd_cl164'),
        stable_floor_cl=[m(pc,'stable_floor_cl'),m(pdd,'stable_floor_cl')], d_floor=eff('stable_floor_cl'),
        alt_cl136=[m(pc,'alt_cl136'),m(pdd,'alt_cl136')], d_alt136=eff('alt_cl136'))
open("out/panel.json","w").write(json.dumps(res,indent=2))
