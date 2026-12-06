"""µKernel leaf ``nanopillars``: pillar or hole arrays of finite height, e.g. nanopillars on a substrate or a
perforated membrane (vectorial 2D RCWA). Glue only."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Literal

import numpy as np
from fastapi import HTTPException
from phot_geometry import Cell, Circle, make_lattice
from phot_rcwa.rcwa2d import Layer2D, Structure2D, field_slice, solve2d
from pydantic import BaseModel, ConfigDict, Field
from ukernel import Module

PRESETS = json.loads((Path(__file__).parent / "presets.json").read_text(encoding="utf-8"))   # add an entry to add an example
MAX_CUTOFF = 7.0


class Sweep(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)
    min: float = Field(350.0, ge=100)
    max: float = Field(800.0, le=5000)
    n: int = Field(60, ge=2, le=120)


class PillarSpec(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)
    lattice: Literal["square", "triangular"] = "square"
    motif: Literal["pillars", "holes"] = "pillars"        # holes: the material is the matrix, the medium fills the holes
    period: float = Field(400.0, ge=50, le=5000)          # nm
    radius: float = Field(100.0, gt=5, le=2500)           # nm
    height: float = Field(500.0, gt=1, le=10000)          # nm
    pillar_material: str = "gan"
    medium: str = "air"
    substrate: str = "sapphire"
    eps_pillar: float | None = Field(None, gt=0.99, le=100)
    pol: Literal["s", "p", "unpolarized"] = "unpolarized"
    theta: float = Field(0.0, ge=0, lt=89)
    phi: float = Field(0.0, ge=0, le=360)
    wavelength: float = Field(450.0, ge=100, le=5000)
    sweep: Sweep = Sweep()
    cutoff: float = Field(4.5, ge=2, le=MAX_CUTOFF)


class FieldSpec(PillarSpec):
    depth_fraction: float = Field(0.5, ge=0, le=1)        # position inside the pillar layer, 0 = top
    grid: int = Field(64, ge=16, le=128)


def _eps(registry, mid: str, override: float | None = None) -> float:
    if override is not None:
        return float(override)
    try:
        return float(registry.get(mid).epsilon().real)
    except KeyError as exc:
        raise HTTPException(422, str(exc)) from exc


def build(sp: PillarSpec, registry) -> tuple[Structure2D, float]:
    """Structure in units of the period (so wavelength / height are divided by the period)."""
    lat = make_lattice(sp.lattice)
    r = sp.radius / sp.period
    if r >= 0.5:
        raise HTTPException(422, "radius must be smaller than half the period (pillars would touch)")
    e_p, e_m, e_s = _eps(registry, sp.pillar_material, sp.eps_pillar), _eps(registry, sp.medium), _eps(registry, sp.substrate)
    if sp.motif == "pillars":
        cell = Cell(lat, e_m, ((Circle(r), e_p),))
        return Structure2D(lat.A, (Layer2D(sp.height / sp.period, e_m, cell),), e_m, e_s), sp.period
    cell = Cell(lat, e_p, ((Circle(r), e_m),))                 # membrane / slab with through holes
    return Structure2D(lat.A, (Layer2D(sp.height / sp.period, e_p, cell),), e_m, e_s), sp.period


def _solve(st, period, sp, lam_nm, pol, keep=False):
    runs = {"s": [(0, 1)], "p": [(1, 0)], "unpolarized": [(0, 1), (1, 0)]}[pol]
    return [solve2d(st, lam_nm / period, sp.theta, sp.phi, p, s, cutoff=sp.cutoff, keep=keep) for p, s in runs]


def setup(ctx):
    registry = ctx.require("photonics.materials")

    @ctx.router.get("/presets")
    def presets():
        return PRESETS

    @ctx.router.get("/materials")
    def materials():
        return [m.to_dict() for m in registry.all()]

    @ctx.router.post("/spectrum")
    def spectrum(sp: PillarSpec):
        st, period = build(sp, registry)
        if sp.sweep.max <= sp.sweep.min:
            raise HTTPException(422, "sweep max must exceed min")
        xs = np.linspace(sp.sweep.min, sp.sweep.max, sp.sweep.n)
        Rs, Ts, TO = [], [], []
        orders = None
        for lam in xs:
            runs = _solve(st, period, sp, float(lam), sp.pol)
            Rs.append(float(np.mean([r.R for r in runs]))); Ts.append(float(np.mean([r.T for r in runs])))
            orders = runs[0].orders
            TO.append(np.mean([r.T_orders for r in runs], axis=0))
        TO = np.array(TO)
        energy = TO.sum(axis=0)
        # report the zero order and the strongest other orders (grouped lists would hide symmetry-equivalent orders)
        ranked = [int(i) for i in np.argsort(-energy) if energy[i] > 1e-4][:8]
        zero = int(np.where((orders == 0).all(1))[0][0])
        if zero not in ranked:
            ranked.insert(0, zero)
        return {"x": xs.tolist(), "R": Rs, "T": Ts, "n_harmonics": int(len(orders)),
                "orders": [{"m": [int(orders[i, 0]), int(orders[i, 1])], "T": TO[:, i].tolist(), "mean": float(TO[:, i].mean())} for i in ranked],
                "holes": sp.motif == "holes", "fill_factor": float(np.pi * (sp.radius / sp.period) ** 2 / (1 if sp.lattice == "square" else np.sqrt(3) / 2)),
                "eps": {"pillar": _eps(registry, sp.pillar_material, sp.eps_pillar), "medium": _eps(registry, sp.medium), "substrate": _eps(registry, sp.substrate)}}

    @ctx.router.post("/field")
    def field(sp: FieldSpec):
        st, period = build(sp, registry)
        pol = sp.pol if sp.pol != "unpolarized" else "s"
        r = _solve(st, period, sp, sp.wavelength, pol, keep=True)[0]
        f = field_slice(r, 0, sp.depth_fraction * st.layers[0].thickness, sp.wavelength / period, nxy=sp.grid)
        I = f["intensity"]
        lat = make_lattice(sp.lattice)
        return {"holes": sp.motif == "holes", "intensity": (I / I.max()).tolist(), "max": float(I.max()), "A": lat.A.tolist(), "radius": sp.radius / sp.period,
                "R": r.R, "T": r.T, "pol_shown": pol}


def module():
    return Module("nanopillars", "Pillar and hole arrays (RCWA 2D)", "leaf", "photonics", requires=("photonics.materials",),
                  assets=Path(__file__).parent / "static", setup=setup, permission="nanopillars.read", icon="chart")
