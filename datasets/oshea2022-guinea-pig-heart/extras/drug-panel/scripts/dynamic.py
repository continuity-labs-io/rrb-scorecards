"""Dynamic (steady-state) restitution and alternans across a pacing ramp.
Each ramp step = a run of beats at one cycle length. Per unit: APD80 at each
step, dynamic restitution slope, and alternans magnitude (odd/even APD split)."""
import numpy as np, pandas as pd, sys, json
rng=np.random.default_rng(11)

def steps(b, tol=6.0, min_beats=5):
    """Group beats into pacing steps by their preceding interval."""
    iv=b.prev_iv_ms.values
    lab=np.full(len(b),-1); cl={}
    k=0; i=1
    while i<len(b):
        if not np.isfinite(iv[i]): i+=1; continue
        j=i; ref=iv[i]
        while j<len(b) and np.isfinite(iv[j]) and abs(iv[j]-ref)<=tol:
            ref=0.7*ref+0.3*iv[j]; j+=1
        if j-i>=min_beats:
            lab[i:j]=k; cl[k]=float(np.median(iv[i:j])); k+=1
        i=j if j>i else i+1
    return lab, cl

def analyze(tag,lab_name):
    df=pd.read_parquet(f'out/{tag}_unitbeats.parquet')
    b=pd.read_csv(f'out/{tag}_beats.csv')
    lab,cl=steps(b)
    b['step']=lab
    piv=df.pivot(index='unit_id',columns='beat',values='apd80_ms')
    rows=[]
    for s,c in cl.items():
        bs=b[b.step==s].beat.values
        bs=[x for x in bs if x in piv.columns]
        if len(bs)<5: continue
        A=piv[bs]
        tail=A[bs[-min(10,len(bs)):]]          # last beats of the step = steady state
        odd=A[[x for x in bs[-10:] if (bs.index(x))%2==1]] if len(bs)>=4 else None
        v=tail.values
        apd=np.nanmedian(v,axis=1)
        # alternans: mean |APD(n+1)-APD(n)| over the steady tail
        alt=np.nanmean(np.abs(np.diff(v,axis=1)),axis=1)
        # short-term variability, same tail
        stv=alt/np.sqrt(2)
        for u,a,al,sv in zip(tail.index,apd,alt,stv):
            rows.append((u,s,c,a,c-a,al,sv,len(bs)))
    r=pd.DataFrame(rows,columns=['unit_id','step','cl_ms','apd_ms','di_ms','alt_ms','stv_ms','nbeats'])
    r['recording']=lab_name
    return r,cl

allr=[]
for tag,lab_name in [('dyn_ctrl','Control'),('dyn_ibut','Ibutilide')]:
    r,cl=analyze(tag,lab_name); allr.append(r)
    print(f"=== {lab_name} === steps:", {k:round(v) for k,v in cl.items()})
    g=r.groupby('cl_ms').agg(units=('unit_id','size'),apd=('apd_ms','median'),
                             di=('di_ms','median'),alt=('alt_ms','median'),stv=('stv_ms','median'))
    print(g.round(2).to_string())
R=pd.concat(allr); R.to_csv('out/dynamic_steps.csv',index=False)
