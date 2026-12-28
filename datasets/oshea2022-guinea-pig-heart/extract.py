"""Extract per-block, per-beat APD80 measures from O'Shea guinea pig optical mapping."""

import sys

import numpy as np
import pandas as pd
import scipy.io as sio
from scipy.signal import find_peaks, savgol_filter

FS = 500.0
DT = 1000 / FS
BLK = 4


def load_units(mat_path):
    """Load inverted 4x4 block voltage traces and baseline fluorescence from a .mat.

    Args:
        mat_path: Path to an O'Shea optical mapping ``.mat`` file containing an
            ``images`` array whose left 64 columns store voltage-dye frames.

    Returns:
        Tuple ``(unit_traces, unit_mean_fluorescence)`` where ``unit_traces`` has shape
        ``(256, num_samples)`` with depolarization oriented upward and
        ``unit_mean_fluorescence`` has shape ``(256,)`` with time-averaged block
        intensity.
    """
    images = sio.loadmat(mat_path)["images"].astype(np.float32)
    voltage = -images[:, :64, :]  # fluorescence falls on depolarization
    mean_fluorescence = (-voltage).mean(2)
    num_samples = voltage.shape[2]
    blocks = voltage.reshape(16, BLK, 16, BLK, num_samples).mean((1, 3))
    block_fluorescence = mean_fluorescence.reshape(16, BLK, 16, BLK).mean((1, 3))
    return blocks.reshape(256, num_samples), block_fluorescence.reshape(256)


def global_beats(trace, min_separation=25):
    """Detect global optical upstroke sample indices from a tissue-mean voltage trace.

    Args:
        trace: One-dimensional array containing the tissue-averaged optical voltage
            signal across time.
        min_separation: Minimum separation in samples between detected upstrokes.
            Defaults to 25 samples (50 ms at 500 Hz).

    Returns:
        One-dimensional integer NumPy array of sample indices for accepted upstrokes.
    """
    derivative = np.diff(savgol_filter(trace, 7, 2))
    # Anchor the noise threshold to the derivative's median absolute deviation rather
    # than its global maximum so a single large artifact spike cannot inflate the
    # threshold and suppress every physiological beat.
    median_deriv = np.median(derivative)
    mad_deriv = np.median(np.abs(derivative - median_deriv)) + 1e-9
    candidate_peaks, properties = find_peaks(
        derivative,
        height=median_deriv + 6 * mad_deriv,
        distance=min_separation,
    )
    if len(candidate_peaks) < 5:
        return candidate_peaks
    peak_heights = properties["peak_heights"]
    # Reject small suprathreshold noise blips relative to the median candidate upstroke
    # height so isolated outlier spikes do not distort the secondary amplitude gate.
    return candidate_peaks[peak_heights >= 0.30 * np.median(peak_heights)]


def beat_measures(unit_trace, beat_sample, next_beat_sample):
    """Compute sub-sample activation time, APD80, and amplitude for one unit beat.

    Args:
        unit_trace: Smoothed one-dimensional optical voltage trace for a single unit.
        beat_sample: Global upstroke sample index anchoring the current beat search
            window.
        next_beat_sample: Global upstroke sample index of the following beat, or
            ``None`` when measuring the final beat in the recording.

    Returns:
        Tuple ``(activation_sample, apd80_ms, amplitude)`` giving sub-sample activation
        index, action potential duration at 80% repolarization in milliseconds (or
        ``np.nan`` if repolarization is not reached), and baseline-to-peak amplitude.
    """
    lo = max(beat_sample - 10, 1)
    hi = min(beat_sample + 15, len(unit_trace) - 2)
    deriv = np.diff(unit_trace)
    # Locate maximum dF/dt between samples k and k + 1, then refine by parabola.
    k = lo + int(np.argmax(deriv[lo:hi]))
    if 1 <= k < len(deriv) - 1:
        a, b, c = deriv[k - 1], deriv[k], deriv[k + 1]
        denom = a - 2 * b + c
        offset = 0.5 * (a - c) / denom if denom != 0 else 0.0
    else:
        offset = 0.0
    activation_sample = k + 0.5 + np.clip(offset, -1, 1)
    baseline = unit_trace[max(k - 4, 0) : k].min() if k >= 1 else unit_trace[k]
    peak_end = min(k + 25, len(unit_trace) - 1)
    peak_idx = k + int(np.argmax(unit_trace[k:peak_end]))
    peak_val = unit_trace[peak_idx]
    amplitude = peak_val - baseline
    if amplitude <= 0:
        return activation_sample, np.nan, amplitude
    threshold = baseline + 0.2 * amplitude
    end = (
        len(unit_trace) - 1
        if next_beat_sample is None
        else min(next_beat_sample + 15, len(unit_trace) - 1)
    )
    segment = unit_trace[peak_idx:end]
    below = np.nonzero(segment < threshold)[0]
    if len(below) == 0 or below[0] == 0:
        return activation_sample, np.nan, amplitude
    j = peak_idx + below[0]
    repol_sample = (j - 1) + (unit_trace[j - 1] - threshold) / (
        unit_trace[j - 1] - unit_trace[j]
    )
    return activation_sample, (repol_sample - activation_sample) * DT, amplitude


def run(mat_path, output_prefix):
    """Extract per-unit beat measures and global beat intervals to Parquet and CSV.

    Args:
        mat_path: Path to the input O'Shea ``.mat`` optical mapping recording.
        output_prefix: Output path prefix; writes ``<output_prefix>_unitbeats.parquet``
            and ``<output_prefix>_beats.csv``.
    """
    unit_traces, mean_fluorescence = load_units(mat_path)
    tissue = mean_fluorescence > 0.5 * np.percentile(mean_fluorescence, 95)
    beats_idx = global_beats(unit_traces[tissue].mean(0))
    rows = []
    smoothed = savgol_filter(unit_traces, 5, 2, axis=1)
    for unit_idx in np.nonzero(tissue)[0]:
        trace = smoothed[unit_idx]
        for beat_num, beat_sample in enumerate(beats_idx):
            next_sample = (
                beats_idx[beat_num + 1] if beat_num + 1 < len(beats_idx) else None
            )
            act, apd, amp = beat_measures(trace, beat_sample, next_sample)
            rows.append(
                (
                    f"b{unit_idx:03d}",
                    beat_num,
                    beat_sample,
                    act,
                    apd,
                    amp / mean_fluorescence[unit_idx] * 100,
                )
            )
    df = pd.DataFrame(
        rows,
        columns=["unit_id", "beat", "g_sample", "act_sample", "apd80_ms", "amp_pct"],
    )
    df["latency_ms"] = (df.act_sample - df.g_sample) * DT
    intervals_ms = np.diff(beats_idx) * DT
    beats = pd.DataFrame(
        {
            "beat": np.arange(len(beats_idx)),
            "g_sample": beats_idx,
            "prev_iv_ms": np.r_[np.nan, intervals_ms],
            "next_iv_ms": np.r_[intervals_ms, np.nan],
        }
    )
    df.to_parquet(output_prefix + "_unitbeats.parquet")
    beats.to_csv(output_prefix + "_beats.csv", index=False)
    print(
        output_prefix,
        "units",
        tissue.sum(),
        "beats",
        len(beats_idx),
        "apd median",
        df.apd80_ms.median(),
        "nan frac",
        df.apd80_ms.isna().mean(),
    )
    print(df.groupby("unit_id").apd80_ms.median().describe())


if __name__ == "__main__":
    run(sys.argv[1], sys.argv[2])
