# Circuit design

The OTA buffers a low-impedance, slowly varying command around 1.00 V at a 1.80 V supply. The small-signal command is a 10 mV centered step and the large-signal characterization is a 150 mV centered step. The nominal 1, 2 and 5 pF loads represent teaching sensor-interface cases. The nominal bench uses pure capacitive loading to isolate the effect of CL. An ideal source sets the input voltage.

## Device and port map

| Device | Type | D | G | S | B | W/L in µm | Function |
| --- | --- | --- | --- | --- | --- | --- | --- |
| M1 | NMOS | REF | INN | TAIL | VSS | 8/1 | Mirror reference-side input |
| M2 | NMOS | X | INP | TAIL | VSS | 8/1 | Single-ended output-side input |
| M3 | PMOS | REF | REF | VDD | VDD | 8/1 | Diode-connected mirror reference |
| M4 | PMOS | X | REF | VDD | VDD | 8/1 | Mirror output |
| M5 | NMOS | TAIL | BN | VSS | VSS | 8/1 | Tail current sink |
| M6 | NMOS | OUT | X | VSS | VSS | 4/1 | Inverting second stage |
| M7 | PMOS | OUT | BP | VDD | VDD | 12/1 | Active load and sourcing branch |

Canonical subcircuit order is `INP INN OUT VDD VSS BN BP X`. VSS is 0 V in the portable benches. An increase on INP steers current into M2 and lowers X. M6 then sinks less, raising OUT. The open-loop fixture confirmed those signs. OUT returns to INN for the voltage follower. Swapping the pins produced about 176.35° low-frequency loop phase and was caught by the sign guard even though a DC solution was available.

Nominal BN = 0.70 V and BP = 1.10 V. M5 carries 50.31 µA. M6 and M7 conduct 38.10 µA. X is 0.75559 V, TAIL is 0.30653 V, REF is 1.10139 V and the follower output is 0.99880 V at a 1.00 V command. The smallest modeled saturation headroom is M5 at 56.53 mV. The ground-referenced NMOS body effect is retained in the model. The peak per-node DC KCL residual in this case is about 2.51 pA. [Nominal operating point](../evidence/replay/A13-final-2pF/case.json)

## Two-node worksheet

Use `Y1 = G1 + sC1` and `Y2 = G2 + sC2`. C2 includes the explicit CL once. The compensation branch sees both X and OUT, with `Yc = sCc/(1+sRzCc)`. The first stage draws an incremental `gm,I·vd` from X when `vd = INP − INN` increases.

```text
(Y1 + Yc) Vx − Yc Vo          = −gm,I · vd
(gm,II − Yc) Vx + (Y2 + Yc) Vo = 0

D = Y1Y2 + Yc(Y1 + Y2 + gm,II)
A(s) = Vo/vd = gm,I (gm,II − Yc) / D
```

For direct Miller, the numerator zero is `+gm,II/Cc`. After multiplying by `1+sRzCc` the general zero is `1/[Cc(1/gm,II − Rz)]`. At `Rz=1/gm,II` the ideal two-node numerator has no finite zero. The complete transistor circuit adds other electrical nodes and parasitics.

With `Rz=0` the denominator coefficients are `G1G2`, `G1C2 + G2C1 + Cc(G1 + G2 + gm,II)`, and `C1C2 + Cc(C1 + C2)`. As `Cc→0` the result reduces to the uncoupled node product `Y1Y2`. With strong pole separation, `p1≈−1/(gm,II·R1·R2·Cc)`. For small C1 and sufficiently large gm,II, `p2≈−gm,II/C2`. The approximation `fu≈gm,I/(2πCc)` assumes a valid dominant-pole region around crossover.

The measured nominal `gm,II` of **249.36 µS** implies **4.010 kΩ** for the textbook zero-removal estimate. At 6 pF, the direct-Miller zero prediction is **+6.61 MHz** and the transistor-level extraction returns about **+6.61 MHz**. At 3 pF and 7.5 kΩ, the predicted low-frequency zero moves to **−15.20 MHz** and the extracted differential open-loop zero is about **−15.20 MHz**. Very high-frequency roots are retained in the raw model record. The experimentally selected resistor shifts the numerator farther than the zero-removal estimate to improve measured load-span behavior. [Pole-zero cases](../evidence/README.md)

The first-stage effective gm estimate of 285.46 µS gives a 15.14 MHz one-pole estimate at 3 pF. Measured unity-loop crossover depends on CL and ranged from 10.84 to 23.86 MHz at the required loads. The measured small-signal open-loop gain at 2 pF is 93.59 dB at 10 Hz, consistent with a 93.59 dB estimate using the summed adjacent gds values (R1 ≈ 1.005 MΩ and R2 ≈ 668 kΩ). Current injection at the output returned about 667.6 kΩ with feedback disabled.

The M7 current divided by CL gives a 7.62 V/µs output charging scale at 5 pF. A matched 150 mV closed-loop experiment returned +4.29 V/µs and −5.33 V/µs using the 20–80% output interval. Those rates include available differential drive, the internal Miller branch and the load.

## Cold-supply mechanism

With fixed BP = 1.10 V, decreasing VDD from 1.80 to 1.71 V reduces M7's `VSG` by 90 mV. At the cold stress point the measured M6 gm fell to 136.64 µS, and the approximate removal resistance consequently rose to 7.32 kΩ. The selected 7.5 kΩ is then close to removal and supplies less phase lead in the crossover region. The ideal rail-referenced experiment moves BP to 1.01 V at that supply, restoring 239.96 µS at the same stressed point. The fixed-bias baseline and rail-referenced experiment both refer to the same nominal device geometry and passive components.
