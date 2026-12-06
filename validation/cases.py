"""Benchmark cases shared by the PWE validation and the MPB reference run (single source of truth)."""

CASES = [
    {"id": "square-rods-eps8.9-r0.20", "lattice": "square", "motif": "pillars", "radius": 0.20, "eps": 8.9,
     "note": "Dielectric rods in air, square lattice (textbook TM-gap structure)"},
    {"id": "tri-holes-eps12-r0.40", "lattice": "triangular", "motif": "holes", "radius": 0.40, "eps": 12.0,
     "note": "Air holes in a dielectric slab, triangular lattice (textbook TE-gap structure)"},
    {"id": "tri-gan-rods-eps5.76-r0.20", "lattice": "triangular", "motif": "pillars", "radius": 0.20, "eps": 5.76,
     "note": "GaN-like pillars (n = 2.4, indicative) in air, triangular lattice"},
    {"id": "rect1.4-holes-eps11.4-r0.30", "lattice": "rectangular", "ratio": 1.4, "motif": "holes", "radius": 0.30, "eps": 11.4,
     "note": "Air holes, rectangular lattice b/a = 1.4"},
]
N_BANDS = 6
N_PER_SEGMENT = 12
