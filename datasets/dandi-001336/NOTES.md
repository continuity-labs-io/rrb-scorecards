# DANDI 001336 (Acha et al. 2026): notes

Conformance triage completed on 2026-12-28 for Dandiset `001336` version `0.261202.2052`
(`10.48324/dandi.001336/0.261202.2052`, *Neuromodulation in neural organoids with shell MEAs*,
CC BY 4.0; companion article Acha et al. 2026, *Advanced Healthcare Materials*,
`10.1002/adhm.202503773`). The deposit is `blocked` (`does-not-conform`).

## Metadata and NWB assets inspected

- DANDI REST API metadata for Dandiset `001336`, published version `0.261202.2052` (2026-12-02), and all 32 NWB assets (`34,478,821,456` bytes across 3 `Homo sapiens` brain organoid subjects: `sub-SO1`, `sub-BO2`, and `sub-BO14`, Gracias Lab, Johns Hopkins University).
- HTTP byte-range HDF5 inspection (in ignored `work/` without downloading the archive) of the group tree, electrode table, and unit tables across all 32 `.nwb` assets.
- Full 30 kHz `/acquisition/ES_STIM/data` pulse-train scans across all 7 `sub-BO2` sessions (`sub-BO2_ses-BO2-W1Stim-111723-{5,10,20,30,40,50,60}uA233uS_ecephys.nwb`), full `0 to 480.21 s` `/acquisition/ES_STIM/data` scan of `sub-BO14_ses-BO14-W5D1-062524-20uA_ecephys.nwb` plus `300 to 481 s` scans of the remaining 6 `sub-BO14` sessions (`{5,10,30,40,50,60}uA`), and sample-aligned `/acquisition/ES/data` comparison of `sub-SO1_ses-SO1-230622-{PreStim,PostStim,Full}_ecephys.nwb` alongside `/units` and `/processing/sorted_spikes` reads in `sub-SO1_ses-SO1-230705-{PreStim,PostStim}_ecephys.nwb`.

## Electrodes and sorted units (`min-dataset-3`)

- `sub-SO1` (18 files) and `sub-BO2` (7 files) record on 3-electrode, 3-shank Intan 3D shell MEAs (`shankWestelec0`, `shankEastelec0`, `shankNorthelec0`, 30 kHz), capping physical channel count at 3 in 25 of 32 files.
- `sub-BO14` (7 files) records on a 16-electrode, 4-shank Intan 3D shell MEA (`W1`–`W4`, `E1`–`E4`, `N1`–`N4`, `S1`–`S4`, 30 kHz); 12 channels carry active signals and stimulation (`W1`, `W4`, `E1`–`E4`, `N1`–`N2`, `S1`–`S4`) while 4 channels (`W2`, `W3`, `N3`, `N4`) are identically zero in both `ES` and `ES_STIM`.
- Across all 32 NWB files, deposited sorted unit counts are **0 to 4 units per file**, failing `min-dataset-3` (8 active units) in every file:
  - `sub-BO14` (7 files): **1 sorted unit** (`unit_0_spike_times` in `/processing/sorted_spikes`, 285 to 910 spikes, 12-channel waveform templates) in 7/7 files (`0` in `/units`).
  - `sub-BO2` (7 files): **2 sorted units** (`unit_0`, `unit_1` in `/processing/sorted_spikes`) in 5 files (`5` to `40 uA`) and **0 sorted units** in 2 files (`50` and `60 uA`).
  - `sub-SO1` (18 files): **4 sorted units** in `230622-Full` (`/units`, stored as 30 kHz sample indices rather than seconds); **0 to 3 sorted units** across the 9 `PreStim`/spontaneous files (`230705-PreStim` carries 2 units in `/processing/sorted_spikes` and 1 unit in `/units`); and **0 sorted units** in 7 of 8 `PostStim` files (`230705-PostStim` duplicates the exact 825-spike `/units` vector from `230705-PreStim`, spanning `1,825.44 s` inside a `619.07 s` recording).

