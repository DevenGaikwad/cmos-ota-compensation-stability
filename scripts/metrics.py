"""Frequency, operating-point and sustained time-domain metrics in SI units."""
import math

import numpy as np

from scripts.spice import OP_DEVICE_NAMES, OP_NODE_NAMES, OP_SOURCES, PROFILE, SpiceError


DEVICE_TERMINALS = (
    ("xu.ref", "inn", "xu.tail", "0"), ("x", "inp", "xu.tail", "0"),
    ("xu.ref", "xu.ref", "vdd", "vdd"), ("x", "xu.ref", "vdd", "vdd"),
    ("xu.tail", "bn", "0", "0"), ("out", "x", "0", "0"), ("out", "bp", "vdd", "vdd"),
)


def valid_axis(values, *, positive=False):
    axis = np.asarray(values)
    if axis.ndim != 1 or len(axis) < 2 or not np.all(np.isfinite(axis)):
        raise SpiceError("Analysis axis must be a finite vector with at least two samples.")
    if (positive and axis[0] <= 0) or not np.all(np.diff(axis) > 0):
        raise SpiceError("Analysis axis must be strictly increasing and in range.")
    return axis


def complex_ratio(numerator, denominator):
    if np.any(~np.isfinite(numerator)) or np.any(~np.isfinite(denominator)):
        raise SpiceError("Complex vectors must be finite.")
    if np.any(np.abs(denominator) < 1e-20):
        raise SpiceError("Complex transfer denominator is zero or below numerical resolution.")
    return numerator / denominator


def crossings(axis, signal, target=0.0, other=None):
    """Find strict crossings, including sampled equalities, and report tangencies."""
    x = valid_axis(axis)
    signal = np.asarray(signal)
    if signal.shape != x.shape or not np.all(np.isfinite(signal)):
        raise SpiceError("Crossing data must have one finite value per axis sample.")
    if other is not None and (np.shape(other) != x.shape or not np.all(np.isfinite(other))):
        raise SpiceError("The interpolated series is invalid.")
    error = signal - target
    nz = np.nonzero(error)[0]
    output = []
    for a, b in zip(nz[:-1], nz[1:]):
        if np.sign(error[a]) == np.sign(error[b]):
            if b > a + 1:
                output.append({"at": float(x[a+1]), "direction": "touch", "bracket": [int(a), int(b)]})
            continue
        weight = float(-error[a] / (error[b] - error[a]))
        if b > a + 1:
            a_endpoint, b_endpoint = a + 1, b - 1
            crossing = float((x[a_endpoint] + x[b_endpoint]) / 2)
        else:
            crossing = float(x[a] + weight * (x[b] - x[a]))
        item = {"at": crossing, "direction": "down" if error[a] > 0 else "up",
                "bracket": [int(a), int(b)]}
        if other is not None:
            item["other"] = float(np.interp(crossing, x, other))
        output.append(item)
    return output


def bode(frequency, transfer):
    frequency = valid_axis(frequency, positive=True)
    if len(transfer) != len(frequency) or not np.all(np.isfinite(transfer)):
        raise SpiceError("Missing, incomplete or nonfinite AC transfer.")
    magnitude = 20 * np.log10(np.maximum(np.abs(transfer), 1e-290))
    phase = np.degrees(np.unwrap(np.angle(transfer)))
    return np.log10(frequency), magnitude, phase


def loop_metrics(frequency, transfer):
    logf, magnitude, phase = bode(frequency, transfer)
    entries = crossings(logf, magnitude, other=phase)
    strict = [e for e in entries if e["direction"] != "touch"]
    for entry in entries:
        entry["hz"] = float(10 ** entry.pop("at"))
        if "other" in entry:
            entry["phase_deg"] = entry.pop("other")
    good_sign = abs(phase[0]) < 45 and magnitude[0] > 0
    single = len(strict) == 1 and len(entries) == 1 and strict[0]["direction"] == "down"
    if good_sign and single:
        crossing = strict[0]
        pm = float(180 + crossing["phase_deg"])
        fc = crossing["hz"]
        bracket = crossing["bracket"]
    else:
        pm, fc, bracket = None, None, None
    gm_entries = []
    for k in range(math.floor((min(phase) + 180) / 360), math.ceil((max(phase) + 180) / 360) + 1):
        for entry in crossings(logf, phase, target=-180 + 360 * k, other=magnitude):
            if entry["direction"] != "touch":
                gm_entries.append({"hz": float(10 ** entry["at"]), "db": -entry["other"],
                                   "direction": entry["direction"]})
    # One envelope boundary can contain multiple crossings. Keep all margin observations.
    return {"pm_deg": pm, "fc_hz": fc, "bracket": bracket, "crossings": entries,
            "gain_margin_db": min((entry["db"] for entry in gm_entries), default=None),
            "phase_crossings": gm_entries, "dc_db": float(magnitude[0]),
            "dc_phase_deg": float(phase[0]), "sign_valid": bool(good_sign),
            "status": "resolved" if pm is not None else ("ambiguous" if entries else "unobserved")}


def voltage_metrics(frequency, transfer):
    logf, gain, phase = bode(frequency, transfer)
    criterion = gain[0] - 10 * np.log10(2)
    down = [e for e in crossings(logf, gain, criterion) if e["direction"] == "down"]
    return {"gain_db": float(gain[0]), "gain_phase_deg": float(phase[0]),
            "bw_hz": float(10 ** down[0]["at"]) if down else None,
            "peaking_db": float(max(gain) - gain[0]),
            "peak_hz": float(frequency[np.argmax(gain)])}


