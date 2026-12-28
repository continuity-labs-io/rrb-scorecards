"""Per-unit alternans threshold and effect sizes: static APD vs dynamic measures."""
import numpy as np, pandas as pd, json
rng=np.random.default_rng(3)
R=pd.read_csv('out/dynamic_steps.csv')
CRIT=3.0   # ms of beat-to-beat APD alternation that counts as alternans

def threshold(sub):
    """Longest cycle length at which alternans exceeds CRIT, by linear
    interpolation between adjacent ramp steps. Higher = unstable at slower rates."""
    s=sub.sort_values('cl_ms')          # ascending CL
    cl=s.cl_ms.values; a=s.alt_ms.values
    m=np.isfinite(cl)&np.isfinite(a)&(cl<200)
    cl,a=cl[m],a[m]
    if len(cl)<3 or a.max()<CRIT: return np.nan
    i=np.max(np.nonzero(a>=CRIT)[0])            # slowest rate still above CRIT
    if i==len(cl)-1: return float(cl[i])
    x0,x1=cl[i],cl[i+1]; y0,y1=a[i],a[i+1]
    if y0==y1: return float(x0)
    return float(x0+(CRIT-y0)*(x1-x0)/(y1-y0))

out={}
per={}
for lab,sub in R.groupby('recording'):
    rows=[]
    for u,s in sub.groupby('unit_id'):
        t=threshold(s)
        # static readout: APD at the matched slow pacing rate both runs share
        a174=s.loc[(s.cl_ms-174).abs()<4,'apd_ms']
        a136=s.loc[(s.cl_ms-136).abs()<4,'apd_ms']
        al136=s.loc[(s.cl_ms-136).abs()<4,'alt_ms']
        stv174=s.loc[(s.cl_ms-174).abs()<4,'stv_ms']
        rows.append((u,t,
                     float(a174.iloc[0]) if len(a174) else np.nan,
                     float(a136.iloc[0]) if len(a136) else np.nan,
                     float(al136.iloc[0]) if len(al136) else np.nan,
                     float(stv174.iloc[0]) if len(stv174) else np.nan))
    t=pd.DataFrame(rows,columns=['unit_id','alt_thresh_cl','apd_cl174','apd_cl136','alt_cl136','stv_cl174'])
    per[lab]=t
    def boot(v,reps=2000):
        v=v[np.isfinite(v)]
        if len(v)<5: return None
        b=[np.median(rng.choice(v,len(v),replace=True)) for _ in range(reps)]
        return [round(float(np.percentile(b,2.5)),2),round(float(np.percentile(b,97.5)),2)]
    out[lab]={c:dict(med=round(float(np.nanmedian(t[c])),2),ci95=boot(t[c].values),
                     n=int(np.isfinite(t[c]).sum())) for c in t.columns[1:]}

c,i=per['Control'],per['Ibutilide']
mg=c.merge(i,on='unit_id',suffixes=('_c','_i'))
out['paired']={}
for col in ['alt_thresh_cl','apd_cl174','apd_cl136','alt_cl136','stv_cl174']:
    d=(mg[col+'_i']-mg[col+'_c']).values; d=d[np.isfinite(d)]
    if len(d)<5: continue
    out['paired'][col]=dict(n=int(len(d)),median_delta=round(float(np.median(d)),2),
        frac_increase=round(float((d>0).mean()),3),
        dz=round(float(d.mean()/d.std(ddof=1)),2) if d.std(ddof=1)>0 else None)
print(json.dumps(out,indent=2))
mg.to_csv('out/dynamic_paired.csv',index=False)
