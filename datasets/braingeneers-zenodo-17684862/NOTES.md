# Braingeneers Zenodo 17684862 (Robbins et al. 2025): notes

Conformance triage completed on 2026-12-28 for Zenodo record `17684862` (`10.5281/zenodo.17684862`,
*Goal-Directed Learning in Cortical Organoids - Experimental Data and Code*, CC BY 4.0).
The deposit is `blocked` (`does-not-conform`).

## Files inspected

- Zenodo record metadata (`https://zenodo.org/api/records/17684862`), `README.txt`, `README_data_structure.md`, and `data_access_example.py`.
- BrainDance experiment definitions and analysis modules: `recording_exp_def.py`, `causal_exp_def.py`, `causal_connectivity.py`, `cartpole_exp_def.py`, `phases.py`, `phases_analysis.py`, `data_loader.py`, `maxwell_env.py`, and `trainer.py`.
- `aggregated_experiment_data.pkl` (83,234,635 bytes; inspected in `work/` without committing). No raw MaxWell `.raw.h5` recordings or raw causal `_log.csv` files are included in the deposit.

## Preparations and units (`min-dataset-3`)

- The Zenodo record abstract describes 19 cortical organoids across 432 training cycles; `aggregated_experiment_data.pkl` contains 38 experiment entries across 16 deduplicated `organoid` IDs (15 `chip` IDs, batches 1 to 7; 28 `cycled` and 10 `continuous`) and 426 Cartpole runs (`229` `rl`, `67` `random`, `130` `none`).
- Each chip routes 753 to 1,020 channels (median 951) from a 26,400-electrode MaxWell MaxOne HD-MEA sampled at 20 kHz (`maxwell_env.py`, `phases_analysis.py`).
- `recording_exp_def.py` runs a 300 s (`60 * 5` s) spontaneous `RecordPhase`, detects local activity maxima (`HeatmapPhase`), and prunes overlapping multi-channel spike-triggered average footprints (`FootprintPhase`, `wind = 100` frames, `similarity_thresh = 0.65`).
- Across all 32 of 38 experiments with baseline and causal data (covering all 16 organoid IDs in the pickle), `n_units` (and `len(react_inds)`) ranges from **8 to 16 units (median 10)**—typically 2 `sensory_electrodes`, 2 `motor_electrodes`, and 4 to 12 (median 6) `training_electrodes`. That meets the 8-unit `min-dataset-3` requirement in 32/32 baseline/causal recordings (`N = 60` in `causal` is the 60-frame, 3.0 ms artifact-removal buffer in `causal_connectivity.py`, not the unit count).

## Phase-by-phase recording structure and recovery-window failures

- **Baseline (`recording_exp_def.py`, `baseline` dict):** 300 s spontaneous activity (`stim_electrodes = []`). `aggregated_experiment_data.pkl` retains per-unit summary vectors (`firing_rates_hz`, `median_isis_ms`, `burstiness`) and 15 ms / 150 ms pairwise STTC matrices (`sttc_first_order`, `sttc_multi_order`), with no stimulation and no spike timestamps.
- **Causal sweep (`causal_exp_def.py`, `causal_connectivity.py`, `causal` dict):** `NeuralSweepPhase` stimulates each selected electrode 50 times (`n_replicates = 50`, `400 mV`, `200 us`/phase biphasic square pulse, `order = 'rna'`) at `causal_freq = 2` Hz, spacing stimulus onsets **0.50 s** apart and extracting only a **0.20 s** post-stimulus window (`window_ms = 200` in `causal_connectivity.py` and `wind_ms = 200` in all 32 pickle entries; `CausalAnalysis(wind_ms = 300)` in `causal_exp_def.py`).
  - Fails `min-dataset-6` (0.50 s between pulses and 0.20 to 0.30 s extracted window vs 2.0 s minimum) and `min-dataset-7` (0.50 s onset spacing vs 3.0 s plus load duration).
  - Fails `min-dataset-5` (and `min-dataset-4`): `aggregated_experiment_data.pkl` omits causal stimulus timestamps and per-trial responses, storing only 50-replicate summary matrices (`first_order_connectivity` `< 10 ms`, `multi_order_connectivity` `10 to 200 ms`, and `burst_percent`).
- **Closed-loop Cartpole (`cartpole_exp_def.py`, `phases.py`, `trainer.py`, `cartpole` dict):** Each run (`n_episodes = 200`, `read_period_ms = 200`, `train_period_ms = 400`, `wait_period_ms = 3000`) logs per-pulse timestamps in `stim_log` (`sensory` and `train` tags). During `0.20 s` `read` steps, the 2 sensory electrodes are stimulated continuously at pole-angle-dependent rates (`((-+sin(pole_angle) + 0.15) * 7)**2` Hz; **0.23 s** median sensory ISI across 912,520 intervals, **0.22 s** overall median across 968,476 intervals). When episode reward fails to improve, `TetanusTrainer` delivers **10 Hz** (`0.10 s` nominal burst spacing, **0.11 s** median logged ISI, `10 ms` intra-burst delay across 2 or 5 electrodes) tetanus bursts over `0.40 s`.
  - Although `wait_period_ms = 3000` inserts a **3.0 s** (`3.08 s` median in `stim_log`) quiet pause after training bursts before the next episode's first sensory pulse, `CartPolePhase.run()` writes `game_log` rows only at the end of `0.20 s` `read` steps and logs no neural data during `train` or `wait`.
  - Even during `read`, `game_log` records `0.20 s` binned spike counts (`spike_count_l`, `spike_count_r`) on only the **2 motor channels**, failing `min-dataset-3` (8 units) and `min-dataset-5` (per-trial unit responses).

## What would make a companion deposit scorable

Running the single-electrode `NeuralSweepPhase` protocol at `<= 0.33` Hz (`>= 3.0` s onset spacing, providing `>= 2.0` s quiet post-stimulus recovery and `>= 1.0` s pre-stimulus baseline across the 8 to 16 selected units) and depositing the per-stimulus `_log.csv` timestamps alongside per-unit spike times (or raw `.raw.h5` recordings) would allow direct evaluation on the benchmark's spikes path (under CC0 for atlas inclusion).
