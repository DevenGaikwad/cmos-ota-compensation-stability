"""Build print-ready evidence figures from a completed simulation run."""
import argparse
import csv
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from scripts.diagrams import draw_architecture, draw_circuit


STYLE = [("0.40", "--"), ("0.52", "-."), ("0.07", "-")]


def real(row, key):
    value = row.get(key, "")
    return float(value) if value else None


def csv_data(path):
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def save(fig, output, file):
    fig.savefig(output / file, dpi=210, bbox_inches="tight", facecolor="white",
                metadata={"Title": file.removesuffix(".png")})
    plt.close(fig)


def tidy(axes):
    for ax in np.atleast_1d(axes).flat:
        ax.grid(True, alpha=.22)
        ax.spines[["right", "top"]].set_visible(False)


def load_wave(run, case, step="small_rise"):
    return np.loadtxt(run / case / step / "time.dat", skiprows=1)


def bode_plot(run, output, rows, load):
    nominal = f"{load}pF"
    case_ids = [f"A07-A-{nominal}", f"A07-B-{nominal}", f"A13-final-{nominal}"]
    labels = ["6 pF, direct Miller", "6 pF + 4.1 kΩ", "3 pF + 7.5 kΩ"]
    fig, ax = plt.subplots(2, 1, figsize=(8.2, 5.05), sharex=True, layout="constrained")
    for name, label, (color, style) in zip(case_ids, labels, STYLE):
        row = rows[name]
        values = np.loadtxt(run / name / "loop.csv", delimiter=",", skiprows=1)
        f = values[:, 0] / 1e6
        transfer = values[:, 1] + 1j * values[:, 2]
        phase = np.degrees(np.unwrap(np.angle(transfer)))
        gain = 20*np.log10(abs(transfer))
        fc = real(row, "fc_hz") / 1e6
        pm = real(row, "pm_deg")
        ax[0].semilogx(f, gain, style, color=color, lw=1.8, label=label)
        ax[1].semilogx(f, phase, style, color=color, lw=1.8)
        for a, yy in zip(ax, (0, pm-180)):
            a.plot(fc, yy, marker="o", color=color, ms=4)
            a.axvline(fc, color=color, ls=":", lw=.7)
    ax[0].legend(loc="upper right", frameon=False, ncol=1, fontsize=8.6)
    ax[0].axhline(0, ls=":", color="0.42", lw=.8)
    ax[1].axhline(-180, ls=":", color="0.42", lw=.8)
    ax[0].set(ylabel="Loop gain (dB)", xlim=(.08, 240))
    ax[1].set(ylabel="Unwrapped phase (°)", xlabel="Frequency (MHz)", ylim=(-226, 13))
    fig.suptitle(f"Return-ratio comparison at {load} pF", fontsize=13, x=.10, ha="left")
    tidy(ax)
    save(fig, output, f"bode_{load}pf.png")


def overlay_steps(run, output):
    ids = ["A07-A-2pF", "A07-B-2pF", "A13-final-2pF"]
    modes = ["6 pF, direct Miller", "6 pF + 4.1 kΩ", "3 pF + 7.5 kΩ"]
    fig, ax = plt.subplots(1, 2, figsize=(8.2, 3.35), layout="constrained")
    for i, (name, label) in enumerate(zip(ids, modes)):
        t = load_wave(run, name)
        time = (t[:, 0] - .2005e-6) * 1e9
        color, stroke = STYLE[i]
        ax[0].plot(time, t[:, 2], stroke, color=color, lw=1.05, label=label)
        if i:
            record = json.loads((run / name / "case.json").read_text())
            step = record["steps"]["small_rise"]
            err = (t[:, 2]-step["final_v"])/step["actual_step_v"]*100
            ax[1].plot(time, err, stroke, color=color, lw=1.6, label=label)
    ax[0].legend(fontsize=7.6, frameon=False)
    ax[0].set(xlim=(-30, 530), ylabel="Output (V)", xlabel="Time from input edge (ns)",
              title="Intact follower response")
    ax[1].axhspan(-1, 1, color="0.88", zorder=0, label="±1% settling band")
    ax[1].axhline(0, lw=.7, color="0.5")
    ax[1].set(xlim=(5, 210), ylim=(-70, 27), ylabel="Error (% of actual step)",
              xlabel="Time from input edge (ns)", title="Stable cases near final value")
    tidy(ax)
    save(fig, output, "steps_2pf.png")


