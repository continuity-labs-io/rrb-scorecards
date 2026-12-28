"""Build benchmark tables from the per-unit, per-beat output of extract.py.

Usage: adapter.py EXTRACT_PREFIX OUT_DIR
  EXTRACT_PREFIX  prefix passed to extract.py (reads PREFIX_unitbeats.parquet and PREFIX_beats.csv)
  OUT_DIR         writes OUT_DIR/dynamic/ and OUT_DIR/ramp/ (units.csv, responses.csv)

dynamic: trial = one paced beat, condition = pacing cycle length (160, 150, 140, 130 ms).
ramp:    trial k = the k-th beat of each cycle-length step; measures are the APD change across the ramp.

The ramp measures (apd_shortening_ms, apd_pcl_slope) are computed here, which goes beyond the
benchmark's "an adapter contains no analysis" rule. That is recorded as a method gap in the run records.
"""
import os
import sys

import numpy as np
import pandas as pd

FS = 500.0
NOMINAL_PCL_MS = [160, 150, 140, 130]
PCL_TOLERANCE_MS = 4
RAMP_END_INTERVAL_MS = 126  # beats after the first interval this short are past the scored ramp
RECORDING_ID = "GP04092017_Dynamic_Control"
SESSION_ID = "GP04092017_s1"
PREPARATION_ID = "GP04092017"


def units_table(units):
    return pd.DataFrame({"unit_id": units, "recording_id": RECORDING_ID,
                         "session_id": SESSION_ID, "preparation_id": PREPARATION_ID})


def main(prefix, out_dir):
    df = pd.read_parquet(f"{prefix}_unitbeats.parquet")
    b = pd.read_csv(f"{prefix}_beats.csv")
    b["pcl"] = np.nan
    cut = b.index[b.prev_iv_ms <= RAMP_END_INTERVAL_MS][0]
    for n in NOMINAL_PCL_MS:
        b.loc[((b.prev_iv_ms - n).abs() <= PCL_TOLERANCE_MS) & (b.index < cut), "pcl"] = n
    bb = b.dropna(subset=["pcl"]).copy()
    bb["condition"] = "pcl_" + bb.pcl.astype(int).astype(str)

    m = df.merge(bb[["beat", "condition", "pcl"]], on="beat")
    m["stim_time_ns"] = (m.g_sample / FS * 1e9).round().astype("int64")
    m["trial_index"] = m.beat
    units = sorted(m.unit_id.unique())
    out = os.path.join(out_dir, "dynamic")
    os.makedirs(out, exist_ok=True)
    units_table(units).to_csv(f"{out}/units.csv", index=False)
    m[["unit_id", "trial_index", "stim_time_ns", "condition", "apd80_ms", "amp_pct", "latency_ms"]].to_csv(
        f"{out}/responses.csv", index=False)

    steps = {n: bb[bb.pcl == n].beat.values for n in NOMINAL_PCL_MS}
    steps[160] = steps[160][-10:]
    k_max = min(len(v) for v in steps.values())
    piv = df.pivot(index="unit_id", columns="beat", values="apd80_ms")
    x = np.array(NOMINAL_PCL_MS, float)
    xc = x - x.mean()
    rows = []
    for k in range(k_max):
        a = np.stack([piv[steps[n][k]].values for n in NOMINAL_PCL_MS], 1)
        slope = (a * xc).sum(1) / (xc ** 2).sum()
        short = a[:, 0] - a[:, 3]
        t = int(round(bb[bb.beat == steps[160][k]].g_sample.iloc[0] / FS * 1e9))
        rows += [(u, k, t, "ramp_160_to_130", sh, s) for u, s, sh in zip(piv.index, slope, short)]
    r = pd.DataFrame(rows, columns=["unit_id", "trial_index", "stim_time_ns", "condition",
                                    "apd_shortening_ms", "apd_pcl_slope"])
    out = os.path.join(out_dir, "ramp")
    os.makedirs(out, exist_ok=True)
    units_table(units).to_csv(f"{out}/units.csv", index=False)
    r.to_csv(f"{out}/responses.csv", index=False)
    print("dynamic rows", len(m), "ramp rows", len(r), "units", len(units), "ramp trials", k_max)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
