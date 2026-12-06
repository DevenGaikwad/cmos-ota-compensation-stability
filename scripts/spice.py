"""Generate auditable decks with common controls and execute them in isolation."""
from dataclasses import dataclass
from pathlib import Path
import hashlib
import json
import re
import shutil
import subprocess
import sys
import time

import numpy as np


ROOT = Path(__file__).resolve().parents[1]
PROFILE = json.loads((ROOT / "requirements/profile.json").read_text())
MODEL = (ROOT / "design/level1.lib").read_bytes()
CORE = (ROOT / "design/ota_core.cir").read_bytes()
LEVEL1 = "edu_level1_al08"
BAD_LOG = re.compile(
    r"error:|fatal:|timestep too small|simulation\(s\) aborted|"
    r"doAnalyses:|can't open|no such vector|no simulations run",
    flags=re.IGNORECASE,
)
OP_NODE_NAMES = ("inp", "inn", "out", "x", "xu.ref", "xu.tail", "vdd", "bn", "bp")
OP_DEVICE_NAMES = ("id", "gm", "gds", "gmbs", "von", "vdsat")
OP_SOURCES = ("vsupply", "vbn", "vbp")
PREAMBLE = ["set noaskquit", "set numdgt=16", "set wr_singlescale", "set wr_vecnames"]


def digest(data):
    return hashlib.sha256(data).hexdigest()


def save_json(path, value):
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    tmp.replace(path)


@dataclass(frozen=True)
class Case:
    case_id: str
    cc_pf: float
    rz_ohm: float
    cl_pf: float
    vdd_v: float = PROFILE["vdd_v"]
    vcm_v: float = PROFILE["vcm_v"]
    temp_c: float = PROFILE["temp_c"]
    refined: bool = False
    n_vto_shift: float = 0.0
    p_vto_shift: float = 0.0
    stage: str = "comparison"
    integration: str = "trap"
    sampling: int | None = None
    bias_mode: str = "fixed_voltages"

    @property
    def bn(self):
        return PROFILE["bn_v"]

    @property
    def bp(self):
        if self.bias_mode == "vsg_referenced":
            return self.vdd_v - (PROFILE["vdd_v"] - PROFILE["bp_v"])
        return PROFILE["bp_v"]

    @property
    def family(self):
        return "A" if self.rz_ohm == 0 else "B"

    @property
    def reltol(self):
        return 1e-6 if self.refined else 1e-4

    @property
    def points(self):
        return self.sampling or (
            PROFILE["refined_points_per_decade"] if self.refined else PROFILE["points_per_decade"]
        )


class SpiceError(RuntimeError):
    pass


class Engine:
    def __init__(self, requested="auto"):
        binary = shutil.which("ngspice") if requested != "shared" else None
        if requested == "cli" and binary is None:
            raise SpiceError("The requested ngspice executable is missing.")
        self.backend = "cli" if binary else "shared"
        self.launcher = [binary] if binary else [sys.executable, str(ROOT / "scripts/shared_ngspice.py")]
        probe = self.launcher + (["--version"] if binary else ["version"])
        check = subprocess.run(probe, capture_output=True, text=True, timeout=15, check=False)
        version = re.search(r"ngspice[- ]([0-9]+(?:\.[0-9]+)*)", check.stdout + check.stderr, re.I)
        if check.returncode or version is None:
            raise SpiceError(f"Unable to start ngspice ({self.backend}): {check.stderr or check.stdout}")
        self.version = version.group(1)

    def run(self, work, deck, requests, model=MODEL):
        work.mkdir(parents=True, exist_ok=False)
        (work / "level1.lib").write_bytes(model)
        (work / "ota_core.cir").write_bytes(CORE)
        (work / "deck.cir").write_text(deck, encoding="ascii")
        arguments = ["-b", "deck.cir"] if self.backend == "cli" else ["source", "deck.cir"]
        start = time.monotonic()
        try:
            check = subprocess.run(
                self.launcher + arguments, cwd=work, capture_output=True, text=True,
                encoding="utf-8", errors="replace", timeout=40, check=False,
            )
        except subprocess.TimeoutExpired as error:
            partial = (error.stdout or b"") + (error.stderr or b"")
            (work / "simulation.log").write_bytes(partial)
            raise SpiceError(f"{work.name}: ngspice time limit") from error
        log = check.stdout + "\n" + check.stderr
        (work / "simulation.log").write_text(log, encoding="utf-8")
        results = {}
        reason = ""
        bad_line = next((line.strip() for line in log.splitlines() if BAD_LOG.search(line)), None)
        try:
            if check.returncode or bad_line:
                raise SpiceError(f"{work.name}: ngspice {check.returncode}, {bad_line or 'see log'}")
            for name, spec in requests.items():
                data = work / name
                if spec == "log":
                    results[name] = log
                    continue
                if not data.is_file() or data.stat().st_size == 0:
                    raise SpiceError(f"{work.name}: missing vector table {name}")
                array = np.loadtxt(data, skiprows=1, ndmin=2)
                if array.shape[1] != spec or not np.all(np.isfinite(array)):
                    raise SpiceError(f"{work.name}: invalid columns or nonfinite values for {name}")
                results[name] = array
        except (SpiceError, ValueError) as error:
            reason = str(error)
            raise
        finally:
            save_json(work / "analysis.json", {
                "backend": self.backend,
                "version": self.version,
                "invocation": (["ngspice"] if self.backend == "cli" else ["shared_ngspice.py"]) + arguments,
                "elapsed_s": round(time.monotonic() - start, 6),
                "status": "fail" if reason else "pass",
                "reason": reason,
                "source_sha256": digest(deck.encode("ascii")),
                "model_sha256": digest(model),
                "artifacts": {p.name: digest(p.read_bytes()) for p in work.iterdir() if p.is_file()},
            })
        return results


