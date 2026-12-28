# Drug panel on O'Shea guinea pig optical mapping (2026-12-09)

Does a dynamic stability measure separate drugs that cause torsades in humans from a
hERG blocker that is clinically safe? Run on public data only.

Source: figshare 10.6084/m9.figshare.17158748.v1 (CC0), O'Shea et al. 2022 Sci Data
(doi 10.1038/s41597-022-01253-1). Files pulled from the 43 GB zip by byte range with
scripts/getfiles.py. All recordings 500 Hz, 64x64 voltage frames, unit = 4x4 pixel block.

## Recordings used

Paired within one heart, identical pacing ramp in both arms of each pair:

| Heart | Control | Drug | Drug class | Human outcome |
| --- | --- | --- | --- | --- |
| 02052017 | Control Baseline | Verapamil Baseline | hERG blocker + ICa blocker | safe, CiPA low risk |
| 11052017 | Control Baseline | E4031 Baseline | selective IKr blocker | torsadogenic |
| 21022017 | Control dynamic 1 | Ibutilide dynamic 1 | IKr blocker | clinical TdP, withdrawn in markets |
| 04092017 | S1S2 Control | S1S2 Noradrenaline | beta agonist | n/a (physiological) |

## Result

Static readout = APD80 at a fixed cycle length of 164 ms.
Dynamic readout = stable pacing floor, the shortest cycle length a unit holds with
beat-to-beat APD alternation below 3 ms. Lower floor = more stable tissue.

| Drug | APD80 at CL 164 (ctrl -> drug) | dz | Stable floor (ctrl -> drug) | delta | dz |
| --- | --- | --- | --- | --- | --- |
| Verapamil (safe) | 105.5 -> 99.1 ms | -0.24 | 136 -> 78 ms | -58 ms | -3.63 |
| E4031 (TdP) | 103.9 -> 116.1 ms | +3.84 | 116 -> 136 ms | +20 ms | +2.45 |
| Ibutilide (TdP) | 104.4 -> 115.0 ms | +3.02 | 126 -> 146 ms | +20 ms | +2.13 |

Both torsadogenic drugs move the instability threshold about 20 ms toward slower rates,
in two different hearts, by nearly the same amount. Verapamil moves it 58 ms the other
way and abolished rate-dependent alternans down to a cycle length of 78 ms.

Static APD80 prolongs strongly on the two dangerous drugs with dz 3.02 and 3.84, and
shortens slightly on the safe compound with dz -0.24 rather than falsely prolonging. The
dynamic measure shifts in the destabilizing direction on both dangerous drugs and gives
its largest effect in the stabilizing direction on the safe compound.

Sign is stable for an alternans criterion of 2 to 6 ms (scripts/sens.py):
verapamil -38 to -68 ms, E4031 +10 to +30 ms, ibutilide +20 to +30 ms.

## S1-S2 restitution, control vs noradrenaline (heart 04092017)

Proper S1-S2 sweeps, S1 cycle length 190 ms in both arms, 7 and 8 S2 steps.
Monoexponential restitution fit per unit, slope read at MATCHED diastolic intervals,
because the two runs reached different shortest intervals (16.7 vs 22.2 ms).

- APD80 plateau: 122.7 -> 96.6 ms
- Recovery time constant tau: 18.0 -> 26.1 ms
- Slope at DI 25 ms: 1.362 [1.337, 1.400] -> 1.034 [1.005, 1.061]
- Slope at DI 30 ms: 1.035 -> 0.848; units above the slope-1 instability criterion 72% -> 12%
- Slope at DI 40 and 50 ms: no material change

Reading the slope at each run's own shortest interval instead of a matched one inflated
the effect from -0.18 to -1.0. Matched intervals are required.

## Limits

- One heart per drug, one recording per arm. The real n is 1, not 200.
- Units inside one heart are coupled tissue, not independent samples. The per-unit dz
  measures spatial consistency within a preparation, not biological replication.
- Three drugs, all ion-channel tool compounds. Not a validated panel.
- Restitution slope varies little between units in a whole heart (control IQR
  0.836-0.959), so per-unit reliability is low by construction. Split-half r was 0.18
  (control) and 0.33 (noradrenaline) on a common interval axis, and negative when the
  diastolic interval was computed per unit, because noise in the preceding S1 APD enters
  the x axis. Preparation-level reproducibility is good: bootstrap CI on the median
  slope spans about 0.05, and splitting units into halves gives an SD of 0.05 to 0.10.
  The implication for the benchmark is that the unit for a drug-safety endpoint should
  be the preparation or well, not the electrode.
- The verapamil heart had a higher baseline alternans floor (about 2.6 ms vs 1.1-1.7 ms
  in the others), so absolute floors are not comparable across hearts. Only the
  within-heart change is.
- Stimulus times inferred from the optical upstroke. Own APD80 extractor, still not
  validated against ElectroMap. Analysis choices made the same day, not pre-registered.

## Reproduce

