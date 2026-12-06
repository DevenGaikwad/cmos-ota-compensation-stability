"""Verify checksum, traceability, figures and selected replay metrics."""
import argparse
import csv
import json
import math
from pathlib import Path
import re

import numpy as np

from scripts.metrics import loop_metrics, step_metrics
from scripts.pack_evidence import CASES
from scripts.spice import ROOT, digest


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--evidence", type=Path, required=True)
    args = p.parse_args()
    target = args.evidence
    manifest = json.loads((target / "manifest.json").read_text())
    summary = json.loads((target / "summary.json").read_text())
    with (target / "cases.csv").open(newline="", encoding="utf-8") as handle:
        cases = {row["case_id"]: row for row in csv.DictReader(handle)}
    if len(cases) != summary["case_count"] or manifest["status"] != "complete":
        raise ValueError("Evidence coverage does not match the completed run.")
    if {round(float(row["cl_pf"])) for row in cases.values()
            if row["stage"] == "final" and row["qualification"] == "pass"} != {1, 2, 5}:
        raise ValueError("A required final load is missing or fails.")
    hashes = json.loads((target / "checksums.json").read_text())
    for rel, expected in hashes.items():
        if digest((target / rel).read_bytes()) != expected:
            raise ValueError(f"Evidence checksum mismatch at {rel}.")
    for rel, expected in manifest["source_sha256"].items():
        if digest((ROOT / rel).read_bytes()) != expected:
            raise ValueError(f"Run-time source checksum mismatch at {rel}.")
    for case in CASES:
        with np.load(target / "replay" / case / "vectors.npz", allow_pickle=False) as raw:
            magnitude = raw["loop"]
            out = loop_metrics(magnitude[:, 0], magnitude[:, 1] + 1j * magnitude[:, 2])
            row = cases[case]
            if not math.isclose(out["pm_deg"], float(row["pm_deg"]), abs_tol=1e-8):
                raise ValueError(f"Phase does not reproduce for {case}.")
            if not math.isclose(out["fc_hz"], float(row["fc_hz"]), rel_tol=1e-9):
                raise ValueError(f"Crossover does not reproduce for {case}.")
            values = []
            for sense, direction in (("small_rise", 1), ("small_fall", -1)):
                step = step_metrics(raw[f"{sense}_time"], raw[f"{sense}_targets"], direction)
                values.append(step["settling_s"])
            expected = row["settling_worst_s"]
            if not expected and None not in values:
                raise ValueError(f"Non-settling case unexpectedly settled: {case}.")
            if expected and (None in values or not math.isclose(max(values), float(expected), rel_tol=1e-8)):
                raise ValueError(f"Replayed settling differs for {case}.")
    docs = [ROOT / "README.md", *ROOT.glob("docs/*.md"), target / "README.md"]
    for doc in docs:
        for link in re.findall(r"\]\(([^)]+)\)", doc.read_text(encoding="utf-8")):
            if not link.startswith(("http:", "https:", "#")) and not (doc.parent / link.split("#")[0]).exists():
                raise ValueError(f"{doc.name}: relative link missing: {link}")
    print(f"Verified {len(cases)} cases, {len(hashes)} artifacts, {len(CASES)} complex and transient replays, and relative links.")


if __name__ == "__main__":
    main()
