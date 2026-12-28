"""Robust global upstroke detection for O'Shea optical mapping files."""
import numpy as np
from scipy.signal import savgol_filter, find_peaks
FS=500.0; DT=1000/FS

def load_voltage(f):
    import scipy.io as sio
    im=sio.loadmat(f)['images'].astype(np.float32)
    V=-im[:,:64,:]                 # fluorescence falls on depolarization
    return V

def tissue_mask(V):
    mF=(-V).mean(2)
    return mF>0.5*np.percentile(mF,95), mF

def global_beats(tr, min_sep=25):
    """Upstrokes from the derivative of the tissue-mean trace.
    Threshold set from the derivative's own robust spread, not its max, so one
    large artifact cannot suppress every real beat."""
    d=np.diff(savgol_filter(tr,7,2))
    # robust scale: median absolute deviation of the derivative
    med=np.median(d); mad=np.median(np.abs(d-med))+1e-9
    # candidate peaks well above noise
    pk,props=find_peaks(d,height=med+6*mad,distance=min_sep)
    if len(pk)<5: return pk
    h=props['peak_heights']
    # keep peaks at least 30% as tall as the median accepted peak
    keep=h>=0.30*np.median(h)
    return pk[keep]
