import importlib.util
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
EXTRACT_PATH = ROOT / "datasets" / "oshea2022-guinea-pig-heart" / "extract.py"


def _load_extract_module():
    spec = importlib.util.spec_from_file_location("oshea_extract", EXTRACT_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _synthetic_paced_trace(beat_onsets, num_samples=1200):
    t = np.arange(num_samples, dtype=np.float64)
    trace = np.zeros_like(t)
    for onset in beat_onsets:
        upstroke = 1.0 / (1.0 + np.exp(-(t - onset) / 1.5))
        repol = 1.0 / (1.0 + np.exp((t - (onset + 40.0)) / 5.0))
        trace += upstroke * repol
    return trace


def test_global_beats_recovers_train_despite_large_artifact_spike():
    extract = _load_extract_module()
    expected_onsets = [100, 180, 260, 340, 420, 500, 580, 660]
    trace = _synthetic_paced_trace(expected_onsets, num_samples=900)
    # Inject a huge isolated artifact step/spike far taller than real upstrokes.
    trace[800:804] += 25.0

    peaks = extract.global_beats(trace)
    for onset in expected_onsets:
        assert np.any(np.abs(peaks - onset) <= 2), f"missed beat near {onset}: {peaks}"


def test_global_beats_filters_small_secondary_peaks_when_five_or_more_present():
    extract = _load_extract_module()
    rng = np.random.default_rng(0)
    expected_onsets = [100, 180, 260, 340, 420, 500]
    trace = _synthetic_paced_trace(expected_onsets, num_samples=750)
    trace += rng.normal(0.0, 1e-4, size=trace.shape)
    # Add a sub-30% bump well above baseline noise but far smaller than real beats.
    t = np.arange(trace.size, dtype=np.float64)
    small_bump = (
        0.10
        / (1.0 + np.exp(-(t - 640.0) / 1.5))
        * (1.0 / (1.0 + np.exp((t - 660.0) / 4.0)))
    )
    trace += small_bump

    peaks = extract.global_beats(trace)
    assert len(peaks) == len(expected_onsets)
    for peak, onset in zip(peaks, expected_onsets):
        assert abs(int(peak) - onset) <= 2


def test_global_beats_skips_median_height_filter_below_five_candidates():
    extract = _load_extract_module()
    rng = np.random.default_rng(1)
    onsets = [100, 200, 300]
    trace = _synthetic_paced_trace(onsets, num_samples=550)
    trace += rng.normal(0.0, 1e-4, size=trace.shape)
    # Fourth peak is smaller than 30% of the main beats, so total candidates == 4 (< 5).
    t = np.arange(trace.size, dtype=np.float64)
    fourth = (
        0.15
        / (1.0 + np.exp(-(t - 420.0) / 1.5))
        * (1.0 / (1.0 + np.exp((t - 445.0) / 4.0)))
    )
    trace += fourth

    peaks = extract.global_beats(trace)
    assert len(peaks) == 4
