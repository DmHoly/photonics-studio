"""µKernel leaf ``rcwa``: HTTP API and UI over the ``phot_rcwa`` solver (glue only)."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Literal

import numpy as np
from fastapi import HTTPException
from phot_rcwa import Layer, Structure, fields, solve
from pydantic import BaseModel, ConfigDict, Field
from ukernel import Module

MAX_ORDERS = 30
PRESETS = json.loads((Path(__file__).parent / "presets.json").read_text(encoding="utf-8"))   # add an entry to add an example


class LayerSpec(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)
    kind: Literal["uniform", "grating"] = "uniform"
    thickness: float = Field(100.0, gt=0, le=20000)           # nm
    material: str = "air"                                     # uniform material, or the grating background
    bar_material: str = "gan"                                 # grating bars
    fill: float = Field(0.5, gt=0.01, lt=0.99)                # bar width / period, bars centred in the period
    eps: float | None = Field(None, gt=0.99, le=100)          # overrides `material`
    bar_eps: float | None = Field(None, gt=0.99, le=100)


class Sweep(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)
    kind: Literal["wavelength", "angle"] = "wavelength"
    min: float = 350.0
    max: float = 900.0
    n: int = Field(150, ge=2, le=400)


class RcwaRequest(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)
    period: float = Field(400.0, gt=10, le=20000)             # nm
    superstrate: str = "air"
    substrate: str = "sapphire"
    layers: list[LayerSpec] = Field(default_factory=list, max_length=12)
    pol: Literal["TE", "TM"] = "TM"
    theta: float = Field(0.0, ge=0, lt=90)                    # degrees (used by wavelength sweeps and fields)
    wavelength: float = Field(500.0, gt=50, le=20000)         # nm (used by angle sweeps and fields)
    sweep: Sweep = Sweep()
    n_orders: int = Field(10, ge=1, le=MAX_ORDERS)
    factorization: Literal["li", "naive"] = "li"


class FieldRequest(RcwaRequest):
    nx: int = Field(96, ge=16, le=256)


def _eps(registry, mid: str, override: float | None) -> float:
    if override is not None:
        return float(override)
    try:
        return float(registry.get(mid).epsilon().real)
    except KeyError as exc:
        raise HTTPException(422, str(exc)) from exc


def build(req: RcwaRequest, registry) -> Structure:
    layers = []
    for ls in req.layers:
        bg = _eps(registry, ls.material, ls.eps)
        if ls.kind == "uniform":
            layers.append(Layer(ls.thickness, bg))
        else:
            e_bar = _eps(registry, ls.bar_material, ls.bar_eps)
            layers.append(Layer(ls.thickness, bg, ((0.5 - ls.fill / 2, 0.5 + ls.fill / 2, e_bar),)))
    return Structure(req.period, tuple(layers), _eps(registry, req.superstrate, None), _eps(registry, req.substrate, None))


def setup(ctx):
    registry = ctx.require("photonics.materials")

    @ctx.router.get("/presets")
    def presets():
        return PRESETS

    @ctx.router.get("/materials")
    def materials():
        return [m.to_dict() for m in registry.all()]

    @ctx.router.post("/spectrum")
    def spectrum(req: RcwaRequest):
        st = build(req, registry)
        xs = np.linspace(req.sweep.min, req.sweep.max, req.sweep.n)
        if req.sweep.kind == "wavelength" and xs.min() < 50:
            raise HTTPException(422, "wavelength must exceed 50 nm")
        if req.sweep.kind == "angle" and (xs.min() < 0 or xs.max() >= 90):
            raise HTTPException(422, "angle must be in [0, 90)")
        R, T, TO, RO = [], [], [], []
        for x in xs:
            lam, th = (float(x), req.theta) if req.sweep.kind == "wavelength" else (req.wavelength, float(x))
            r = solve(st, lam, th, req.pol, req.n_orders, req.factorization)
            R.append(r.R); T.append(r.T); TO.append(r.T_orders); RO.append(r.R_orders)
        TO, RO = np.array(TO), np.array(RO)
        N = req.n_orders
        shown = [int(n) for n in range(-N, N + 1) if max(TO[:, n + N].max(), RO[:, n + N].max()) > 1e-6]
        return {"x": xs.tolist(), "axis": req.sweep.kind, "R": R, "T": T, "orders": shown,
                "T_orders": {str(n): TO[:, n + N].tolist() for n in shown}, "R_orders": {str(n): RO[:, n + N].tolist() for n in shown},
                "n_harmonics": 2 * N + 1, "eps": {"superstrate": st.eps_sup.real if isinstance(st.eps_sup, complex) else st.eps_sup,
                                                  "substrate": st.eps_sub.real if isinstance(st.eps_sub, complex) else st.eps_sub}}

    @ctx.router.post("/field")
    def field(req: FieldRequest):
        st = build(req, registry)
        r = solve(st, req.wavelength, req.theta, req.pol, req.n_orders, req.factorization)
        f = fields(st, r, req.wavelength, nx=req.nx, nz_per_layer=max(12, int(60 / max(1, len(st.layers)))) , factorization=req.factorization,
                   pad=0.4 * min(1.0, max(0.3, sum(L.thickness for L in st.layers) / st.period)))
        U = f["U"]
        return {"x": f["x"].tolist(), "z": f["z"].tolist(), "re": U.real.tolist(), "abs": np.abs(U).tolist(), "layer_tops": f["layer_tops"],
                "z_end": f["z_end"], "R": r.R, "T": r.T, "quantity": "E_y" if req.pol == "TE" else "H_y",
                "layers": [{"thickness": L.thickness, "bars": [[a, b] for a, b, _ in L.segments], "eps": L.eps.real if isinstance(L.eps, complex) else L.eps,
                            "bar_eps": [e.real if isinstance(e, complex) else e for *_, e in L.segments]} for L in st.layers], "period": st.period}


def module():
    return Module("rcwa", "Grating and multilayer (RCWA)", "leaf", "photonics", requires=("photonics.materials",),
                  assets=Path(__file__).parent / "static", setup=setup, permission="rcwa.read", icon="chart")
