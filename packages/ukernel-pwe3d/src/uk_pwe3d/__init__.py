"""µKernel leaf ``pwe3d``: 3D photonic crystal band structures (vectorial 3D PWE). Glue only."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Literal

import numpy as np
from fastapi import HTTPException
from phot_pwe import find_gaps
from phot_pwe3d import PWE3D, Cell3D, Sphere, bcc, diamond_cell, fcc, simple_cubic
from pydantic import BaseModel, ConfigDict, Field
from ukernel import Module

PRESETS = json.loads((Path(__file__).parent / "presets.json").read_text(encoding="utf-8"))
MAX_CUTOFF = 4.5                     # ~ 200 plane waves on fcc; keeps one request within a few seconds


class Spec(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)
    structure: Literal["sc", "fcc", "bcc", "diamond"] = "diamond"
    radius: float = Field(0.216, gt=0.01, le=0.7)         # in units of the cubic lattice constant a
    eps_sphere: float = Field(13.0, gt=0.99, le=100)
    eps_bg: float = Field(1.0, gt=0.99, le=100)
    cutoff: float = Field(3.0, ge=1.5, le=MAX_CUTOFF)
    n_bands: int = Field(8, ge=2, le=12)
    n_per_segment: int = Field(6, ge=2, le=12)
    rule: Literal["inverse", "laurent"] = "inverse"


class FieldSpec(Spec):
    k_index: int = Field(0, ge=0)
    band: int = Field(0, ge=0)
    axis: Literal[0, 1, 2] = 2
    position: float = Field(0.0, ge=-1, le=1)


def build(sp: Spec) -> Cell3D:
    lat = {"sc": simple_cubic, "fcc": fcc, "bcc": bcc, "diamond": fcc}[sp.structure]()
    if sp.structure == "diamond":
        return diamond_cell(sp.radius, sp.eps_sphere, sp.eps_bg)
    return Cell3D(lat, sp.eps_bg, ((Sphere(sp.radius), sp.eps_sphere),))


def check(sp: Spec, cell: Cell3D) -> None:
    # overlapping spheres would silently add up their contributions: reject
    pos = [(0, 0, 0)] + ([(.25, .25, .25)] if sp.structure == "diamond" else [])
    d = min(np.linalg.norm(np.array(p) - np.array(q) + np.array(t) @ cell.lattice.A)
            for p in pos for q in pos for t in np.ndindex(3, 3, 3) if (p != q or any(x != 1 for x in t)) for t in [tuple(np.array(t) - 1)])
    if 2 * sp.radius > d + 1e-9:
        raise HTTPException(422, f"spheres overlap: radius must be at most {d / 2:.3f} a for this structure")


def setup(ctx):
    @ctx.router.get("/presets")
    def presets():
        return PRESETS

    @ctx.router.post("/bands")
    def bands(sp: Spec):
        cell = build(sp)
        check(sp, cell)
        pwe = PWE3D(cell, sp.cutoff, sp.rule)
        ks, xs, ticks, b = pwe.band_structure(sp.n_bands, sp.n_per_segment)
        gaps = find_gaps(b.freq, "path")
        return {"x": xs.tolist(), "ticks": [{"x": float(x), "label": s} for x, s in ticks], "freq": b.freq.T.tolist(),
                "n_plane_waves": pwe.n, "seconds": b.seconds, "fill_factor": cell.fill_factor(),
                "gaps": [{"band": g.band, "lo": g.lo, "hi": g.hi, "relative": g.relative} for g in gaps]}

    @ctx.router.post("/field")
    def field(sp: FieldSpec):
        cell = build(sp)
        check(sp, cell)
        pwe = PWE3D(cell, min(sp.cutoff, 3.5), sp.rule)
        ks, _, _ = cell.lattice.k_path(sp.n_per_segment)
        if sp.k_index >= len(ks) or sp.band >= sp.n_bands:
            raise HTTPException(422, "k_index or band out of range")
        b = pwe.solve(ks[sp.k_index], sp.n_bands, vectors=True)
        s = pwe.field_slice(b, 0, sp.band, sp.axis, sp.position, 56)
        return {"intensity": s["intensity"].tolist(), "eps": s["eps"].tolist(), "freq": s["freq"]}


def module():
    return Module("pwe3d", "3D photonic crystals (PWE)", "leaf", "photonics", requires=(), assets=Path(__file__).parent / "static",
                  setup=setup, permission="pwe3d.read", icon="chart")
