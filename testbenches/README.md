# Measurement fixtures

The case generator in [scripts/spice.py](../scripts/spice.py) writes directly inspectable ngspice decks. Each analysis directory preserves its own expanded bench input, plain-text vectors, engine log and hash record.

| Fixture | Feedback and stimulus | Relevant outputs |
| --- | --- | --- |
| DC and series injection | OUT to INN through a zero-DC, unity-AC source. INP is AC quiet. | Bias, device currents, OUT, INN, X, probe current |
| Two-port return ratio | Independent ideal port clamps at the measured follower DC output voltage. Excite one clamp at a time. | Both complex port currents, measured matched bias |
| Differential or common AC | Independent INP and INN voltage sources replay the follower DC terminal voltages. | Complex OUT and X, actual stimulus voltages |
| Intact follower AC | OUT to INN through a DC-zero and AC-zero sensor. Drive INP. | Closed-loop bandwidth and peaking |
| Transient | Follower with separately solved low/high DC targets and an independently initialized PWL edge. | OUT, INP, X and supply current versus time |
