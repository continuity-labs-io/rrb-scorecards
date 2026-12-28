"""Per-block, per-beat APD80 plus S1/S2 classification for O'Shea optical mapping files.

Unit = 4x4 pixel block (matches the earlier RRB score on this heart).
Beat roles: S1 = beat in a steady pacing train; S2 = beat whose preceding
interval is clearly shorter than the local S1 interval; POST = beats after the
S2 while the train is recovering.
"""
import numpy as np, pandas as pd, sys, json
import scipy.io as sio
from scipy.signal import savgol_filter, find_peaks
FS=500.0; DT=1000/FS; BLK=4

def load_blocks(f):
    im=sio.loadmat(f)['images'].astype(np.float32)
    V=-im[:,:64,:]
    mF=(-V).mean(2)
    T=V.shape[2]
    nb=V.shape[0]//BLK
    blocks=V.reshape(nb,BLK,nb,BLK,T).mean((1,3)).reshape(nb*nb,T)
    mFb=mF.reshape(nb,BLK,nb,BLK).mean((1,3)).reshape(nb*nb)
    return blocks, mFb, V[ (mF>0.5*np.percentile(mF,95)) ].mean(0)

def global_beats(tr, min_sep=25):
    d=np.diff(savgol_filter(tr,7,2))
    med=np.median(d); mad=np.median(np.abs(d-med))+1e-9
    pk,props=find_peaks(d,height=med+6*mad,distance=min_sep)
    if len(pk)<5: return pk
    h=props['peak_heights']
    return pk[h>=0.30*np.median(h)]

def beat_measures(x,g,gnext):
    lo=max(g-10,1); hi=min(g+15,len(x)-2)
    d=np.diff(x); k=lo+int(np.argmax(d[lo:hi]))
    if 1<=k<len(d)-1:
        a,b,c=d[k-1],d[k],d[k+1]; den=a-2*b+c
        off=0.5*(a-c)/den if den!=0 else 0.0
    else: off=0.0
    act=k+0.5+np.clip(off,-1,1)
    base=x[max(k-4,0):k].min() if k>=1 else x[k]
    pend=min(k+25,len(x)-1)
    p=k+int(np.argmax(x[k:pend])); peak=x[p]; amp=peak-base
    if amp<=0: return act,np.nan,amp
    thr=base+0.2*amp
    end=len(x)-1 if gnext is None else min(gnext+15,len(x)-1)
    seg=x[p:end]; below=np.nonzero(seg<thr)[0]
    if len(below)==0 or below[0]==0: return act,np.nan,amp
    j=p+below[0]; rep=(j-1)+(x[j-1]-thr)/(x[j-1]-x[j])
    return act,(rep-act)*DT,amp

def classify(g, s1_tol=6.0):
    """Label each beat S1 / S2 / POST / OTHER and number the S1-S2 sweeps."""
    iv=np.r_[np.nan,np.diff(g)*DT]
    n=len(g)
    # the S1 cycle length is the modal interval, to the nearest 2 ms
    r=np.round(iv[1:]/2)*2
    vals,cnt=np.unique(r[~np.isnan(r)],return_counts=True)
    s1cl=float(vals[np.argmax(cnt)])
    role=np.array(['OTHER']*n,dtype=object)
    for i in range(1,n):
        if abs(iv[i]-s1cl)<=s1_tol: role[i]='S1'
    # an S2 is a non-S1 short beat that directly follows an S1 run of >=5 beats
    sweep=np.full(n,-1)
    k=0
    for i in range(1,n):
        if role[i]!='S1' and iv[i]<s1cl-s1_tol and iv[i]>0.4*s1cl:
            run=0; j=i-1
            while j>=1 and role[j]=='S1': run+=1; j-=1
            if run>=5:
                role[i]='S2'; sweep[i]=k; k+=1
    # beats after an S2, until the next S1 run resumes
    for i in np.nonzero(role=='S2')[0]:
        j=i+1
        while j<n and role[j]!='S1':
            role[j]='POST'; sweep[j]=sweep[i]; j+=1
    return role, sweep, iv, s1cl

def run(f,out,label):
    U,mF,tr=load_blocks(f)
    tissue=mF>0.5*np.percentile(mF,95)
    g=global_beats(tr)
    role,sweep,iv,s1cl=classify(g)
    Us=savgol_filter(U,5,2,axis=1)
    rows=[]
    for u in np.nonzero(tissue)[0]:
        x=Us[u]
        for b,gb in enumerate(g):
            gn=g[b+1] if b+1<len(g) else None
            act,apd,amp=beat_measures(x,gb,gn)
            rows.append((f"b{u:03d}",b,gb,act,apd,amp/mF[u]*100))
    df=pd.DataFrame(rows,columns=['unit_id','beat','g_sample','act_sample','apd80_ms','amp_pct'])
    df['latency_ms']=(df.act_sample-df.g_sample)*DT
    beats=pd.DataFrame({'beat':np.arange(len(g)),'g_sample':g,'prev_iv_ms':iv,
                        'role':role,'sweep':sweep})
    beats['recording']=label
    df.to_parquet(f'{out}_unitbeats.parquet'); beats.to_csv(f'{out}_beats.csv',index=False)
    ns2=(role=='S2').sum()
    print(f"{label}: units {tissue.sum()} beats {len(g)} S1cl {s1cl:.0f}ms S2 beats {ns2} "
          f"apd_med {df.apd80_ms.median():.1f} nan {df.apd80_ms.isna().mean():.3f}")
    if ns2: print("  S2 intervals (ms):", np.round(iv[role=='S2']).astype(int).tolist())
    return beats

if __name__=='__main__': run(sys.argv[1],sys.argv[2],sys.argv[3])
