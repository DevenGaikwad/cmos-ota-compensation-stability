# Virtuoso and Spectre migration

The verified work is educational ngspice schematic simulation. Campus release, approved process kit and export permissions are the prerequisites for institutional runs. Begin the mapping from the [canonical pin map](design.md).

| Educational part | Virtuoso mapping to resolve with the lab | Confirmation |
| --- | --- | --- |
| M1, M2, M5, M6 | Core NMOS four-terminal symbol | Rated supply, D/G/S/B, VSS body, W/L units and fingers |
| M3, M4, M7 | Core PMOS four-terminal symbol | Source/well at VDD, legal dimensions and matching geometry |
| Cc and Rz | Authorized process capacitor and resistor PCells | Geometry, DC value, terminals and extraction |
| VDD, BN, BP | Approved bench sources | Exact voltages, source current polarity |
| CL and feedback probe | CAP from OUT to VSS, iprobe in OUT → INN | Effective load and low-frequency STB sign |

1. Record Virtuoso and Spectre versions, compatible Linux station, technology library, PDK revision, device variants and model sections. Create an OTA library attached to that technology.
2. Verify one NMOS and one PMOS bias point with the exact device symbol and body mapping. Compare current and gm with a small bias sweep. Re-size for the foundry models and freeze shared settings before comparing compensation branches.
3. Build the core and symbol. Inspect the generated Spectre netlist for parameter units, bulk/well assignments and Rz insertion. Preserve the educational fixture for future regression.
4. Build follower operating point, differential AC, STB with the supported iprobe, and intact transient benches. Use ADE variables for load, Rz, Cc and supply. Review the installed STB sign convention and archive the genuine complex trace and crossings.
5. Verify nominal DC, the matched comparison, the selected design, and the legal supply-temperature-load matrix. Include the low-supply cold 5 pF case where the PDK permits it. Record the native profile and exact model corners.

## Physical review

Place M1/M2 and M3/M4 as matched pairs with common orientation and symmetric sensitive nets. Reserve substrate and well returns, keep X and the Rz–Cc tap short and away from aggressors, and plan capacitor/resistor area using legal PCells. Add the intended external CL in the bench.

DRC, LVS and PEX require the rule decks. Re-run the aligned schematic and extracted benches at nominal, 5 pF and one permitted limiting case. [Cadence STB discussion](https://community.cadence.com/cadence_technology_forums/f/custom-ic-design/16304/spectre-stability-analysis) · [SKY130 device model limits](https://skywater-pdk.readthedocs.io/en/main/rules/device-details.html)
