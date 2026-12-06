"""Run and qualify the portable two-stage OTA experiment."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
from dataclasses import asdict, replace
from datetime import datetime, timezone
from itertools import product
import json
from pathlib import Path
import re
import subprocess
import sys
import uuid

import numpy as np

from scripts.metrics import (
    complex_ratio, crossings, loop_metrics, operating_point, step_metrics, voltage_metrics,
)
from scripts.spice import (
    CORE, MODEL, PROFILE, ROOT, Case, Engine, SpiceError, calibration_deck, complex_col,
    dc_deck, digest, linear_deck, loop_deck, pz_deck, save_json, spice_model, startup_deck,
    transient_deck, y_deck,
)


def csv_rows(path, rows):
    columns = list(dict.fromkeys(key for row in rows for key in row))
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)


def vector_csv(path, frequency, **series):
    names, columns = ["frequency_hz"], [frequency]
    for name, values in series.items():
        names.extend([f"{name}_real", f"{name}_imag"])
        columns.extend([values.real, values.imag])
    np.savetxt(path, np.column_stack(columns), delimiter=",", header=",".join(names), comments="")


def case_key(value):
    return f"{value:g}".replace(".", "p").replace("-", "m")


def qualify(row):
    value = row.get("pm_deg")
    timing = row.get("settling_worst_s")
    return (row.get("simulation_status") == "pass" and row.get("op_valid") and
            value is not None and value >= PROFILE["phase_margin_floor_deg"] and
            row["fc_hz"] >= PROFILE["loop_crossing_floor_hz"] and
            timing is not None and timing <= PROFILE["settling_limit_s"] and
            row["core_power_w"] <= PROFILE["core_power_limit_w"] and
            abs(row["dc_tracking_error_v"]) <= PROFILE["dc_tracking_error_limit_v"])


def read_poles(log):
    found = re.findall(
        r"\b(pole|zero)\((\d+)\)\s*=\s*([-+0-9.eE]+)\s*,\s*([-+0-9.eE]+)", log
    )
    return [{"kind": label, "index": int(index), "real_rad_s": float(real), "imag_rad_s": float(imag)}
            for label, index, real, imag in found]


def evaluate(engine, root, case, depth, *, bad_feedback=False, coarse=False):
    work = root / case.case_id
    work.mkdir()
    model = spice_model(case)
    config = asdict(case)
    fingerprint = digest(json.dumps(config, sort_keys=True).encode() + model + CORE)
    report = {"case": config, "fingerprint": fingerprint, "phase_source": "Tian Y two-port",
              "evidence_tier": PROFILE["evidence_tier"]}
    row = {"case_id": case.case_id, "stage": case.stage, "family": case.family,
           "cc_pf": case.cc_pf, "rz_ohm": case.rz_ohm, "cl_pf": case.cl_pf,
           "vdd_v": case.vdd_v, "vcm_v": case.vcm_v, "temp_c": case.temp_c,
           "bias_mode": case.bias_mode, "bn_v": case.bn, "bp_v": case.bp,
           "n_vto_shift_v": case.n_vto_shift, "p_vto_shift_v": case.p_vto_shift,
           "sampling_ppd": case.points, "refined": case.refined,
           "simulation_status": "pass", "report": f"{case.case_id}/case.json"}

    def run(name, request):
        return engine.run(work / name, *request, model=model)

    try:
        sensed = run("series", loop_deck(case, swapped=bad_feedback))
        series = sensed["loop.dat"]
        op = operating_point(sensed["op.dat"])
        report["op"] = op
        row.update({key: op[key] for key in (
            "op_valid", "min_headroom_v", "dc_tracking_error_v", "core_power_w", "max_kcl_a"
        )})
        row["gm2_s"] = op["devices"]["M6"]["gm"]
        if bad_feedback:
            failed_sign = loop_metrics(series[:, 0], complex_ratio(-complex_col(series, 0), complex_col(series, 1)))
            report["series_loop"] = failed_sign
            row["fault_detected"] = not (op["op_valid"] and failed_sign["sign_valid"])
            if not row["fault_detected"]:
                raise SpiceError("Swapped input pins passed the operating-point and polarity guards.")
        else:
            dc_out = op["nodes_v"]["out"]
            sloop = complex_ratio(-complex_col(series, 0), complex_col(series, 1))
            sm = loop_metrics(series[:, 0], sloop)
            report["series_loop"] = sm
            row.update(series_pm_deg=sm["pm_deg"], series_fc_hz=sm["fc_hz"])
            if not op["op_valid"]:
                raise SpiceError("Operating point violates gain-stage bias, current or headroom validity.")
            y_left = run("out_drive", y_deck(case, dc_out, True))
            y_right = run("in_drive", y_deck(case, dc_out, False))
            fa, fb = y_left["ports.dat"], y_right["ports.dat"]
            if not np.array_equal(fa[:, 0], fb[:, 0]) or not np.array_equal(fa[:, 0], series[:, 0]):
                raise SpiceError("Matched probe vectors use different frequency grids.")
            y11, y21 = -complex_col(fa, 0), -complex_col(fa, 1)
            y12, y22 = -complex_col(fb, 0), -complex_col(fb, 1)
            tloop = complex_ratio(y12 + y21, y11 + y22)
            reconstructed = complex_ratio(y12 + y22, y11 + y21)
            mismatch = float(max(abs(reconstructed - sloop) / np.maximum(abs(sloop), 1e-9)))
            if mismatch > 5e-4:
                raise SpiceError(f"Two-port and measured series solutions disagree: {mismatch:.3g} relative.")
            tm = loop_metrics(fa[:, 0], tloop)
            report["two_port_loop"] = tm
            op_left, op_right = operating_point(y_left["op.dat"]), operating_point(y_right["op.dat"])
            diffs = [
                abs(point["nodes_v"][node] - op["nodes_v"][node])
                for point in (op_left, op_right) for node in ("inp", "inn", "out", "x", "xu.ref", "xu.tail")
            ]
            max_dc_diff = max(diffs)
            if max_dc_diff > 1e-5:
                raise SpiceError(f"DC mismatch at injection probes: {max_dc_diff:g} V.")
            row.update(pm_deg=tm["pm_deg"], fc_hz=tm["fc_hz"], gain_margin_db=tm["gain_margin_db"],
                       unity_crossings=len(tm["crossings"]), loop_status=tm["status"],
                       max_probe_dc_delta_v=max_dc_diff, series_reconstruction_relative_delta=mismatch)
            if tm["fc_hz"] is not None:
                idx = int(np.argmin(abs(fa[:, 0] - tm["fc_hz"])))
                row["input_loading_ratio_near_fc"] = float(abs(y22[idx] / y11[idx]))
            vector_csv(work / "loop.csv", series[:, 0], tian=tloop, series=sloop, y11=y11,
                       y12=y12, y21=y21, y22=y22)
            if depth in ("complete", "extended"):
                transfer = run("follower_ac", linear_deck(case, dc_out, "follower"))["transfer.dat"]
                follower = voltage_metrics(transfer[:, 0], complex_col(transfer, 0))
                report["follower_ac"] = follower
                row["closed_loop_bw_hz"] = follower["bw_hz"] if tm["pm_deg"] and tm["pm_deg"] > 0 else None
                row["closed_loop_peaking_db"] = follower["peaking_db"] if row["closed_loop_bw_hz"] else None
                direct = run("open_ac", linear_deck(case, dc_out, "open"))["transfer.dat"]
                diff = complex_col(direct, 1) - complex_col(direct, 2)
                gain = complex_ratio(complex_col(direct, 0), diff)
                om = voltage_metrics(direct[:, 0], gain)
                report["open_differential"] = om
                row["gain_db"] = om["gain_db"]
                row["open_f_u_hz"] = next((10 ** e["at"] for e in crossings(
                    np.log10(direct[:, 0]), 20 * np.log10(abs(gain)))
                    if e["direction"] == "down"), None)
                row["polarity_positive"] = bool(gain[0].real > 0 and complex_col(direct, 3)[0].real < 0)
                vector_csv(work / "transfer.csv", direct[:, 0], open_gain=gain,
                           follower_gain=complex_col(transfer, 0))
            if depth != "ac" and (depth != "grid" or (tm["pm_deg"] is not None and tm["pm_deg"] > 0)):
                step_sizes = (PROFILE["small_step_v"], PROFILE["large_step_v"]) if depth in (
                    "complete", "extended"
                ) else (PROFILE["small_step_v"],)
                report["steps"] = {}
                for step, direction in product(step_sizes, (1, -1)):
                    grade = "small" if step == PROFILE["small_step_v"] else "large"
                    sense = "rise" if direction > 0 else "fall"
                    name = f"{grade}_{sense}"
                    data = run(name, transient_deck(case, step, direction, coarse=coarse))
                    outcome = step_metrics(data["time.dat"], data["targets.dat"], direction)
                    report["steps"][name] = outcome
                    row.update({f"{name}_{key}": outcome[key] for key in (
                        "settling_s", "overshoot_pct", "tail_pkpk_v", "rate_v_s", "static_error_v"
                    )})
                small = [row[f"small_{sense}_settling_s"] for sense in ("rise", "fall")]
                row["settling_worst_s"] = max(small) if None not in small else None
            if depth == "extended":
                for label, dc_input in (("closed_pz", None), ("open_pz", dc_out)):
                    try:
                        log = run(label, pz_deck(case, dc_input))["simulation.log"]
                        roots = read_poles(log)
                        report[label] = {"roots": roots, "status": "pass" if roots else "unresolved"}
                        if label == "closed_pz":
                            row["closed_rhp_poles"] = sum(
                                root["real_rad_s"] > 0 for root in roots if root["kind"] == "pole"
                            ) if roots else None
                    except SpiceError as error:
                        report[label] = {"status": "fail", "reason": str(error)}
    except (SpiceError, ValueError) as error:
        row.update(simulation_status="fail", reason=str(error))
    row["qualification"] = "pass" if qualify(row) else "fail"
    report["summary"] = row
    save_json(work / "case.json", report)
    return row


def device_calibration(engine, workspace):
    data = engine.run(workspace / "A02_device_conventions", *calibration_deck())
    op, sweep = data["op.dat"], data["sweep.dat"]
    if len(sweep) != 5:
        raise SpiceError("Device finite-difference calibration needs five gate-bias points.")
    nm, pm, current = op[0, 1:]
    results = {"ngspice_gm_n_s": nm, "ngspice_gm_p_s": pm, "current_source_test_a": current}
    for name, sign, column in (("n", -1, 2), ("p", 1, 3)):
        for i in (1, 2):
            derivative = sign * (sweep[2+i, column]-sweep[2-i, column]) / (
                sweep[2+i, 1] - sweep[2-i, 1]
            )
            results[f"{name}_gm_step_{i}_s"] = derivative
            if abs(derivative / results[f"ngspice_gm_{name}_s"] - 1) > 1e-3:
                raise SpiceError("Reported gm disagrees with the finite-difference transistor fixture.")
    if not np.isclose(current, -0.001, atol=1e-10):
        raise SpiceError("Voltage-source current-sign calibration failed.")
    return results


def dc_range(engine, workspace, case):
    work = workspace / "A05_dc_tracking"
    res = engine.run(work, *dc_deck(case))
    tab = res["dc.dat"]
    limit = PROFILE["dc_tracking_error_limit_v"]
    points = [operating_point(row[None, :]) for row in tab]
    eligible = np.array([point["op_valid"] and abs(point["dc_tracking_error_v"]) <= limit for point in points])
    index = int(np.argmin(abs(tab[:, 1] - case.vcm_v)))
    group = np.split(np.flatnonzero(eligible), np.flatnonzero(np.diff(np.flatnonzero(eligible)) > 1) + 1)
    valid = next((indices for indices in group if index in indices), np.array([], dtype=int))
    if not len(valid):
        raise SpiceError("No usable contiguous follower interval at nominal bias.")
    lower, upper = int(valid[0]), int(valid[-1])
    summary = {
        "min_input_v": float(tab[lower, 1]), "max_input_v": float(tab[upper, 1]),
        "min_output_v": float(tab[lower, 3]), "max_output_v": float(tab[upper, 3]),
        "tolerance_v": limit, "grid_points": len(tab),
        "first_outside_low": points[max(lower-1, 0)], "first_outside_high": points[min(upper+1, len(tab)-1)],
    }
    csv_rows(work / "tracking.csv", [
        {"input_v": point["nodes_v"]["inp"], "output_v": point["nodes_v"]["out"],
         "error_v": point["dc_tracking_error_v"], "min_headroom_v": point["min_headroom_v"],
         "limiting_device": min(point["devices"], key=lambda k: point["devices"][k]["headroom_v"]),
         "qualified": bool(eligible[i])}
        for i, point in enumerate(points)
    ])
    return summary


def comparison_cases():
    return [
        Case(f"A07-{family}-{case_key(load)}pF", PROFILE["reference_cc_pf"], resistor, load)
        for family, resistor in (("A", 0), ("B", PROFILE["reference_rz_ohm"]))
        for load in PROFILE["core_loads_pf"]
    ]


def rank_candidates(rows):
    groups = {}
    for row in rows:
        groups.setdefault((row["cc_pf"], row["rz_ohm"]), []).append(row)
    output = []
    for (cc, rz), cases in sorted(groups.items()):
        every_timing = [r.get("settling_worst_s") for r in cases]
        every_pm = [r.get("pm_deg") for r in cases]
        every_fc = [r.get("fc_hz") for r in cases]
        output.append({
            "cc_pf": cc, "rz_ohm": rz, "family": "B" if rz else "A", "loads": len(cases),
            "qualified": len(cases) == len(PROFILE["core_loads_pf"]) and all(qualify(r) for r in cases),
            "worst_settling_s": max(every_timing) if None not in every_timing else None,
            "min_pm_deg": min(every_pm) if None not in every_pm else None,
            "min_fc_hz": min(every_fc) if None not in every_fc else None,
            "cases": ";".join(r["case_id"] for r in cases),
        })
    return output


def rank_key(row):
    return (round(row["worst_settling_s"] * 1e9), -row["min_fc_hz"], row["cc_pf"], row["rz_ohm"])


def case_matrix(engine, root, case_list, depth, jobs):
    with ThreadPoolExecutor(max_workers=jobs) as executor:
        results = list(executor.map(lambda case: evaluate(engine, root, case, depth), case_list))
    return results


def extra_checks(engine, root, selected, first_full):
    case = replace(selected, case_id="A17", cl_pf=2)
    dc_out = first_full["op"]["nodes_v"]["out"]
    work = root / "A17_intrinsic"
    devices = first_full["op"]["devices"]
    r1 = 1 / (devices["M2"]["gds"] + devices["M4"]["gds"])
    r2 = 1 / (devices["M6"]["gds"] + devices["M7"]["gds"])
    estimated_a0 = devices["M2"]["gm"] * r1 * devices["M6"]["gm"] * r2
    data = {}
    for name, mode, amp in (("ol_full", "open", 1), ("ol_low", "open", .01),
                            ("rout", "rout", 1), ("cmrr", "common", 1)):
        data[name] = engine.run(work / name, *linear_deck(case, dc_out, mode, amp))["transfer.dat"]
    responses = [complex_ratio(complex_col(data[name], 0), complex_col(data[name], 1)-complex_col(data[name], 2))
                 for name in ("ol_full", "ol_low")]
    normal = data["ol_full"]
    fix = int(np.argmin(abs(normal[:, 0] - 1e4)))
    cmrr = 20 * np.log10(abs(responses[0][fix] / complex_col(data["cmrr"], 0)[fix]))
    startup = engine.run(root / "A16_startup", *startup_deck(selected))["start.dat"]
    startup_checks = {
        "ramp_end_s": 1e-6, "test_step_s": 2e-6,
        "tracking_error_pre_step_v": float(np.interp(1.9e-6, startup[:, 0], startup[:, 3]-startup[:, 2])),
        "tracking_error_end_v": float(startup[-1, 3] - startup[-1, 2]),
    }
    return {
        "open_gain_at_first_frequency_db": 20 * np.log10(abs(responses[0][0])),
        "gain_product_db": 20 * np.log10(abs(estimated_a0)),
        "gain_amplitude_relative_delta": float(max(abs(responses[0] / responses[1] - 1))),
        "first_stage_r_est_ohm": r1, "output_r_est_ohm": r2,
        "output_r_injected_ohm_at_first_frequency": float(abs(complex_col(data["rout"], 0)[0])),
        "cmrr_db": float(cmrr), "cmrr_frequency_hz": float(normal[fix, 0]), "startup": startup_checks,
    }


def run_suite(args):
    output = args.out.resolve()
    output.mkdir(parents=True, exist_ok=False)
    engine = Engine(args.engine)
    git = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True)
    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid.uuid4().hex[:8]
    manifest = {
        "schema": 1, "run_id": run_id, "profile": PROFILE, "engine": engine.backend,
        "ngspice_version": engine.version, "python_version": sys.version.split()[0],
        "source_parent_commit": git.stdout.strip() or None,
        "source_sha256": {
            str(path.relative_to(ROOT)): digest(path.read_bytes())
            for root in ("design", "scripts", "requirements") for path in sorted((ROOT / root).glob("*"))
            if path.is_file() and path.suffix != ".pyc"
        },
        "suite": args.suite, "status": "running",
    }
    save_json(output / "manifest.json", manifest)
    summary = {}
    if args.suite == "smoke":
        nominal = comparison_cases()
        rows = case_matrix(engine, output, [nominal[4]], "complete", args.jobs)
    elif args.suite == "case":
        if args.cc is None or args.rz is None or args.load is None:
            raise SpiceError("The case suite needs --cc, --rz and --load.")
        if not (args.cc >= 0 and args.rz >= 0 and args.load > 0) or (args.cc == 0 and args.rz != 0):
            raise SpiceError("Use a positive load and a physical compensation branch.")
        case = Case("custom", args.cc, args.rz, args.load, vdd_v=args.vdd, vcm_v=args.vcm,
                    temp_c=args.temp, bias_mode=args.bias_mode)
        rows = [evaluate(engine, output, case, "extended")]
    else:
        summary["device_calibration"] = device_calibration(engine, output)
        baseline = comparison_cases()
        rows = case_matrix(engine, output, baseline, "extended", args.jobs)
        if any(row["simulation_status"] != "pass" for row in rows):
            csv_rows(output / "cases.csv", rows)
            raise SpiceError("A required baseline analysis failed. See cases.csv and the analysis logs.")
        summary["dc"] = dc_range(engine, output, baseline[4])
        fault = replace(baseline[4], case_id="A04-swapped-inputs", stage="fault")
        rows.append(evaluate(engine, output, fault, "ac", bad_feedback=True))
        print("Matched six-case comparison and DC checks complete.", flush=True)
        if args.suite == "full":
            grid = [Case(f"A12-C{case_key(cc)}-R{case_key(rz)}-L{case_key(load)}", cc, rz, load,
                         stage="grid") for cc, rz, load in product(PROFILE["cc_grid_pf"],
                         PROFILE["rz_grid_ohm"], PROFILE["core_loads_pf"])]
            grid_rows = case_matrix(engine, output, grid, "grid", args.jobs)
            rows += grid_rows
            candidates = rank_candidates(grid_rows)
            csv_rows(output / "candidates.csv", candidates)
            qualified = sorted((row for row in candidates if row["qualified"]), key=rank_key)
            if not qualified:
                csv_rows(output / "cases.csv", rows)
                raise SpiceError("No candidate met the frozen nominal criteria.")
            winner = qualified[0]
            summary["candidate"] = winner
            summary["qualified_candidates"] = len(qualified)
            summary["best_each_family"] = {family: next((x for x in qualified if x["family"] == family), None)
                                           for family in ("A", "B")}
            selected = Case("A13-select", winner["cc_pf"], winner["rz_ohm"], 2, stage="final",
                            refined=True)
            print(f'Grid complete. Winner Cc={selected.cc_pf:g} pF, Rz={selected.rz_ohm:g} ohm.', flush=True)
            final = [replace(selected, case_id=f"A13-final-{case_key(load)}pF", cl_pf=load)
                     for load in PROFILE["core_loads_pf"]]
            rows += case_matrix(engine, output, final, "extended", args.jobs)
            controls = [
                replace(selected, case_id=f"A13-cc-only-{case_key(load)}pF", cl_pf=load, rz_ohm=0,
                        stage="optimized-control") for load in PROFILE["core_loads_pf"]
            ]
            holds = [
                replace(selected, case_id=f"A13-holdback-{case_key(load)}pF", cl_pf=load, stage="holdback")
                for load in PROFILE["load_access_pf"]
            ]
            rows += case_matrix(engine, output, controls + holds, "complete", args.jobs)
            tolerances = [
                replace(selected, case_id=f"A13-tol-C{case_key(c)}-R{case_key(r)}", cl_pf=5,
                        cc_pf=selected.cc_pf*c, rz_ohm=selected.rz_ohm*r, stage="tolerance")
                for c, r in product((.9, 1, 1.1), (.95, 1, 1.05))
            ]
            sensitivity = [
                replace(selected, case_id=f"A15-V{case_key(v)}-T{case_key(t)}-L{case_key(l)}",
                        vdd_v=v, temp_c=t, cl_pf=l, refined=False, stage="supply-temperature")
                for v, t, l in product(PROFILE["sensitivity_vdd_v"], PROFILE["sensitivity_temp_c"],
                                       PROFILE["core_loads_pf"])
            ]
            rail_referenced = [
                replace(case, case_id=case.case_id.replace("A15-", "A15-rail-"),
                        bias_mode="vsg_referenced", stage="rail-bias-extension")
                for case in sensitivity
            ]
            threshold = [
                replace(selected, case_id=f"A15-model-N{case_key(n)}-P{case_key(p)}", cl_pf=5,
                        n_vto_shift=n, p_vto_shift=p, refined=False, stage="model-sensitivity")
                for n, p in product((-.02, 0, .02), repeat=2) if n or p
            ]
            rows += case_matrix(engine, output, tolerances + sensitivity + rail_referenced + threshold,
                                "grid", args.jobs)
            for family, trial in (("fixed", sensitivity), ("rail", rail_referenced)):
                eligible = [r for r in rows if r["stage"] == trial[0].stage and r.get("pm_deg") is not None]
                limiting = min(eligible, key=lambda r: r["pm_deg"])
                case = next(case for case in trial if case.case_id == limiting["case_id"])
                fine = replace(case, case_id=f"A15-{family}-limit-refined", stage="diagnostic", refined=True)
                rows.append(evaluate(engine, output, fine, "extended"))
            stress = [
                replace(baseline[0], case_id="A11-stress-fine", refined=True, stage="diagnostic"),
                replace(baseline[0], case_id="A11-stress-gear", refined=True, stage="diagnostic", integration="gear"),
                replace(selected, case_id="A23-coarse-5pF", cl_pf=5, sampling=4, refined=False, stage="diagnostic"),
                replace(selected, case_id="A23-base-5pF", cl_pf=5, refined=False, stage="diagnostic"),
                replace(selected, case_id="A11-no-added-comp-2pF", cc_pf=0, rz_ohm=0,
                        refined=True, stage="diagnostic"),
            ]
            for diagnostic in stress:
                rows.append(evaluate(engine, output, diagnostic, "extended", coarse=diagnostic.sampling == 4))
            summary["extra"] = extra_checks(engine, output, selected, json.loads(
                (output / "A13-final-2pF/case.json").read_text()
            ))
    csv_rows(output / "cases.csv", rows)
    summary["case_count"] = len(rows)
    summary["simulation_pass"] = sum(row["simulation_status"] == "pass" for row in rows)
    summary["qualification_pass"] = sum(row["qualification"] == "pass" for row in rows)
    summary["run_id"] = run_id
    save_json(output / "summary.json", summary)
    manifest.update(status="complete", cases_sha256=digest((output / "cases.csv").read_bytes()),
                    summary_sha256=digest((output / "summary.json").read_bytes()))
    save_json(output / "manifest.json", manifest)
    core = [row for row in rows if row["stage"] in ("comparison", "final", "fault")]
    if any(r["simulation_status"] != "pass" for r in core) or any(
        r["stage"] == "final" and not qualify(r) for r in core
    ):
        raise SpiceError("A core bench or refined finalist did not meet its acceptance check.")
    print(f'{run_id}: {summary["simulation_pass"]}/{len(rows)} case executions. {output}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("suite", choices=("smoke", "nominal", "full", "case"))
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--engine", choices=("auto", "cli", "shared"), default="auto")
    parser.add_argument("--jobs", type=int, default=4)
    parser.add_argument("--cc", type=float, help="Compensation capacitance in pF, zero for no branch.")
    parser.add_argument("--rz", type=float, help="Direct Miller at zero, otherwise series resistance in ohms.")
    parser.add_argument("--load", type=float, help="Output load in pF.")
    parser.add_argument("--vdd", type=float, default=PROFILE["vdd_v"])
    parser.add_argument("--vcm", type=float, default=PROFILE["vcm_v"])
    parser.add_argument("--temp", type=float, default=PROFILE["temp_c"])
    parser.add_argument("--bias-mode", choices=("fixed_voltages", "vsg_referenced"), default="fixed_voltages")
    args = parser.parse_args()
    if not 1 <= args.jobs <= 16:
        parser.error("--jobs must be between 1 and 16.")
    try:
        run_suite(args)
    except (OSError, SpiceError, ValueError) as error:
        print(f"OTA verification stopped: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