def spice_model(case):
    text = MODEL.decode("ascii")
    text = text.replace("VTO=0.45", f"VTO={0.45 + case.n_vto_shift:.8g}")
    text = text.replace("VTO=-0.45", f"VTO={-0.45 + case.p_vto_shift:.8g}")
    return MODEL if not (case.n_vto_shift or case.p_vto_shift) else text.encode("ascii")


def op_vectors():
    nodes = [f"v({name})" for name in OP_NODE_NAMES]
    currents = [f"i({name})" for name in OP_SOURCES]
    devices = [
        f"@m.xu.m{index}[{parameter}]"
        for index in range(1, 8) for parameter in OP_DEVICE_NAMES
    ]
    return nodes + currents + devices


def render(case, sources, control, swapped=False, load_resistor=None):
    signal_pins = "inn inp" if swapped else "inp inn"
    lines = [
        f"OTA case {case.case_id}", ".include level1.lib", ".include ota_core.cir",
        f".temp {case.temp_c}", f".options tnom=27 reltol={case.reltol:g} abstol=1e-13",
        f"+ vntol=1e-8 method={case.integration} itl4=300",
        f"VSUPPLY vdd 0 {case.vdd_v:.12g}", f"VBN bn 0 {case.bn:.12g}",
        f"VBP bp 0 {case.bp:.12g}",
        f"XU {signal_pins} out vdd 0 bn bp x OTA",
        f"CLOAD out 0 {case.cl_pf:.12g}p",
    ]
    if load_resistor:
        lines.append(f"RLOAD out 0 {load_resistor:g}")
    if case.cc_pf > 0:
        first_node = "x"
        if case.rz_ohm > 0:
            lines.append(f"RZ x z {case.rz_ohm:.12g}")
            first_node = "z"
        lines.append(f"CC {first_node} out {case.cc_pf:.12g}p")
    lines.extend(sources)
    return "\n".join(lines + [".control", *PREAMBLE, *control, "quit", ".endc", ".end", ""])


def ac_command(case):
    low, high = PROFILE["ac_hz"]
    return f"ac dec {case.points} {low} {high}"


def loop_deck(case, swapped=False):
    op = op_vectors()
    sources = [f"VIN inp 0 {case.vcm_v:.16g}", "VPROBE inn out DC 0 AC 1"]
    steps = [
        "op", "wrdata op.dat " + " ".join(op),
        ac_command(case), "wrdata loop.dat v(out) v(inn) v(x) i(vprobe)",
    ]
    return render(case, sources, steps, swapped=swapped), {"op.dat": 1 + len(op), "loop.dat": 9}


def y_deck(case, dc_out, from_output, drive=1.0):
    # Positive port currents into the circuit are minus the source branch currents.
    op = op_vectors()
    out_ac = drive if from_output else 0
    in_ac = 0 if from_output else drive
    sources = [
        f"VIN inp 0 {case.vcm_v:.16g}",
        f"VFIX out 0 DC {dc_out:.16g} AC {out_ac}",
        f"VPROBE inn 0 DC {dc_out:.16g} AC {in_ac}",
    ]
    steps = ["op", "wrdata op.dat " + " ".join(op), ac_command(case),
             "wrdata ports.dat i(vfix) i(vprobe)"]
    return render(case, sources, steps), {"op.dat": 1 + len(op), "ports.dat": 5}


def linear_deck(case, dc_out, mode, amplitude=1.0):
    if mode == "follower":
        sources = [f"VIN inp 0 DC {case.vcm_v:.16g} AC {amplitude}", "VPROBE inn out DC 0"]
    else:
        drives = {
            "open": (amplitude / 2, amplitude / 2, 180, 0),
            "common": (amplitude, amplitude, 0, 0),
            "rout": (0, 0, 0, 1),
        }
        inp, inn, phase, current = drives[mode]
        sources = [
            f"VIN inp 0 DC {case.vcm_v:.16g} AC {inp}",
            f"VPROBE inn 0 DC {dc_out:.16g} AC {inn} {phase}",
            f"IEXC 0 out DC 0 AC {current}",
        ]
    steps = [ac_command(case), "wrdata transfer.dat v(out) v(inp) v(inn) v(x)"]
    return render(case, sources, steps), {"transfer.dat": 9}


