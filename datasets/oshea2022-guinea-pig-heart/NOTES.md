# O'Shea 2022 guinea pig heart: notes

First real-tissue score for the benchmark (2026-12-08), and the first dataset filed in this repo.

- The steady measures are highly repeatable per unit: APD80 0.94, amplitude and activation delay about 0.998.
- The recovery-like measures are not, at the unit level: rate-adaptation slope 0.66, shortening 0.47.
  The drug panel in `extras/drug-panel/` explains why. Units inside one heart barely differ on these
  measures, so there is little between-unit variance to be reliable about. The preparation-level value is
  reproducible. The design answer is that the unit for a heart drug endpoint is the well or preparation.
- Nothing here is conclusive for the benchmark's claim. It is one guinea pig heart scored under a waiver.
  It shows the scoring machinery carries over to heart and names the rules that would have to change.

`extras/drug-panel/` is analysis beyond the benchmark covering 15 paired recordings from 13 hearts across
four compounds. It keeps its own README, scripts and data as written on 2026-12-09. Its scripts are not
part of the scored pipeline.
