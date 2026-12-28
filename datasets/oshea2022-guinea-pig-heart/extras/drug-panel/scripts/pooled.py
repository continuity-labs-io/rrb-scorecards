"""Across-heart replication. The honest unit of replication is the heart, so
every pair gives ONE delta per metric and the test is across those deltas."""
import numpy as np, pandas as pd, json, os, sys
CRIT=3.0
rng=np.random.default_rng(17)

PAIRS=[
 ('H02052017','v_ctrl','v_vera','Verapamil','safe'),
 ('H25042017B','h25042017B_ctrl','h25042017B_vera','Verapamil','safe'),
 ('H11052017','e_ctrl','e_e4031','E4031','torsadogenic'),
 ('H12052017','h12052017_ctrl','h12052017_e4031','E4031','torsadogenic'),
 ('H12052017b','h12052017b_ctrl','h12052017b_e4031','E4031','torsadogenic'),
 ('H19052017B','h19052017B_ctrl','h19052017B_e4031','E4031','torsadogenic'),
 ('H19052017C','h19052017C_ctrl','h19052017C_e4031','E4031','torsadogenic'),
 ('H21022017','dyn_ctrl','dyn_ibut','Ibutilide','torsadogenic'),
 ('H01032017','h01032017_ctrl','h01032017_ibut','Ibutilide','torsadogenic'),
 ('H04042017','h04042017_ctrl','h04042017_ibut','Ibutilide','torsadogenic'),
 ('H06032017','h06032017_ctrl','h06032017_ibut','Ibutilide','torsadogenic'),
 ('H28022017','h28022017_ctrl','h28022017_ibut','Ibutilide','torsadogenic'),
 ('H18052017','h18052017_ctrl','h18052017_hmr','HMR1556','QT+ but not TdP alone'),
 ('H19052017B','h19052017B_ctrl','h19052017B_hmr','HMR1556','QT+ but not TdP alone'),
 ('H19052017C','h19052017C_ctrl','h19052017C_hmr','HMR1556','QT+ but not TdP alone'),
 ('H18052017','h18052017_ctrl','h18052017_tdp','HMR+E4031','TdP observed in this heart'),
]

def steps(b,tol=6.0,min_beats=5):
    iv=b.prev_iv_ms.values; lab=np.full(len(b),-1); cl={}; k=0; i=1
    while i<len(b):
        if not np.isfinite(iv[i]): i+=1; continue
        j=i; ref=iv[i]
        while j<len(b) and np.isfinite(iv[j]) and abs(iv[j]-ref)<=tol:
            ref=0.7*ref+0.3*iv[j]; j+=1
        if j-i>=min_beats: lab[i:j]=k; cl[k]=float(np.median(iv[i:j])); k+=1
        i=j if j>i else i+1
    return lab,cl

def perstep(tag):
    """unit x cycle-length table of APD80 and beat-to-beat alternation."""
    if not os.path.exists(f'out/{tag}_beats.csv'): return None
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
    if not rows: return None
    return pd.DataFrame(rows,columns=['unit_id','cl_ms','apd_ms','alt_ms'])

def summarize(r):
    """Median over units, per cycle length."""
    return r.groupby('cl_ms').agg(apd=('apd_ms','median'),alt=('alt_ms','median'),n=('unit_id','size'))

def floor_of(g):
    """Shortest cycle length held with alternation under CRIT, plus a censoring flag.
    censored_low  = never destabilized inside the ramp, so the true floor is lower.
    censored_high = already unstable at the longest cycle length tested."""
    cl=g.index.values.astype(float); a=g.alt.values
    ok=np.isfinite(a)
    stable=cl[ok&(a<CRIT)]
    if len(stable)==0: return np.nan,'censored_high'
    f=float(stable.min())
    return f, 'censored_low' if f==cl.min() else 'ok'

rows=[]; detail={}
for heart,tc,td,drug,klass in PAIRS:
    rc,rd=perstep(tc),perstep(td)
    if rc is None or rd is None:
        rows.append(dict(heart=heart,drug=drug,klass=klass,status='missing')); continue
    gc,gd=summarize(rc),summarize(rd)
    common=sorted(set(gc.index)&set(gd.index))
    if not common:
        rows.append(dict(heart=heart,drug=drug,klass=klass,status='no_common_cl')); continue
    cl_ref=max(common)                       # slowest rate both arms share
    fc,sc=floor_of(gc); fd,sd=floor_of(gd)
    rows.append(dict(heart=heart,drug=drug,klass=klass,status='ok',
        units=[int(gc.n.max()),int(gd.n.max())],
        cl_ref=int(cl_ref),
        apd_c=round(float(gc.loc[cl_ref,'apd']),1), apd_d=round(float(gd.loc[cl_ref,'apd']),1),
        d_apd=round(float(gd.loc[cl_ref,'apd']-gc.loc[cl_ref,'apd']),1),
        floor_c=None if np.isnan(fc) else int(fc), floor_d=None if np.isnan(fd) else int(fd),
        cens_c=sc, cens_d=sd,
        d_floor=None if (np.isnan(fc) or np.isnan(fd)) else int(fd-fc),
        ramp_min=[int(gc.index.min()),int(gd.index.min())]))
    detail[f'{heart}|{drug}']={'control':{int(k):[round(float(v.apd),1),round(float(v.alt),2)] for k,v in gc.iterrows()},
                               'drug':{int(k):[round(float(v.apd),1),round(float(v.alt),2)] for k,v in gd.iterrows()}}
T=pd.DataFrame(rows)
T.to_csv('out/pooled_hearts.csv',index=False)
json.dump(detail,open('out/pooled_detail.json','w'),indent=1)
ok=T[T.status=='ok']
print(ok[['heart','drug','klass','cl_ref','apd_c','apd_d','d_apd','floor_c','floor_d','d_floor','cens_c','cens_d','ramp_min']].to_string(index=False))
print()
for drug,s in ok.groupby('drug'):
    da=s.d_apd.dropna().values
    df_=s.d_floor.dropna().astype(float).values
    clean=s[(s.cens_c=='ok')&(s.cens_d=='ok')].d_floor.dropna().astype(float).values
    print(f"{drug:10s} hearts={len(s)}  dAPD med {np.median(da):+6.1f} (all {np.sort(da)})")
    print(f"{'':10s}            dFloor med {np.median(df_):+6.1f} (all {np.sort(df_)})  uncensored n={len(clean)} med {np.median(clean) if len(clean) else float('nan'):+.1f}")
