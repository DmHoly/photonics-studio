"""Run the 3D benchmark cases in MPB and store frequencies (python validation/mpb3d_reference.py [resolution])."""
import json
import sys
import time
from pathlib import Path

import meep as mp
import numpy as np
from meep import mpb

sys.path.insert(0, str(Path(__file__).parent))
from cases3d import CASES, N_BANDS, N_PER_SEGMENT  # noqa: E402

RES = int(sys.argv[1]) if len(sys.argv) > 1 else 24
EXTRA = 4
FCC = [(0, .5, .5), (.5, 0, .5), (.5, .5, 0)]
SC = [(1, 0, 0), (0, 1, 0), (0, 0, 1)]
PTS = {"fcc": {"Γ": (0, 0, 0), "X": (0, 1, 0), "W": (.5, 1, 0), "K": (.75, .75, 0), "L": (.5, .5, .5), "U": (.25, 1, .25)},
       "sc": {"Γ": (0, 0, 0), "X": (.5, 0, 0), "M": (.5, .5, 0), "R": (.5, .5, .5)}}
PATH = {"fcc": ["Γ", "X", "W", "K", "Γ", "L", "U", "W", "L", "K"], "sc": ["Γ", "X", "M", "R", "Γ"]}

out = {"resolution": RES, "cases": {}}
for c in CASES:
    basis = FCC if c["lattice"] == "fcc" else SC
    A = np.array(basis, dtype=float)
    labs = PATH[c["lattice"]]
    pts = [np.array(PTS[c["lattice"]][l]) for l in labs]
    kc = []
    for i in range(len(pts) - 1):
        t = np.linspace(0, 1, N_PER_SEGMENT + 1)
        if i < len(pts) - 2:
            t = t[:-1]
        kc.append(pts[i] + np.outer(t, pts[i + 1] - pts[i]))
    kc = np.vstack(kc)
    kfrac = kc @ A.T                                           # reciprocal-basis coordinates: f_i = a_i . k (k in units 2 pi / a)
    diel, air = mp.Medium(epsilon=c["eps"]), mp.Medium(epsilon=1.0)
    if c["kind"] == "diamond":
        geom = [mp.Sphere(radius=c["radius"], center=mp.Vector3(0, 0, 0), material=diel), mp.Sphere(radius=c["radius"], center=mp.Vector3(.25, .25, .25), material=diel)]
        bg = air
    elif c["kind"] == "air-spheres":
        geom, bg = [mp.Sphere(radius=c["radius"], center=mp.Vector3(0, 0, 0), material=air)], diel
    else:
        geom, bg = [mp.Sphere(radius=c["radius"], center=mp.Vector3(0, 0, 0), material=diel)], air
    ms = mpb.ModeSolver(num_bands=N_BANDS + EXTRA, k_points=[mp.Vector3(*f) for f in kfrac],
                        geometry_lattice=mp.Lattice(size=mp.Vector3(1, 1, 1), basis1=mp.Vector3(*basis[0]), basis2=mp.Vector3(*basis[1]), basis3=mp.Vector3(*basis[2]),
                                                  basis_size=mp.Vector3(*[float(np.linalg.norm(b)) for b in basis])),   # MPB normalises basis vectors otherwise
                        geometry=geom, default_material=bg, resolution=RES, tolerance=1e-8)
    t0 = time.perf_counter()
    ms.run()
    out["cases"][c["id"]] = {"k_cart": kc.tolist(), "freq": [list(map(float, r))[:N_BANDS] for r in ms.all_freqs], "seconds": time.perf_counter() - t0}
    print("done", c["id"], flush=True)
Path(__file__).parent.joinpath("results").mkdir(exist_ok=True)
Path(__file__).parent.joinpath("results", "mpb3d_reference.json").write_text(json.dumps(out))
