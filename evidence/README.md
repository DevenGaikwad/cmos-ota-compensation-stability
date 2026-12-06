# Simulation evidence

The [manifest](manifest.json) identifies the exact source, engine and run. [Cases](cases.csv) contains the 216 named experimental runs, including the pin-swap detection, diagnostic cases and two supply-temperature matrices. Its `report` field is relative to a regenerated full-run folder. [Candidates](candidates.csv) groups the 120 search simulations by the 40 parameter pairs. The [summary](summary.json) holds the selection and independent calibration results.

| Claim | Checkable artifact |
| --- | --- |
| Direct-Miller 2 pF instability and RHP poles | [Case record](replay/A07-A-2pF/case.json) and [PZ log](replay/A07-A-2pF/closed_pz/simulation.log) |
| Fixed Cc and 4.1 kΩ comparison | [Case record](replay/A07-B-2pF/case.json) |
| Nominal 2 pF selected OTA and gm estimates | [Case record](replay/A13-final-2pF/case.json) |
| Limiting nominal 5 pF case | [Case record](replay/A13-final-5pF/case.json), [deck](replay/A13-final-5pF/series/deck.cir) and [comparison figure](figures/bode_5pf.png) |
| Exact cold fixed and rail-referenced runs | [Fixed-bias record](replay/A15-fixed-limit-refined/case.json) and [rail-referenced record](replay/A15-rail-limit-refined/case.json) |
| Direct numerical recheck | [5 pF full precision vectors](replay/A13-final-5pF/vectors.npz) and [checksum index](checksums.json) |

The replay archive retains each case's frequency and real/imaginary return-ratio columns, full time series for the small edges, and two independently solved DC targets. Read it with NumPy and `python -m scripts.verify_public --evidence evidence`. Full raw per-analysis logs and original named vectors regenerate via the [source quick start](../README.md).
