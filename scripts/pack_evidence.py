"""Prepare the compact public evidence from the complete engineering run."""
import argparse
from pathlib import Path
import shutil

import numpy as np

from scripts.spice import digest, save_json


CASES = (
    "A07-A-2pF", "A07-B-2pF", "A13-final-2pF", "A13-final-5pF",
    "A15-fixed-limit-refined", "A15-rail-limit-refined",
)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--run", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    source, target = args.run, args.out
    replay = target / "replay"
    replay.mkdir(parents=True, exist_ok=True)
    for name in ("manifest.json", "summary.json", "cases.csv", "candidates.csv"):
        shutil.copyfile(source / name, target / name)
    for case in CASES:
        root = source / case
        out = replay / case
        out.mkdir(exist_ok=True)
        shutil.copyfile(root / "case.json", out / "case.json")
        for bench in ("series", "small_rise", "closed_pz"):
            meta = root / bench / "analysis.json"
            out_bench = out / bench
            out_bench.mkdir(exist_ok=True)
            for basename in ("deck.cir", "analysis.json", "simulation.log"):
                shutil.copyfile(meta.with_name(basename), out_bench / basename)
        loop = np.loadtxt(root / "loop.csv", delimiter=",", skiprows=1)
        packed = {"loop": loop[:, :3]}
        for sense in ("small_rise", "small_fall"):
            base = root / sense
            packed[f"{sense}_time"] = np.loadtxt(base / "time.dat", skiprows=1)
            packed[f"{sense}_targets"] = np.loadtxt(base / "targets.dat", skiprows=1)
        np.savez_compressed(out / "vectors.npz", **packed)
    paths = [f for f in target.rglob("*") if f.is_file() and f.name not in ("checksums.json", "README.md")]
    save_json(target / "checksums.json", {str(p.relative_to(target)): digest(p.read_bytes()) for p in sorted(paths)})


if __name__ == "__main__":
    main()