def large_steps(run, output):
    fig, axes = plt.subplots(1, 2, figsize=(8.2, 3.0), sharey=True, layout="constrained")
    for ax, mode in zip(axes, ("rise", "fall")):
        rows = load_wave(run, "A13-final-5pF", f"large_{mode}")
        t = (rows[:, 0]-.2005e-6)*1e9
        ax.plot(t, rows[:, 1], color="0.55", ls="--", lw=1.3, label="INP")
        ax.plot(t, rows[:, 2], color="0.08", lw=1.5, label="OUT")
        ax.set(xlim=(-20, 260), ylim=(.90, 1.1), title=f"150 mV {mode}", xlabel="Time (ns)")
    axes[0].set_ylabel("Voltage (V)")
    axes[0].legend(frameon=False)
    tidy(axes)
    save(fig, output, "large_steps_5pf.png")


def loads_plot(output, rows):
    fig, ax = plt.subplots(figsize=(8.2, 3.45), layout="constrained")
    groups = [(lambda r: r["stage"] == "comparison" and r["family"] == "A", "6 pF, direct", "v"),
              (lambda r: r["stage"] == "comparison" and r["family"] == "B", "6 pF + 4.1 kΩ", "s"),
              (lambda r: r["stage"] in {"final", "holdback"}, "3 pF + 7.5 kΩ", "o")]
    for (test, label, marker), (color, style) in zip(groups, STYLE):
        points = sorted([r for r in rows.values() if test(r)], key=lambda r: real(r, "cl_pf"))
        ax.plot([real(r, "cl_pf") for r in points], [real(r, "pm_deg") for r in points],
                marker=marker, ls=style, color=color, lw=1.65, label=label)
    ax.axhline(60, color="0.30", ls=":", lw=.9, label="60° target")
    ax.axvspan(1, 5, color="0.93", zorder=0)
    ax.set(xlabel="Load capacitance (pF)", ylabel="Phase margin (°)", xlim=(0, 10.5))
    ax.legend(fontsize=8.2, frameon=False, ncol=2, loc="upper right")
    tidy(ax)
    save(fig, output, "phase_vs_load.png")


def candidate_plot(run, output, summary):
    candidates = csv_data(run / "candidates.csv")
    cc_values = sorted({real(r, "cc_pf") for r in candidates})
    rz_values = sorted({real(r, "rz_ohm")/1e3 for r in candidates})
    fig, ax = plt.subplots(1, 2, figsize=(8.3, 3.65), layout="constrained")
    field = np.full((len(cc_values), len(rz_values)), np.nan)
    complete = []
    for row in candidates:
        cc, rz = real(row, "cc_pf"), real(row, "rz_ohm")/1e3
        pm, ns = real(row, "min_pm_deg"), real(row, "worst_settling_s")
        if pm is not None:
            field[cc_values.index(cc), rz_values.index(rz)] = pm
            if ns is not None:
                complete.append((pm, ns*1e9))
    mesh = ax[0].imshow(field, cmap="Greys", vmin=-20, vmax=100, aspect="auto", origin="lower")
    ax[0].set(xticks=range(len(rz_values)), xticklabels=[f"{x:g}" for x in rz_values],
              yticks=range(len(cc_values)), yticklabels=cc_values, xlabel="Series resistance (kΩ)",
              ylabel="Miller capacitance (pF)", title="Minimum phase margin (°)")
    for (i, j), val in np.ndenumerate(field):
        if np.isfinite(val):
            ax[0].text(j, i, f"{val:.0f}", va="center", ha="center", fontsize=7.4,
                       color="white" if val > 65 else "black")
    fig.colorbar(mesh, ax=ax[0], shrink=.80)
    ax[1].scatter(*zip(*complete), color=".55", s=15, label="Finite settled candidate")
    pareto = [x for x in complete if not any(y[0] >= x[0] and y[1] <= x[1] and y != x for y in complete)]
    ax[1].plot(*zip(*sorted(pareto)), color=".25", lw=1.1, marker="s", ms=4, label="Observed Pareto frontier")
    pick = summary["candidate"]
    ax[1].scatter(pick["min_pm_deg"], pick["worst_settling_s"]*1e9,
                  marker="*", color=".05", s=98, label="Selected")
    ax[1].axvline(60, color=".4", ls=":", lw=.8)
    ax[1].set(xlabel="Minimum phase margin (°)", ylabel="Worst 1% settling (ns)",
              title="Stability and settling", ylim=(55, None))
    ax[1].legend(frameon=False, fontsize=7.0)
    tidy([ax[1]])
    save(fig, output, "candidate_tradeoffs.png")


