# Two-Stage CMOS OTA for a Capacitive-Load Sensor Buffer

What changing only the resistor and capacitor around the same seven-transistor OTA does to loop stability and settling.

![OTA architecture and the unity feedback path](evidence/figures/architecture.png)

The verified educational design uses **3 pF and 7.5 kΩ**. At 1.80 V and 27 °C it met the 60° target at each required load (1, 2 and 5 pF). The 5 pF case reached **70.90°** phase margin and **84.71 ns** worst-direction 1% settling for a 10 mV input step. Quiescent core power was **159.13 µW**, using ideal external gate biases.

| 5 pF case | Phase margin | Loop crossover | 10 mV worst settling | Closed-loop pole check |
| --- | ---: | ---: | ---: | --- |
| 6 pF direct Miller | −8.04° | 8.32 MHz | Unobserved in 2 µs | Two RHP poles |
| 6 pF + 4.1 kΩ, fixed laboratory comparison | 53.87° | 5.98 MHz | 180.53 ns | No RHP poles returned |
| 3 pF + 7.5 kΩ, selected | 70.90° | 10.84 MHz | 84.71 ns | No RHP poles returned |

The same final compensation had **31.17°** at 1.71 V, 0 °C and 5 pF with the fixed PMOS gate bias. An independent experiment kept ideal PMOS `VSG` at 0.70 V. At that condition phase margin rose to **68.63°**, and all 27 evaluated supply-temperature-load combinations met the provisional criteria. This experiment motivates a physical bias circuit in the PDK phase. [Sensitivity table](evidence/cases.csv)

![Measured return ratio for three configurations at 5 pF](evidence/figures/bode_5pf.png)

## Quick start

Verified with Python 3.12.16 and the ngspice 44.2 shared library. The runner also accepts the ordinary ngspice command-line executable, which is the intended installation path for other computers and CI. Set `OTA_NGSPICE_LIBRARY` to the installed shared-library path if auto-discovery does not find it.

```bash
python -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python -m scripts.run_suite smoke --out runs/smoke
.venv/bin/python -m scripts.run_suite case --cc 3 --rz 7500 --load 5 --out runs/check-5pf
```

On Windows PowerShell use `py -3.12 -m venv .venv` and `.\.venv\Scripts\python.exe` for the remaining commands. Install an official ngspice build and verify `ngspice --version`. WSL can use the Linux recipe and its distribution package. Relative paths, UTF-8 source and shell-free simulator subprocesses also support checkout paths with spaces. [ngspice downloads and documentation](https://ngspice.sourceforge.io/download.html)

The smoke run reproduces the 6 pF + 4.1 kΩ baseline at 2 pF. Check `cases.csv` and its `A07-B-2pF/case.json`. The custom case reports the final 5 pF point. Each invocation requires a new output folder so earlier evidence survives.

```bash
python -m scripts.run_suite full --out runs/full --jobs 6
python -m scripts.make_figures --run runs/full --out runs/figures
python -m scripts.verify_public --evidence evidence
```

## Design and evidence

| Read or run | What it contains |
| --- | --- |
| [Transistor schematic](evidence/figures/transistor_schematic.png) and [canonical netlist](design/ota_core.cir) | NMOS pair, PMOS mirror, NMOS output stage, pins and compensation node |
| [Design and derivation](docs/design.md) | Bias, headroom, bilateral KCL, SPICE poles and zero |
| [Verification method](docs/verification.md) | Independent two-port and series probes, settling definition, case grid, diagnostic failures |
| [Case results](evidence/cases.csv) and [candidate grid](evidence/candidates.csv) | Complete numerical summaries with per-case conditions |
| [Evidence index](evidence/README.md) | Short path from a report claim to a deck, vector and case record |
| [Cadence migration](docs/cadence_migration.md) | Model mapping and next authorized laboratory checks |
| [Demo and placement notes](docs/demo.md) | Two-minute reproduction, three pitch lengths and viva points |
| [References and provenance](docs/references.md) | Design sources, published model scope and AL08 identity |

The 216 circuit cases use the named LEVEL=1 simulator profile with ideal bias sources, ideal compensation passives and controlled CL loading. Campus Spectre, foundry process corners, physical implementation and silicon measurements require their own inputs.

Project account [DevenGaikwad](https://github.com/DevenGaikwad). [Project materials and dependency terms](NOTICE.md)
