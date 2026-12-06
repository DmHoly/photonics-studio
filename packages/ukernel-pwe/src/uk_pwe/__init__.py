"""µKernel leaf ``pwe``: HTTP API and UI over the ``phot_pwe`` solver.

This module is glue only. Physics lives in ``phot_materials``/``phot_geometry``, numerics in
``phot_pwe``; none of them knows about FastAPI.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Literal

import numpy as np
from fastapi import HTTPException
from phot_geometry import Cell, Circle, Rectangle, make_lattice
from phot_pwe import PWE, convergence_study, find_gaps, full_bz_bands, intersect_gaps
from pydantic import BaseModel, ConfigDict, Field
from ukernel import Module

MAX_HARMONICS, MAX_BANDS, MAX_K = 14, 16, 60


class CellSpec(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)
    lattice: Literal["square", "rectangular", "triangular"] = "square"
    ratio: float = Field(1.5, ge=1.0, le=3.0)                 # rectangular lattice only: b / a
    motif: Literal["pillars", "holes"] = "pillars"
    shape: Literal["circle", "rectangle"] = "circle"
    radius: float = Field(0.2, gt=0.01, lt=0.7)               # circle radius, units of a
    width: float | None = Field(None, gt=0.02, le=3.0)        # rectangle size, units of a
    height: float | None = Field(None, gt=0.02, le=3.0)
    material: str = "gan"                                     # the dielectric (rods or matrix)
    medium: str = "air"                                       # the other medium
    eps_material: float | None = Field(None, gt=1.0, le=60.0)   # overrides the registry value
    eps_medium: float | None = Field(None, gt=0.99, le=60.0)


class Numerics(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)
    harmonics: int = Field(6, ge=1, le=MAX_HARMONICS)
    n_bands: int = Field(8, ge=2, le=MAX_BANDS)
    n_k: int = Field(16, ge=2, le=MAX_K)
    fourier: Literal["analytic", "fft"] = "analytic"
    te_rule: Literal["inverse", "laurent"] = "inverse"


class BandsRequest(BaseModel):
    cell: CellSpec = CellSpec()
    num: Numerics = Numerics()


class FieldRequest(BandsRequest):
    pol: Literal["TE", "TM"] = "TM"
    k_frac: tuple[float, float]
    band: int = Field(0, ge=0, lt=MAX_BANDS)
    grid: int = Field(64, ge=16, le=160)


class ConvRequest(BaseModel):
    cell: CellSpec = CellSpec()
    pol: Literal["TE", "TM"] = "TM"
    point: str = "X"                                          # high-symmetry label
    harmonics: list[int] = Field([2, 3, 4, 6, 8, 10, 12], max_length=12)
    n_bands: int = Field(6, ge=2, le=MAX_BANDS)
    fourier: Literal["analytic", "fft"] = "analytic"
    te_rule: Literal["inverse", "laurent"] = "inverse"


class BzRequest(BandsRequest):
    n_sub: int = Field(6, ge=2, le=14)


class SweepRequest(BaseModel):
    cell: CellSpec = CellSpec()
    num: Numerics = Numerics(harmonics=5, n_bands=6, n_k=8)
    r_min: float = Field(0.05, gt=0.01, lt=0.7)
    r_max: float = Field(0.45, gt=0.01, lt=0.7)
    steps: int = Field(17, ge=3, le=41)


# Presets live in presets.json next to this file: add an entry there to add an example to the UI.
PRESETS = json.loads((Path(__file__).parent / "presets.json").read_text(encoding="utf-8"))


def _eps(registry, mid: str, override: float | None) -> tuple[float, str]:
    if override is not None:
        return float(override), "user-defined"
    try:
        m = registry.get(mid)
    except KeyError as exc:
        raise HTTPException(422, str(exc)) from exc
    return float(m.epsilon().real), m.status


def build_cell(spec: CellSpec, registry) -> tuple[Cell, dict]:
    lat = make_lattice(spec.lattice, spec.ratio)
    e_mat, st_mat = _eps(registry, spec.material, spec.eps_material)
    e_med, st_med = _eps(registry, spec.medium, spec.eps_medium)
    if spec.shape == "circle":
        shape = Circle(spec.radius)
        extent = spec.radius
    else:
        w = spec.width if spec.width is not None else 2 * spec.radius
        h = spec.height if spec.height is not None else 2 * spec.radius
        shape = Rectangle(w, h)
        extent = max(w, h) / 2
    # inclusions must stay inside their own cell: no overlap with periodic images
    dmin = min(np.linalg.norm(lat.A[0]), np.linalg.norm(lat.A[1]), np.linalg.norm(lat.A[0] - lat.A[1]))
    if spec.shape == "circle" and extent >= dmin / 2:
        raise HTTPException(422, f"radius {extent:.3f} a overlaps the neighbouring cells (max {dmin / 2:.3f} a)")
    if spec.shape == "rectangle":
        height_cell = lat.area / float(np.linalg.norm(lat.A[0]))
        if shape.width >= np.linalg.norm(lat.A[0]) or shape.height >= height_cell:
            raise HTTPException(422, "rectangle does not fit in the unit cell")
    if spec.motif == "pillars":
        cell = Cell(lat, e_med, ((shape, e_mat),))
    else:
        cell = Cell(lat, e_mat, ((shape, e_med),))
    approx = "approximate" in (st_mat, st_med) or "user-defined" in (st_mat, st_med)
    info = {"eps_inclusion": cell.inclusions[0][1], "eps_background": cell.eps_bg, "fill_factor": cell.fill_factor(),
            "status": ("indicative values, not validated data" if approx else "exact"), "material_status": [st_mat, st_med]}
    return cell, info


def lattice_payload(cell: Cell, path=None) -> dict:
    lat = cell.lattice
    out = {"kind": lat.kind, "A": lat.A.tolist(), "B": lat.B.tolist(), "bz": lat.brillouin_polygon().tolist(),
           "points": {k: (np.array(v) @ lat.B).tolist() for k, v in lat.high_symmetry().items()},
           "path": lat.default_path()}
    if path is not None:
        out["k_cart"] = path.cart.tolist()
    return out


def shape_payload(cell: Cell) -> dict:
    s = cell.inclusions[0][0]
    if isinstance(s, Circle):
        return {"type": "circle", "radius": s.radius}
    return {"type": "rectangle", "width": s.width, "height": s.height}


def _pwe(cell: Cell, num) -> PWE:
    return PWE(cell, harmonics=num.harmonics, fourier=num.fourier, te_rule=num.te_rule)


def setup(ctx):
    registry = ctx.require("photonics.materials")

    @ctx.router.get("/presets")
    def presets():
        return PRESETS

    @ctx.router.get("/materials")
    def materials():
        return [m.to_dict() for m in registry.all()]

    @ctx.router.post("/bands")
    def bands(req: BandsRequest):
        cell, info = build_cell(req.cell, registry)
        pwe = _pwe(cell, req.num)
        path = cell.lattice.k_path(n_per_segment=req.num.n_k)
        out = {"cell": info, "shape": shape_payload(cell), "lattice": lattice_payload(cell, path),
               "path": {"x": path.x.tolist(), "ticks": [{"x": x, "label": lab} for x, lab in path.ticks], "frac": path.frac.tolist()},
               "n_plane_waves": pwe.gset.n, "pol": {}}
        for pol in ("TE", "TM"):
            res = pwe.solve(path.cart, pol, req.num.n_bands)
            out["pol"][pol] = {"freq": res.freq.tolist(), "seconds": res.seconds,
                               "gaps": [g.to_dict() for g in find_gaps(res.freq, "path")]}
        return out

    @ctx.router.post("/field")
    def field(req: FieldRequest):
        cell, _ = build_cell(req.cell, registry)
        pwe = _pwe(cell, req.num)
        if req.band >= req.num.n_bands:
            raise HTTPException(422, "band index out of range")
        k = cell.lattice.frac_to_cart_k(np.array(req.k_frac))
        res = pwe.solve(k, req.pol, req.num.n_bands, vectors=True)
        f = pwe.field(res, 0, req.band, req.grid)
        return {"re": f["re"].tolist(), "intensity": f["intensity"].tolist(), "freq": f["freq"],
                "eps": pwe.eps_map(req.grid).tolist(), "A": cell.lattice.A.tolist(), "k": k[0].tolist(),
                "n_plane_waves": pwe.gset.n,
                "quantity": "E_z" if req.pol == "TM" else "H_z"}

    @ctx.router.post("/convergence")
    def convergence(req: ConvRequest):
        cell, _ = build_cell(req.cell, registry)
        hs = cell.lattice.high_symmetry()
        if req.point not in hs:
            raise HTTPException(422, f"unknown point {req.point!r}; choose one of {sorted(hs)}")
        k = cell.lattice.frac_to_cart_k(np.array(hs[req.point]))
        hs_list = sorted({int(h) for h in req.harmonics if 1 <= h <= MAX_HARMONICS})
        if len(hs_list) < 2:
            raise HTTPException(422, "need at least two cutoffs")
        out = convergence_study(cell, req.pol, k, hs_list, req.n_bands, fourier=req.fourier, te_rule=req.te_rule)
        out["point"] = req.point
        return out

    @ctx.router.post("/brillouin-gaps")
    def brillouin_gaps(req: BzRequest):
        """Gaps over the irreducible Brillouin zone, per polarisation, and their TE/TM overlap."""
        cell, info = build_cell(req.cell, registry)
        pwe = _pwe(cell, req.num)
        path = cell.lattice.k_path(n_per_segment=req.num.n_k)
        out: dict = {"cell": info, "n_k_zone": 0, "pol": {}}
        zone = {}
        for pol in ("TE", "TM"):
            fk, res = full_bz_bands(pwe, pol, req.num.n_bands, req.n_sub, extra_frac=path.frac)
            zone[pol] = find_gaps(res.freq, "bz")
            on_path = find_gaps(pwe.solve(path.cart, pol, req.num.n_bands).freq, "path")
            out["pol"][pol] = {"zone_gaps": [g.to_dict() for g in zone[pol]], "path_gaps": [g.to_dict() for g in on_path],
                               "band_min": res.freq.min(0).tolist(), "band_max": res.freq.max(0).tolist()}
            out["n_k_zone"] = len(fk)
        out["common_gaps"] = [g.to_dict() for g in intersect_gaps(zone["TE"], zone["TM"])]
        return out

    @ctx.router.post("/sweep")
    def sweep(req: SweepRequest):
        """Gap edges (high-symmetry path) as a function of the radius or, for rectangles, the half-size."""
        if req.r_max <= req.r_min:
            raise HTTPException(422, "r_max must exceed r_min")
        rows = []
        for r in np.linspace(req.r_min, req.r_max, req.steps):
            spec = req.cell.model_copy(update={"radius": float(r), "width": None, "height": None})
            try:
                cell, _ = build_cell(spec, registry)
            except HTTPException:
                break                                           # radius beyond the touching limit
            pwe = _pwe(cell, req.num)
            path = cell.lattice.k_path(n_per_segment=req.num.n_k)
            row = {"radius": float(r), "fill": cell.fill_factor()}
            for pol in ("TE", "TM"):
                row[pol] = [g.to_dict() for g in find_gaps(pwe.solve(path.cart, pol, req.num.n_bands).freq, "path")]
            rows.append(row)
        return {"rows": rows, "scope": "path"}


def module():
    return Module("pwe", "Band structure explorer", "leaf", "photonics", requires=("photonics.materials",),
                  assets=Path(__file__).parent / "static", setup=setup, permission="pwe.read", icon="chart")
