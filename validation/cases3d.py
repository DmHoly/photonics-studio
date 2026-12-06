"""3D benchmark cases shared by the PWE3D validation and the MPB reference run."""
import numpy as np

CASES = [
    {"id": "diamond-spheres-eps13", "lattice": "fcc", "kind": "diamond", "radius": float(np.sqrt(3) / 8), "eps": 13.0,
     "note": "Dielectric spheres on a diamond structure (touching, 34 % filling): the Ho-Chan-Soukoulis geometry"},
    {"id": "fcc-air-spheres-eps13-r0.325", "lattice": "fcc", "kind": "air-spheres", "radius": 0.325, "eps": 13.0,
     "note": "Air spheres in a high-index matrix on an fcc lattice (inverse opal)"},
    {"id": "sc-spheres-eps8.9-r0.30", "lattice": "sc", "kind": "spheres", "radius": 0.30, "eps": 8.9,
     "note": "Dielectric spheres on a simple cubic lattice"},
]
N_BANDS = 8
N_PER_SEGMENT = 6
