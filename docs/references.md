# Sources and model provenance

| Source | Checked location | Project use |
| --- | --- | --- |
| P. E. Allen, Design of Two-Stage Op Amps, Lecture 23, 2016 | pp. 23-13 onward and nulling resistor discussion | Pole splitting, compensation zero and design estimates |
| M. Tian, V. Visvanathan, J. Hantgan, K. Kundert, Striving for Small-Signal Stability, 2001 | IEEE Circuits and Devices Magazine 17(1), 31–41, Eq. 30 | Bilateral feedback-port return ratio |
| ngspice shared API and user manual | Shared API, AC, transient and PZ sections | Callback, deck execution and analysis syntax |
| AL08 lab distribution v2 | AL08 loop and step decks, model card and archived results | Teaching model and matched conditions |
| Cadence and SkyWater documentation | Spectre STB discussion and device model limits | Migration scope |

The AL08 distribution was inspected privately. The nominal model uses |VTO| = 0.45 V, n/p transconductance factors 200/100 µA/V², body effect 0.4 V½ and channel-length modulation 0.02 V⁻¹. Device capacitance inputs are explicit in [the educational model](../design/level1.lib). Its SHA-256 and engine release are in the [run manifest](../evidence/manifest.json).

- [Allen lecture](https://aicdesign.org/wp-content/uploads/2018/08/lecture23-160311.pdf)
- [Tian et al., author-hosted paper](https://kenkundert.com/docs/cd2001-01.pdf)
- [ngspice manual](https://ngspice.sourceforge.io/docs.html) and [shared library interface](https://ngspice.sourceforge.io/shared.html)
- [Cadence platform support](https://www.cadence.com/en_US/home/support/platform-support.html) and [Spectre stability analysis discussion](https://community.cadence.com/cadence_technology_forums/f/custom-ic-design/16304/spectre-stability-analysis)
- [SkyWater open-PDK status](https://skywater-pdk.readthedocs.io/en/main/status.html) and [device details](https://skywater-pdk.readthedocs.io/en/main/rules/device-details.html)
