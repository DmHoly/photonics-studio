"""Optical material registry.

Physics only: no web framework, no solver. A material returns a relative
permittivity (a scalar or a 3x3 tensor) at a given vacuum wavelength.

Honesty rule: every entry carries a ``status``. The built-in constant-index
values are **approximate, indicative** numbers for teaching and for
scale-free band-structure studies. They are not validated experimental
optical data and must not be presented as such.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable

import numpy as np

APPROXIMATE = "approximate"      # indicative constant value, not measured data
SOURCED = "sourced"              # tabulated from a cited measurement (none built in yet)


@dataclass(frozen=True)
class Material:
    id: str
    name: str
    model: str                                   # "constant" | "dispersive" | "absorbing"
    n: float | None = None                       # refractive index (constant models)
    k: float = 0.0                               # extinction coefficient
    status: str = APPROXIMATE
    note: str = ""
    # Optional wavelength-dependent law returning the complex index n + ik (wavelength in um).
    index_fn: Callable[[float], complex] | None = field(default=None, repr=False, compare=False)
    # Principal-axis indices for a diagonal anisotropic tensor (nx, ny, nz); None = isotropic.
    tensor_n: tuple[float, float, float] | None = None

    def index(self, wavelength_um: float | None = None) -> complex:
        if self.index_fn is not None:
            if wavelength_um is None:
                raise ValueError(f"{self.id} is dispersive: a wavelength is required")
            return complex(self.index_fn(wavelength_um))
        assert self.n is not None
        return complex(self.n, self.k)

    def epsilon(self, wavelength_um: float | None = None) -> complex:
        """Scalar relative permittivity (n + ik)^2."""
        return self.index(wavelength_um) ** 2

    def epsilon_tensor(self, wavelength_um: float | None = None) -> np.ndarray:
        """3x3 relative permittivity tensor (diagonal in the lab frame)."""
        if self.tensor_n is None:
            return np.eye(3, dtype=complex) * self.epsilon(wavelength_um)
        return np.diag([n * n for n in self.tensor_n]).astype(complex)

    def to_dict(self) -> dict:
        eps = float(self.epsilon().real) if self.index_fn is None else None
        return {"id": self.id, "name": self.name, "model": self.model, "n": self.n, "k": self.k,
                "epsilon": eps, "status": self.status,
                "note": self.note, "anisotropic": self.tensor_n is not None}


class Registry:
    def __init__(self) -> None:
        self._items: dict[str, Material] = {}

    def register(self, m: Material) -> None:
        if m.id in self._items:
            raise ValueError(f"material {m.id!r} already registered")
        self._items[m.id] = m

    def get(self, mid: str) -> Material:
        try:
            return self._items[mid]
        except KeyError:
            raise KeyError(f"unknown material {mid!r}; known: {sorted(self._items)}") from None

    def all(self) -> list[Material]:
        return list(self._items.values())

    def __contains__(self, mid: str) -> bool:
        return mid in self._items


_NOTE = "Indicative constant index in the visible/near-IR; not validated experimental data."


def default_registry() -> Registry:
    r = Registry()
    for mid, name, n, note in [
        ("air", "Air / vacuum", 1.0, "Exact by definition."),
        ("gan", "GaN", 2.4, _NOTE + " Real GaN is dispersive and weakly birefringent."),
        ("aln", "AlN", 2.15, _NOTE),
        ("ingan", "InGaN", 2.5, _NOTE + " Depends strongly on the indium fraction."),
        ("sio2", "SiO2", 1.46, _NOTE),
        ("sin", "SiN", 2.0, _NOTE + " Depends on deposition (stoichiometry)."),
        ("si", "Silicon", 3.48, "Indicative value near 1.55 um; absorbing in the visible."),
        ("sapphire", "Sapphire", 1.77, _NOTE + " Real sapphire is uniaxial."),
    ]:
        r.register(Material(mid, name, "constant", n=n, status="exact" if mid == "air" else APPROXIMATE, note=note))
    return r


DEFAULT = default_registry()