1. `scripts/getfiles.py OUTDIR "<path in zip>"` pulls single files by byte range.
   figshare download links expire in about 10 s, so one file per invocation.
2. `scripts/extract_s1s2.py FILE.mat out/PREFIX LABEL` writes per-unit, per-beat APD80
   and labels each beat S1 / S2 / POST.
3. `scripts/analyze3.py` fits S1-S2 restitution at matched diastolic intervals.
4. `scripts/final.py` writes data/panel.json, the drug panel table.
5. `scripts/sens.py` sweeps the alternans criterion.

Needs numpy, pandas, scipy, pyarrow, remotezip. Run from the scripts directory with the
.mat files in a separate directory.

---

# Replication across hearts (2026-12-09, later the same day)

15 paired recordings from 13 hearts across four compounds, matching one control arm and
one drug arm on the same pacing ramp in each pair. Two hearts were tested under two
separate potassium-channel-blocker arms, E4031 and HMR 1556, in `scripts/pooled.py`, so
each pair gives one within-heart delta per metric while 13 hearts are distinct across the
pooled set. APD80 is read at the slowest cycle length both arms share. The stability floor
is the shortest cycle length held with beat-to-beat APD alternation under 3 ms.

| Drug | Human outcome | Hearts | delta APD80 per heart (ms) | median | delta floor per heart (ms) | median |
| --- | --- | --- | --- | --- | --- | --- |
| Verapamil | safe, CiPA low risk | 2 | -7.6, -5.0 | -6.3 | -68, -48 | -58 |
| E4031 | torsadogenic | 5 | +9.3, +10.0, +11.8, +12.3, +12.3 | +11.8 | +10, +10, +20, +30 | +15 |
| Ibutilide | clinical TdP | 5 | +4.8, +10.5, +11.3, +12.4, +13.6 | +11.3 | 0, +1, +10, +20, +30 | +10 |
| HMR 1556 | QT prolonging, not torsadogenic alone | 3 | +29.0, +29.0, +30.9 | +29.0 | +50, +50 | +50 |

One E4031 heart and one HMR heart are censored on the floor metric: the tissue was
already alternating at the longest cycle length tested, so no floor exists. One verapamil
heart is censored the other way, stable to the shortest cycle length the ramp reached, so
its -68 ms is a lower bound on the stabilization.

## What replicated

Verapamil, the clinically safe dual-channel blocker, shortened APD80 and lowered the
stability floor in 2 of 2 recordings by 48 and 68 ms. The three potassium-current
blockers prolonged APD80 across all 13 recordings and worsened the stability floor by
10 to 50 ms in 9 of 11 measurable recordings, with two ibutilide recordings moving 0 and
+1 ms and none improving.

## What did not replicate: magnitude does not track clinical risk

HMR 1556 is the least torsadogenic of the three blockers when given alone. Lengyel et al.
2007 (doi 10.1038/sj.bjp.0707297) found it prolonged QTc about 12% in conscious dogs with
no torsades, and torsades appeared only when combined with an IKr blocker. Here it is the
most destabilizing drug of the four, on both metrics, in all three hearts.

Two reasons, both specific to this preparation:

1. Guinea pig ventricle leans on IKs far more than human ventricle does, so blocking IKs
   removes more repolarization reserve in guinea pig than the clinical record implies.
2. O'Shea's own group used HMR 1556 as part of an arrhythmia induction protocol. The file
   `_GP18052017_TdP (500nmol HMR, 2uM E4031).mat` names it. HMR is a destabilizer by
   design in these experiments, so a clinical safety label does not transfer.

In heart 18052017, HMR alone took beat-to-beat APD variability from 4.51 to 15.40 ms and
the tissue could not be paced below a cycle length of 146 ms at all.

## The gap this exposes

This archive contains no drug that prolongs APD and is clinically safe. Verapamil, the
one safe compound here, shortens APD, so a static APD readout already calls it correctly.
That means this dataset cannot demonstrate that a dynamic measure beats a static one on
specificity. It can only show that the dynamic measure is reproducible across 15 paired
recordings from 13 hearts, with two hearts tested under two separate
potassium-channel-blocker arms in `scripts/pooled.py`, never shifts in the wrong
direction, and carries a stabilize-versus-destabilize axis that the magnitude of an APD
change does not.

The decisive comparison needs a human channel complement, because the species difference
in IKs reliance is exactly what broke the HMR case, and it needs compounds that prolong
repolarization and are nonetheless safe. That is an argument for the hiPSC-cardiomyocyte
run, not a substitute for it.

## The torsade recording

`_GP18052017_TdP (500nmol HMR, 2uM E4031).mat` is not analyzable with this pipeline. It
has no sustained paced rhythm: 61 detected upstrokes at a median interval of 583 ms. No
claim is made about it here.

## Added files

- `scripts/pooled.py` runs the across-heart analysis and writes `data/pooled_hearts.csv`
  and `data/pooled_detail.json`.
- `data/pooled_hearts.csv` is the table above plus censoring flags and ramp coverage.