def sensitivity_plot(output, rows):
    stages = {"supply-temperature": "Fixed BP", "rail-bias-extension": "Supply-referenced BP"}
    active = [stage for stage in stages if any(row["stage"] == stage for row in rows.values())]
    fig, axes = plt.subplots(1, len(active), squeeze=False, figsize=(8.1, 3.3), layout="constrained")
    for stage, ax in zip(active, axes[0]):
        items = [r for r in rows.values() if r["stage"] == stage and real(r, "cl_pf") == 5]
        volts = sorted({real(r, "vdd_v") for r in items})
        temps = sorted({real(r, "temp_c") for r in items})
        field = np.full((len(temps), len(volts)), np.nan)
        for item in items:
            field[temps.index(real(item, "temp_c")), volts.index(real(item, "vdd_v"))] = real(item, "pm_deg")
        mesh = ax.imshow(field, cmap="Greys", origin="lower", vmin=30, vmax=100, aspect="auto")
        for (i, j), value in np.ndenumerate(field):
            ax.text(j, i, f"{value:.1f}°" if np.isfinite(value) else "—", fontsize=10, ha="center",
                    va="center", color="white" if value >= 74 else "black")
        ax.set(title=f"{stages[stage]} at 5 pF", xlabel="Supply (V)", ylabel="Temperature (°C)",
               xticks=range(len(volts)), xticklabels=volts, yticks=range(len(temps)), yticklabels=temps)
    fig.colorbar(mesh, ax=list(axes[0]), shrink=.82, label="Phase margin (°)")
    save(fig, output, "supply_temperature.png")


def tracking_plot(run, output, summary):
    pts = np.genfromtxt(run / "A05_dc_tracking/tracking.csv", delimiter=",", names=True)
    bounds = [summary["dc"][name] for name in ("min_input_v", "max_input_v")]
    fig, ax = plt.subplots(2, 1, figsize=(8.2, 4.0), sharex=True, layout="constrained")
    for axis, key, ylab in zip(ax, ("error_v", "min_headroom_v"), ("Output error (mV)", "Min. headroom (mV)")):
        axis.axvspan(*bounds, color=".91", label="Contiguous qualified range")
        axis.plot(pts["input_v"], pts[key]*1e3, color="0.13", lw=1.4)
        axis.axhline(0, color=".4", ls=":", lw=.8)
        axis.set(ylabel=ylab)
    ax[0].axhline(2, color=".5", ls="--", lw=.7)
    ax[0].axhline(-2, color=".5", ls="--", lw=.7)
    ax[0].set(ylim=(-20, 6))
    ax[0].legend(frameon=False, loc="lower right", fontsize=8)
    ax[1].set(xlabel="Follower input command (V)")
    tidy(ax)
    save(fig, output, "dc_tracking.png")


def pole_plot(run, output):
    fig, ax = plt.subplots(figsize=(8.1, 3.5), layout="constrained")
    for name, symbol, label in [
        ("A07-A-2pF", "x", "6 pF, direct Miller"),
        ("A07-B-2pF", "s", "6 pF + 4.1 kΩ"),
        ("A13-final-2pF", "o", "3 pF + 7.5 kΩ"),
    ]:
        data = json.loads((run / name / "case.json").read_text())["closed_pz"]
        roots = [x for x in data["roots"] if x["kind"] == "pole" and abs(x["real_rad_s"]) < 3e8]
        ax.scatter([x["real_rad_s"]/(2*np.pi*1e6) for x in roots],
                   [x["imag_rad_s"]/(2*np.pi*1e6) for x in roots],
                   marker=symbol, color=".13", s=45, label=label)
    ax.axvline(0, color=".4", ls=":", lw=.9)
    ax.axhline(0, color=".4", ls=":", lw=.9)
    ax.set(xlabel="Real part of pole / 2π (MHz)", ylabel="Imaginary part / 2π (MHz)",
           xlim=(-34, 6), ylim=(-15, 15), title="Dominant closed-loop pole locations at 2 pF")
    ax.legend(frameon=False, fontsize=8.2, loc="upper left")
    tidy(ax)
    save(fig, output, "closed_loop_poles.png")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    run, output = args.run, args.out
    output.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update({"font.size": 9, "axes.titlesize": 10.5, "font.family": "DejaVu Sans"})
    rows = {row["case_id"]: row for row in csv_data(run / "cases.csv")}
    summary = json.loads((run / "summary.json").read_text())
    draw_architecture(output / "architecture.png")
    draw_circuit(output / "transistor_schematic.png")
    for load in (2, 5):
        bode_plot(run, output, rows, load)
    overlay_steps(run, output)
    large_steps(run, output)
    loads_plot(output, rows)
    candidate_plot(run, output, summary)
    sensitivity_plot(output, rows)
    tracking_plot(run, output, summary)
    pole_plot(run, output)


if __name__ == "__main__":
    main()