def transient_deck(case, step_v, direction, observe_s=None, coarse=False):
    begin = case.vcm_v - direction * step_v / 2
    end = case.vcm_v + direction * step_v / 2
    edge_start = 0.2e-6
    edge = PROFILE["edge_s"]
    stop = edge_start + (observe_s or PROFILE["observe_s"])
    dt = 8e-9 if coarse else (0.25e-9 if case.refined else 1e-9)
    sources = [f"VIN inp 0 DC {begin:.16g} PWL(0 {begin:.16g} {edge_start:.16g} {begin:.16g} "
               f"{edge_start + edge:.16g} {end:.16g} {stop:.16g} {end:.16g})", "VPROBE inn out 0"]
    lower, upper = sorted((begin, end))
    steps = [f"dc VIN {lower:.16g} {upper:.16g} {step_v:.16g}",
             "wrdata targets.dat v(inp) v(out)",
             f"tran {dt:g} {stop:g} 0 {dt:g}", "wrdata time.dat v(inp) v(out) v(x) i(vsupply)"]
    return render(case, sources, steps), {"time.dat": 5, "targets.dat": 3}


def dc_deck(case, swapped=False, load_resistor=None):
    op = op_vectors()
    sources = [f"VIN inp 0 {case.vcm_v:.16g}", "VPROBE inn out 0"]
    steps = ["save all " + " ".join(op[12:]), "dc VIN 0.55 1.55 0.002", "wrdata dc.dat " + " ".join(op)]
    return render(case, sources, steps, swapped=swapped, load_resistor=load_resistor), {"dc.dat": 1 + len(op)}


def pz_deck(case, dc_out=None):
    # The PZ voltage port needs two nodes that are not shorted by a fixed
    # ideal voltage source. Buffer a resistively grounded auxiliary port
    # into the exact DC-biased input sources with ideal VCVSs.
    sources = ["RDRIVE drv 0 1k", f"VCM refp 0 {case.vcm_v:.16g}"]
    if dc_out is None:
        sources.extend(["EP inp refp drv 0 1", "VPROBE inn out 0"])
    else:
        sources.extend([f"VBREF refn 0 {dc_out:.16g}", "EP inp refp drv 0 0.5", "EN inn refn drv 0 -0.5"])
    steps = ["pz drv 0 out 0 vol pz", "print all"]
    return render(case, sources, steps), {"simulation.log": "log"}


def complex_col(table, vector):
    return table[:, 1 + 2 * vector] + 1j * table[:, 2 + 2 * vector]


def calibration_deck():
    netlist = [
        "Device sign, transconductance and resistor power convention",
        ".include level1.lib", ".temp 27", ".options tnom=27 reltol=1e-7",
        "VGN gn 0 0.7", "VDN dn 0 0.8",
        "VPS ps 0 1.8", "EGP gp ps gn 0 -1", "VDP dp 0 1.0",
        "MN dn gn 0 0 EDU_N W=4u L=1u", "MP dp gp ps ps EDU_P W=4u L=1u",
        "VTEST test 0 1", "RTEST test 0 1k",
        ".control", *PREAMBLE, "op", "wrdata op.dat @mn[gm] @mp[gm] i(vtest)",
        "dc VGN 0.699 0.701 0.0005", "wrdata sweep.dat v(gn) i(vdn) i(vdp) i(vtest)",
        "quit", ".endc", ".end", "",
    ]
    return "\n".join(netlist), {"op.dat": 4, "sweep.dat": 5}


def startup_deck(case):
    sources = [
        f"EBASE base 0 vdd 0 {case.vcm_v / case.vdd_v:.16g}",
        "VIN inp base PWL(0 0 2u 0 2.001u 10m 4u 10m)",
        "VPROBE inn out 0",
    ]
    steps = ["tran 0.5n 4u 0 0.5n", "wrdata start.dat v(vdd) v(inp) v(out) v(x) i(vsupply)"]
    deck = render(case, sources, steps)
    deck = deck.replace(f"VSUPPLY vdd 0 {case.vdd_v:.12g}", f"VSUPPLY vdd 0 PWL(0 0 1u {case.vdd_v})")
    deck = deck.replace(f"VBN bn 0 {case.bn:.12g}", f"EBN bn 0 vdd 0 {case.bn / case.vdd_v:.16g}")
    deck = deck.replace(f"VBP bp 0 {case.bp:.12g}", f"EBP bp 0 vdd 0 {case.bp / case.vdd_v:.16g}")
    return deck, {"start.dat": 6}
