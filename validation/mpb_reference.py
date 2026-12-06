"""Run the benchmark cases in MPB (https://github.com/NanoComp/mpb) and store the frequencies as JSON.

Needs the MPB Python interface (`from meep import mpb`), e.g. from conda-forge: `mamba install -c conda-forge pymeep`.
Run from the repository root with that interpreter:   python validation/mpb_reference.py

MPB is an independent code (finite-difference-like plane-wave basis on a real-space grid with subpixel
smoothing). It is used here only as a reference: nothing of it is imported by the solver.
"""
import json
import math
import sys
import time
from pathlib import Path

import meep as mp
from meep import mpb

sys.path.insert(0, str(Path(__file__).parent))
from cases import CASES, N_BANDS, N_PER_SEGMENT  # noqa: E402

RESOLUTION = int(sys.argv[1]) if len(sys.argv) > 1 else 64
EXTRA_BANDS = 4   # MPB can skip eigenvalues among the last requested bands: ask for extra ones, compare only the first N_BANDS


def lattice_and_path(c):
    if c["lattice"] == "square":
        lat = mp.Lattice(size=mp.Vector3(1, 1), basis1=mp.Vector3(1, 0), basis2=mp.Vector3(0, 1))
        pts = [(0, 0), (0.5, 0), (0.5, 0.5), (0, 0)]
    elif c["lattice"] == "triangular":
        lat = mp.Lattice(size=mp.Vector3(1, 1), basis1=mp.Vector3(1, 0), basis2=mp.Vector3(0.5, math.sqrt(3) / 2))
        pts = [(0, 0), (0.5, 0), (2 / 3, 1 / 3), (0, 0)]
    else:
        lat = mp.Lattice(size=mp.Vector3(1, c["ratio"]), basis1=mp.Vector3(1, 0), basis2=mp.Vector3(0, 1))
        pts = [(0, 0), (0.5, 0), (0.5, 0.5), (0, 0.5), (0, 0)]
    ks = []
    for i in range(len(pts) - 1):
        n = N_PER_SEGMENT
        for t in range(n if i < len(pts) - 2 else n + 1):
            p, q = pts[i], pts[i + 1]
            ks.append((p[0] + (q[0] - p[0]) * t / n, p[1] + (q[1] - p[1]) * t / n))
    return lat, ks


out = {"resolution": RESOLUTION, "mpb": "python meep.mpb", "cases": {}}
for c in CASES:
    lat, ks = lattice_and_path(c)
    dielectric, air = mp.Medium(epsilon=c["eps"]), mp.Medium(epsilon=1.0)
    rod_mat, bg = (dielectric, air) if c["motif"] == "pillars" else (air, dielectric)
    # a rectangular lattice with basis in lattice units: radius is in units of a (the x period)
    ms = mpb.ModeSolver(num_bands=N_BANDS + EXTRA_BANDS, k_points=[mp.Vector3(*k) for k in ks], geometry_lattice=lat,
                        geometry=[mp.Cylinder(radius=c["radius"], material=rod_mat)], default_material=bg,
                        resolution=RESOLUTION, tolerance=1e-9)
    res = {}
    for pol, run in (("TM", ms.run_tm), ("TE", ms.run_te)):
        t0 = time.perf_counter()
        run()
        res[pol] = {"freq": [list(map(float, row))[:N_BANDS] for row in ms.all_freqs], "seconds": time.perf_counter() - t0}
    out["cases"][c["id"]] = {"k_frac": ks, **res}
    print("done", c["id"], flush=True)
Path(__file__).parent.joinpath("results").mkdir(exist_ok=True)
Path(__file__).parent.joinpath("results", "mpb_reference.json").write_text(json.dumps(out))