def operating_point(values):
    if values.shape[0] != 1:
        raise SpiceError("Expected exactly one operating-point row.")
    row = values[0, 1:]
    nodes = dict(zip(OP_NODE_NAMES, map(float, row[:len(OP_NODE_NAMES)])))
    nodes["0"] = 0.0
    offset = len(OP_NODE_NAMES)
    currents = dict(zip(OP_SOURCES, map(float, row[offset:offset + len(OP_SOURCES)])))
    offset += len(OP_SOURCES)
    devices = {}
    for index, terminal_names in enumerate(DEVICE_TERMINALS, 1):
        parameters = dict(zip(OP_DEVICE_NAMES, map(float, row[offset:offset + len(OP_DEVICE_NAMES)])))
        offset += len(OP_DEVICE_NAMES)
        vd, vg, vs, vb = [nodes[name] for name in terminal_names]
        sign = -1 if index in (3, 4, 7) else 1
        headroom = sign * (vd - vs) - abs(parameters["vdsat"])
        devices[f"M{index}"] = {
            **parameters, "type": "PMOS" if sign < 0 else "NMOS",
            "drain_current_into_d_a": sign * parameters["id"],
            "vd_v": vd, "vg_v": vg, "vs_v": vs, "vb_v": vb,
            "drive_v": sign * (vg - vs), "headroom_v": headroom,
            "gm_over_id_per_v": parameters["gm"] / abs(parameters["id"]) if parameters["id"] else None,
        }
    a, b, c, d, e, f, g = [devices[f"M{i}"]["drain_current_into_d_a"] for i in range(1, 8)]
    kcl = {"tail": -a - b + e, "ref": a + c, "x": b + d, "out": f + g,
           "vdd": currents["vsupply"] - c - d - g}
    power = -sum(nodes[voltage] * currents[source] for voltage, source in
                 zip(("vdd", "bn", "bp"), OP_SOURCES))
    min_headroom = min(device["headroom_v"] for device in devices.values())
    error = nodes["out"] - nodes["inp"]
    kcl_limit = max(10e-9, abs(e) * 2e-4)
    valid = (
        min_headroom > 0 and abs(error) <= 0.025 and max(map(abs, kcl.values())) <= kcl_limit
        and all(device["gm"] > 0 for device in devices.values()) and power > 0
    )
    return {"nodes_v": nodes, "source_currents_a": currents, "devices": devices,
            "kcl_a": kcl, "kcl_limit_a": kcl_limit,
            "max_kcl_a": max(map(abs, kcl.values())), "core_power_w": power,
            "dc_tracking_error_v": error, "min_headroom_v": min_headroom,
            "op_valid": valid}


def step_metrics(table, targets, direction, edge_time=0.2005e-6):
    t = valid_axis(table[:, 0])
    out = table[:, 2]
    if len(targets) != 2 or not 0 < edge_time < t[-1] or len(t) < 30:
        raise SpiceError("Incomplete transient or DC reference.")
    initial, final = targets[:, 2] if direction > 0 else targets[::-1, 2]
    command_end = targets[-1 if direction > 0 else 0, 1]
    delta = float(final - initial)
    measured_input_step = float(table[-1, 1] - table[0, 1])
    expected_input_step = float(targets[1, 1] - targets[0, 1])
    if (delta * direction <= 0 or abs(delta) < 1e-7 or
            not np.isclose(measured_input_step, direction * expected_input_step, rtol=1e-6) or
            abs(out[0] - initial) > max(1e-6, 0.01 * abs(delta))):
        raise SpiceError("The time trace disagrees with its independently solved DC references.")
    normalized = (out - initial) / delta
    active = np.flatnonzero(t >= edge_time)
    outside = active[np.abs(out[active] - final) > abs(delta) * PROFILE["settling_fraction"]]
    last_outside = int(outside[-1]) if len(outside) else int(active[0]) - 1
    minimum_hold = 0.1e-6
    settled = last_outside < len(t)-1 and (t[-1] - t[last_outside+1]) >= minimum_hold
    if settled:
        after = last_outside + 1
        if after > 0:
            band_error = np.abs(out[[last_outside, after]] - final) - abs(delta) * PROFILE["settling_fraction"]
            width = float(band_error[0] - band_error[1])
            weight = float(band_error[0] / width) if width > 0 else 1.0
            event = t[last_outside] + weight * (t[after] - t[last_outside])
        else:
            event = edge_time
        settling = float(max(0, event - edge_time))
    else:
        settling = None
    transitions = {}
    for level in (0.1, 0.2, 0.8, 0.9):
        passages = [item for item in crossings(t[active[0]-1:], normalized[active[0]-1:], level)
                    if item["direction"] == "up"]
        transitions[level] = next((item["at"] for item in passages), None)
    left, right = transitions[0.2], transitions[0.8]
    rate = 0.6 * delta / (right - left) if left is not None and right is not None and right > left else None
    start_10, end_90 = transitions[0.1], transitions[0.9]
    rise_fall = end_90 - start_10 if start_10 is not None and end_90 is not None and end_90 > start_10 else None
    window = out[t > t[-1] - 0.25e-6]
    return {
        "edge_s": edge_time, "initial_v": float(initial), "final_v": float(final),
        "actual_step_v": delta, "static_error_v": float(final - command_end),
        "tolerance_v": abs(delta) * PROFILE["settling_fraction"], "settling_s": settling,
        "settling_status": "settled" if settled else "unobserved",
        "overshoot_pct": float(100 * max(0, np.max(normalized[active])-1)),
        "rate_v_s": float(rate) if rate is not None and settled else None,
        "edge_10_90_s": float(rise_fall) if rise_fall is not None and settled else None,
        "tail_pkpk_v": float(np.ptp(window)), "observation_s": float(t[-1] - edge_time),
    }
