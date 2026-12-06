# Demo and viva

| Time | Action | Show |
| --- | --- | --- |
| 0:00–0:25 | Open the [schematic](../evidence/figures/transistor_schematic.png) | X feeds the common-source stage. OUT returns to INN. |
| 0:25–0:50 | Show the [2 pF traces](../evidence/figures/steps_2pf.png) | Valid DC and oscillation coexist for direct Miller. PZ finds two RHP poles. |
| 0:50–1:25 | Run the command below and open `custom/case.json` | 3 pF / 7.5 kΩ yields 70.90° and 84.71 ns at 5 pF. |
| 1:25–2:00 | Show the [bias comparison](../evidence/figures/supply_temperature.png) | The ideal rail-referenced bias restores gm and margin at cold low supply. |

```bash
python -m scripts.run_suite case --cc 3 --rz 7500 --load 5 --out runs/viva
```

## Placement pitch

**20 seconds.** I built a transistor-level CMOS OTA and tested capacitive-load stability. A return-ratio and transient comparison exposed direct-Miller instability. A compensator parameter search produced a configuration that meets the three required load points in ngspice.

**90 seconds.** The seven MOS devices and gate biases stayed fixed. With the same 6 pF capacitor, adding 4.1 kΩ took the 5 pF phase margin from −8.04° to 53.87°. A bilateral loop method cross-checked the original series probe, and the direct-Miller RHP poles agreed with observed oscillation. I compared 40 Cc/Rz settings over three loads. The selected 3 pF and 7.5 kΩ achieved 70.90° worst nominal margin and 84.71 ns worst 1% settling. A separate cold-supply experiment demonstrated how supply-referenced bias can restore margin.

**Five minutes.** Extend the two-minute path with the [candidate search](../evidence/figures/candidate_tradeoffs.png), the [frozen criteria](../requirements/profile.json), the [pole comparison](../evidence/figures/closed_loop_poles.png), and the synthetic late-band-exit regression. Conclude with the actual process-model and bias-generator tasks.

**CV draft.** Designed and verified a seven-transistor CMOS OTA in ngspice using bias-matched return-ratio, pole-zero and transient analysis. Evaluated 40 compensation pairs and achieved 70.90° minimum phase margin across the required nominal 1, 2 and 5 pF cases.

## Viva checkpoints

1. When INP rises, M2 steers more current and X falls. M6 then sinks less current and OUT rises. The swapped-pin fault fails the signed loop guard.
2. The direct Miller capacitor provides a feedforward path. Series Rz moves the ideal zero to infinity near `1/gm,II` and to the LHP for larger values.
3. The DC-zero series source preserves follower bias. The Y-port setup clamps both ports to that same DC value and excites one at a time.
4. PM is a linearized-loop measurement. The intact feedback step evaluates ringing, settling and slew under the actual load and step size.
5. Unity-loop crossover and closed-loop bandwidth use different gains and fixtures.
6. At 1.71 V and 0 °C, fixed BP reduces M6 gm to 136.64 µS at 5 pF and gives 31.17° PM. A rail-referenced ideal gate supply improves this case.
7. The current sign is calibrated with a 1 V/1 kΩ resistor. A physical bias network would add power.
8. A chosen PDK changes model parameters, passive geometry and parasitics. Reconfirm operating point, STB, transient and corners within that profile.