## Stimulation structure and timing (`min-dataset-2`, `min-dataset-4`, `min-dataset-6`, `min-dataset-7`)

NWB `/stimulus/presentation` and `/intervals` are empty in all 32 files, so stimulus timing must be read from 30 kHz `ElectricalSeries` traces:

- **`sub-BO2` (`7` files, `78.26 to 91.20 s`):** Each current-amplitude session (`5, 10, 20, 30, 40, 50, 60 uA`) logs `/acquisition/ES_STIM/data` containing **3 simultaneous biphasic current pulses** (`233.3 us`/phase, `466.7 us` total = 14 samples at 30 kHz across all 3 electrodes) after a `30.08 to 33.12 s` baseline (`t ≈ 30, 45, 60 s`). Inter-stimulus onset spacing across all 14 intervals is **`11.84 to 15.83 s` (median `15.13 s`)**, with **`17.86 to 31.07 s`** of post-stimulus recording after the third pulse. Passes `min-dataset-6` (`>= 2.0 s`) and `min-dataset-7` (`>= 3.0 s`), but fails `min-dataset-2` (3 trials vs 10 required) and `min-dataset-3` (0 to 2 units).
- **`sub-BO14` (`7` files, `480.04 to 481.07 s`):** Each current-amplitude session (`5` to `60 uA`) begins with a `329.83 to 332.58 s` (~5.5 min) zero-stimulation baseline in `/acquisition/ES_STIM/data`, followed by **5 simultaneous biphasic pulses** (`233.3 us`/phase, `466.7 us` total across all 12 active electrodes) at `t ≈ 330, 360, 390, 420, 450 s`. Inter-stimulus onset spacing across all 28 intervals is **`27.48 to 30.69 s` (median `30.00 s`)**, with **`29.84 to 30.88 s`** after the fifth pulse. Passes `min-dataset-6` and `min-dataset-7`, but fails `min-dataset-2` (5 trials vs 10 required) and `min-dataset-3` (1 sorted unit; even re-detecting multi-unit spikes per active electrode leaves 5 trials per file, and pooling separate files violates `min-dataset-1`).
- **`sub-SO1` (`18` files, `302.49 to 1,220.19 s`):** None of the 18 files include `ES_STIM`. Sample-exact comparison (`max |diff| = 0.0`) of `230622-PreStim` (`18,000,001` samples = `600.0000 s`), `230622-PostStim` (`18,320,832` samples = `610.6944 s`), and `230622-Full` (`36,440,832` samples = `1,214.6944 s`) shows that paired `PreStim` and `PostStim` files split one session while excising a `4.0000 s` stimulation window (`600.0000 to 604.0000 s`). Inside that gap (`601.2298 to 603.0607 s`, `1.831 s` span), `230622-Full` records **10 four-pulse 100 Hz bursts** (`0.010 s` intra-burst ISI) at **5 Hz** (`0.200 s` burst onset spacing, `0.170 s` inter-burst gap; 40 deflections > 3 V across all 3 electrodes), followed by `611.63 s` of continuous post-train recording. Treated as 1 conditioning episode, `230622-Full` has 1 trial (fails `min-dataset-2`); treated as 10 burst trials, it fails `min-dataset-6` (`0.17 s < 2.0 s`) and `min-dataset-7` (`0.20 s < 3.0 s`), alongside `min-dataset-3` (4 units) and `min-dataset-4` (no stimulus table).

## What would make a companion deposit scorable

Delivering at least 10 (preferably 20) pulse repetitions per current condition within a single continuous 16-electrode shell-MEA recording (keeping the 15 to 30 s inter-pulse spacing already used in `sub-BO2` and `sub-BO14`), sorting or thresholding at least 8 active units across the shell shanks, and recording pulse onsets in NWB `/intervals/trials` or `/stimulus/presentation` (under CC0 for atlas inclusion) would allow direct evaluation on the benchmark's spikes path.
