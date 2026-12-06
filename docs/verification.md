# Verification method and result interpretation

## Reproduce the matched baseline

Run `python -m scripts.run_suite nominal --out runs/nominal` from the checkout. It runs a primitive device calibration, six fixed-compensation load cases, the DC range sweep and the swapped-input diagnostic. The six historical series-probe margins matched the prompt's rounded AL08 values within 0.006°. The generalized method changed phase margin by at most 0.278° in those six cases. The complete `full` command is in the [README](../README.md).

## Readouts are independent

- **Open differential gain.** The inputs replay the follower DC voltages. Drive INP and INN with opposite half-amplitudes and divide by the complex differential excitation. Positive output response and negative X response establish input polarity. The same normalized result at unity and 0.01 scaling verifies linear readout.
- **Loop ratio.** For the AL08 series estimate, `T ≈ −V(OUT)/V(INN)`. The verification method measures a two-port Y matrix at OUT and INN with identical DC clamp voltages and a quiet non-inverting input. With both currents positive into the network, `T=(Y12+Y21)/(Y11+Y22)`. It also reconstructs the physical series-probe transfer as `(Y12+Y22)/(Y11+Y21)`. The measured maximum probe DC replay deviation was 0.67 µV. The maximum relative disagreement between measured and reconstructed series ratios was about 1.13×10⁻⁵.
- **Margin.** Sweep 10 Hz to 2 GHz at 80 or 320 points per decade. Detect every unity crossing with direction, interpolate magnitude against log frequency and evaluate continuous phase at the crossing. One descending crossing with the expected sign yields `180° + phase`. Gain margin uses a finite relevant odd-180° crossing. High-frequency roots and margins describe this model. The exact signed vectors and crossings are saved.
- **Intact follower bandwidth.** Measure with feedback closed and excitation at INP. The bandwidth is 3.0103 dB below the low-frequency closed-loop gain. Stability-negative cases keep their diagnostic curves and leave bandwidth qualification blank.
- **Poles and zeros.** Use native ngspice PZ with a resistively grounded auxiliary voltage port coupled to the DC-biased inputs by ideal controlled sources. Clamping the PZ excitation node directly caused a reproducible initial error. The controlled-source port leaves the intended linear drive independent of the bias sources. Count RHP closed-loop poles and compare the sign with the transient.
- **Settling.** Each rising or falling trace starts with its own DC state. Solve both endpoint targets separately. Timing starts at the center of the 1 ns input edge. Report the entry that remains within ±1% of the actual DC output step until the end of the approximately 2 µs observation. Require at least 100 ns in band. Keep simulated steady error separate, and report sustained ringing without a fabricated time. Large-step transition rates use the 20–80% output interval.
- **Power.** Negative current into the voltage source's positive terminal indicates supply delivery. Verify with a 1 V–1 kΩ calibration. Sum `−Vs·Is` over VDD, BN and BP. The ideal external gate biases draw zero quiescent current in this model. Power for a physical generator is outside this boundary.

## Acceptance and experiments

Provisional nominal criteria across 1, 2 and 5 pF are valid device bias, a 2 mV DC tracking allowance, PM ≥60°, one valid crossover ≥4 MHz, worst-direction 10 mV settling ≤750 ns, and quiescent core power ≤250 µW. The 2 mV DC tracking allowance follows the initial 1.20 mV observed static offset. Voltage, temperature and passive perturbations reuse the acceptance rules as an engineering stress test.

The 5×8 grid covers Cc = 3, 4.5, 6, 7.5 and 9 pF, and Rz = 0, 2, 3, 4.1, 5, 6.1, 7.5 and 9 kΩ at all three loads. Eighteen of 40 pairs qualified, all with a series resistor. Ranking minimizes the worst small-step settling to 1 ns granularity, then favors the higher minimum crossover, smaller Cc and smaller Rz. A separate refined validation reruns the winner, a direct-Miller control at its Cc, and five loads excluded from tuning.

The formal nominal result meets all 3 points. At 8 pF and 10 pF the fixed-bias nominal result remains settling in the observed window, with margins 58.96° and 53.74°. The 0.5, 3.5 and 6 pF validation points pass the same numerical gates. These are sampled points. [Load data](../evidence/cases.csv)

The 5 pF joint ±10% Cc / ±5% Rz grid qualified 9/9 cases, with 65.15° minimum margin. All 8 combined ±20 mV threshold perturbations qualified, with 65.92° minimum. The two 3×3×3 supply-temperature-load studies use the same seven devices and fixed compensation. Fixed BP qualified 20/27. Ideal rail-referenced BP qualified 27/27. Level-1 temperature and threshold variation describes educational sensitivity.

## Diagnostics and independent checks

The 6 pF direct-Miller cases had a RHP pole pair at every core load. At 1 pF the stress case sustained about 0.763 V peak-to-peak output over the final 250 ns under both trapezoidal and Gear integration. The 3 pF direct-Miller control also failed the nominal PM criterion at all three loads. These negative results keep the speed/stability interpretation causal.

The deliberately coarse 4-point/decade and 8 ns transient setup at selected 5 pF shows 13.26 MHz closed-loop bandwidth versus 13.81 MHz on the refined grid. The 80-to-320-point/decade comparison changes phase margin by about 0.0013° and settling by 0.009 ns. Finer integration also confirms the cold-supply minima. [Numerical diagnostics](../evidence/cases.csv)

The fixed-bias 2 mV follower tracking interval is 0.932–1.320 V at nominal conditions, with outputs 0.9308–1.3188 V. The sweep jointly explores INP common mode and OUT compliance. The ramped-supply startup bench separately co-ramps external bias voltages over 1 µs and commands a 10 mV step at 2 µs. Its settled error is approximately −1.20 mV. The optional 10.01 kHz CMRR result is 92.93 dB in the two-input open AC fixture. [Measurement summary](../evidence/summary.json)
