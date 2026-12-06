"""Periodic 2D geometry: lattices, unit-cell motifs, Brillouin zone, Fourier coefficients.

Conventions (used by every solver in this repository)
-----------------------------------------------------
* Lengths are in units of the lattice constant ``a`` (``a = 1``).
* Direct lattice vectors ``a1, a2`` are rows of ``Lattice.A``; reciprocal vectors
  satisfy ``b_i . a_j = 2 pi delta_ij`` (the 2 pi is included).
* A real-space point is ``r = f1 a1 + f2 a2`` with fractional coordinates ``f``.
  A reciprocal vector is ``G = m1 b1 + m2 b2`` with integer ``m``.
* Fourier series: ``f(r) = sum_G f_G exp(i G . r)``, ``f_G = (1/A) int_cell f exp(-i G . r) d2r``.
* Unit-cell motifs are centred on the origin. Motifs must not overlap.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Sequence

import numpy as np
from scipy.spatial import Voronoi
from scipy.special import j1

SQRT3 = np.sqrt(3.0)


def _identity(e: float) -> float:
    return e


# --------------------------------------------------------------------------- lattices
@dataclass(frozen=True)
class Lattice:
    kind: str                       # "square" | "rectangular" | "triangular"
    A: np.ndarray                   # rows a1, a2 (2x2)

    @property
    def B(self) -> np.ndarray:      # rows b1, b2, with the 2 pi included
        return 2 * np.pi * np.linalg.inv(self.A).T

    @property
    def area(self) -> float:
        return float(abs(np.linalg.det(self.A)))

    def frac_to_cart_k(self, f: np.ndarray) -> np.ndarray:
        return np.atleast_2d(f) @ self.B

    def frac_to_cart_r(self, f: np.ndarray) -> np.ndarray:
        return np.atleast_2d(f) @ self.A

    # -- Brillouin zone -------------------------------------------------------------
    def brillouin_polygon(self) -> np.ndarray:
        """Vertices (counter-clockwise) of the first Brillouin zone (Wigner-Seitz cell of the reciprocal lattice)."""
        idx = np.array([(i, j) for i in range(-2, 3) for j in range(-2, 3)])
        pts = idx @ self.B
        vor = Voronoi(pts)
        origin = int(np.where((idx == 0).all(1))[0][0])
        v = vor.vertices[vor.regions[vor.point_region[origin]]]
        return v[np.argsort(np.arctan2(v[:, 1], v[:, 0]))]

    # -- high-symmetry paths --------------------------------------------------------
    def high_symmetry(self) -> dict[str, tuple[float, float]]:
        """High-symmetry points in fractional reciprocal coordinates."""
        if self.kind == "triangular":
            return {"Γ": (0.0, 0.0), "M": (0.5, 0.0), "K": (2 / 3, 1 / 3)}
        if self.kind == "rectangular":
            return {"Γ": (0.0, 0.0), "X": (0.5, 0.0), "S": (0.5, 0.5), "Y": (0.0, 0.5)}
        return {"Γ": (0.0, 0.0), "X": (0.5, 0.0), "M": (0.5, 0.5)}

    def default_path(self) -> list[str]:
        return {"triangular": ["Γ", "M", "K", "Γ"],
                "rectangular": ["Γ", "X", "S", "Y", "Γ"]}.get(self.kind, ["Γ", "X", "M", "Γ"])

    def k_path(self, labels: Sequence[str] | None = None, n_per_segment: int = 20) -> "KPath":
        labels = list(labels or self.default_path())
        hs = self.high_symmetry()
        pts = np.array([hs[lab] for lab in labels])
        fr, xs, ticks = [], [], []
        x0 = 0.0
        for s in range(len(pts) - 1):
            p, q = pts[s], pts[s + 1]
            t = np.linspace(0, 1, n_per_segment + 1)
            if s < len(pts) - 2:
                t = t[:-1]                      # the next segment starts at this endpoint
            fr.append(p + np.outer(t, q - p))
            d = float(np.linalg.norm((q - p) @ self.B))
            xs.append(x0 + t * d)
            ticks.append((x0, labels[s]))
            x0 += d
        ticks.append((x0, labels[-1]))
        frac = np.vstack(fr)
        return KPath(frac, frac @ self.B, np.concatenate(xs), ticks, labels)

    def irreducible_samples(self, n: int) -> np.ndarray:
        """Fractional k-points covering the irreducible Brillouin zone (n subdivisions per edge)."""
        if self.kind == "triangular":                       # triangle Γ M K
            M, K = np.array([0.5, 0.0]), np.array([2 / 3, 1 / 3])
            pts = [i / n * M + j / n * K for i in range(n + 1) for j in range(n + 1 - i)]
        elif self.kind == "square":                         # triangle Γ X M
            pts = [(i / (2 * n), j / (2 * n)) for i in range(n + 1) for j in range(i + 1)]
        else:                                               # rectangle: one quarter of the cell
            pts = [(i / (2 * n), j / (2 * n)) for i in range(n + 1) for j in range(n + 1)]
        return np.array(pts, dtype=float)


@dataclass(frozen=True)
class KPath:
    frac: np.ndarray
    cart: np.ndarray
    x: np.ndarray                   # cumulative distance in reciprocal space (rad / a)
    ticks: list[tuple[float, str]]
    labels: list[str]


def square(a: float = 1.0) -> Lattice:
    return Lattice("square", np.array([[a, 0.0], [0.0, a]]))


def rectangular(a: float = 1.0, ratio: float = 1.5) -> Lattice:
    """Rectangular lattice with sides a and ratio*a."""
    return Lattice("rectangular", np.array([[a, 0.0], [0.0, a * ratio]]))


def triangular(a: float = 1.0) -> Lattice:
    return Lattice("triangular", a * np.array([[1.0, 0.0], [0.5, SQRT3 / 2]]))


def make_lattice(kind: str, ratio: float = 1.5) -> Lattice:
    if kind == "square":
        return square()
    if kind == "rectangular":
        return rectangular(ratio=ratio)
    if kind in ("triangular", "hexagonal"):
        return triangular()
    raise ValueError(f"unknown lattice {kind!r}")


# --------------------------------------------------------------------------- motifs
@dataclass(frozen=True)
class Circle:
    radius: float
    center: tuple[float, float] = (0.0, 0.0)

    def area(self) -> float:
        return float(np.pi * self.radius ** 2)

    def ft(self, G: np.ndarray, cell_area: float) -> np.ndarray:
        """(1/A) * integral of the disc indicator times exp(-i G.r); G has shape (..., 2)."""
        x = np.hypot(G[..., 0], G[..., 1]) * self.radius
        f = self.area() / cell_area
        out = np.full(x.shape, f, dtype=complex)
        nz = x > 1e-12
        out[nz] = f * 2.0 * j1(x[nz]) / x[nz]
        return out * np.exp(-1j * (G @ np.array(self.center)))

    def contains(self, xy: np.ndarray) -> np.ndarray:
        return (xy[..., 0] - self.center[0]) ** 2 + (xy[..., 1] - self.center[1]) ** 2 <= self.radius ** 2


@dataclass(frozen=True)
class Rectangle:
    """Axis-aligned (Cartesian) rectangle of size width x height."""
    width: float
    height: float
    center: tuple[float, float] = (0.0, 0.0)

    def area(self) -> float:
        return float(self.width * self.height)

    def ft(self, G: np.ndarray, cell_area: float) -> np.ndarray:
        # numpy sinc(x) = sin(pi x) / (pi x)
        out = (self.area() / cell_area) * np.sinc(G[..., 0] * self.width / (2 * np.pi)) \
            * np.sinc(G[..., 1] * self.height / (2 * np.pi))
        return out * np.exp(-1j * (G @ np.array(self.center)))

    def contains(self, xy: np.ndarray) -> np.ndarray:
        return (np.abs(xy[..., 0] - self.center[0]) <= self.width / 2) \
            & (np.abs(xy[..., 1] - self.center[1]) <= self.height / 2)


Shape = Circle | Rectangle


@dataclass(frozen=True)
class Cell:
    """A unit cell: a background permittivity and non-overlapping inclusions."""
    lattice: Lattice
    eps_bg: float
    inclusions: tuple[tuple[Shape, float], ...] = field(default_factory=tuple)   # (shape, permittivity)

    # -- analytic Fourier coefficients ------------------------------------------------
    def fourier_table(self, mmax: int, transform: Callable[[float], float] = _identity) -> np.ndarray:
        """Coefficients f_G for all integer m in [-mmax, mmax]^2, shape (2mmax+1, 2mmax+1).

        ``transform`` is applied to the permittivity values first (identity for eps, ``1/e`` for the
        inverse permittivity). This is exact because the profile is piecewise constant.
        """
        m = np.arange(-mmax, mmax + 1)
        M1, M2 = np.meshgrid(m, m, indexing="ij")
        G = M1[..., None] * self.lattice.B[0] + M2[..., None] * self.lattice.B[1]
        tab = np.zeros(M1.shape, dtype=complex)
        tab[mmax, mmax] += transform(self.eps_bg)
        for shape, eps in self.inclusions:
            tab += (transform(eps) - transform(self.eps_bg)) * shape.ft(G, self.lattice.area)
        return tab

    # -- rasterisation and FFT coefficients ---------------------------------------------
    def coverage(self, n1: int, n2: int, subsample: int = 4) -> list[np.ndarray]:
        """Anti-aliased area fraction of every inclusion on an n1 x n2 fractional grid (pixel i centred on i/n1)."""
        s = subsample
        f1 = (np.arange(n1 * s) + 0.5) / (n1 * s) - 0.5 / n1     # pixel i is centred on i/n1
        f2 = (np.arange(n2 * s) + 0.5) / (n2 * s) - 0.5 / n2
        F1, F2 = np.meshgrid(f1, f2, indexing="ij")
        out = []
        for shape, _ in self.inclusions:
            hit = np.zeros(F1.shape, dtype=bool)
            for d1 in (-1, 0, 1):                       # periodic images: shapes may cross the cell edge
                for d2 in (-1, 0, 1):
                    xy = np.stack([F1 + d1, F2 + d2], -1) @ self.lattice.A
                    hit |= shape.contains(xy)
            out.append(hit.reshape(n1, s, n2, s).mean(axis=(1, 3)))
        return out

    def raster(self, n1: int, n2: int, transform: Callable[[float], float] = _identity, subsample: int = 4) -> np.ndarray:
        """Permittivity (or transformed permittivity) map on the fractional grid (i/n1, j/n2)."""
        grid = np.full((n1, n2), transform(self.eps_bg), dtype=float)
        for cov, (_, eps) in zip(self.coverage(n1, n2, subsample), self.inclusions, strict=False):
            grid += (transform(eps) - transform(self.eps_bg)) * cov
        return grid

    def fft_table(self, mmax: int, transform: Callable[[float], float] = _identity,
                  oversample: int = 4, subsample: int = 4) -> np.ndarray:
        """Same output as :meth:`fourier_table`, computed from a sampled map (works for arbitrary profiles)."""
        n = (2 * mmax + 1) * oversample
        return fourier_table_from_grid(self.raster(n, n, transform, subsample), mmax)

    def fill_factor(self) -> float:
        return sum(s.area() for s, _ in self.inclusions) / self.lattice.area


def fourier_table_from_grid(grid: np.ndarray, mmax: int) -> np.ndarray:
    """Fourier coefficients of any periodic map sampled at fractional points (i/n1, j/n2).

    Pixel (i, j) is centred on the fractional point (i/n1, j/n2); the pixel box filter attenuates
    harmonic m by sinc(m/n), which is negligible for n >= 4 (2 mmax + 1).
    """
    n1, n2 = grid.shape
    if min(n1, n2) < 2 * mmax + 1:
        raise ValueError("grid too coarse for the requested harmonics")
    F = np.fft.fft2(grid) / grid.size
    return F[np.ix_(np.arange(-mmax, mmax + 1) % n1, np.arange(-mmax, mmax + 1) % n2)]


# --------------------------------------------------------------------------- convenience builders
def radius_from_fill(lattice: Lattice, fill: float) -> float:
    return float(np.sqrt(fill * lattice.area / np.pi))


def pillar_cell(lattice: Lattice, radius: float, eps_rod: float, eps_bg: float = 1.0, shape: str = "circle",
                width: float | None = None, height: float | None = None) -> Cell:
    """Dielectric rods in a background (air by default)."""
    return Cell(lattice, eps_bg, ((_shape(shape, radius, width, height), eps_rod),))


def hole_cell(lattice: Lattice, radius: float, eps_matrix: float, eps_hole: float = 1.0, shape: str = "circle",
              width: float | None = None, height: float | None = None) -> Cell:
    """Holes (air by default) in a dielectric matrix."""
    return Cell(lattice, eps_matrix, ((_shape(shape, radius, width, height), eps_hole),))


def _shape(kind: str, radius: float, width: float | None, height: float | None) -> Shape:
    if kind == "circle":
        return Circle(radius)
    if kind == "rectangle":
        return Rectangle(width if width is not None else 2 * radius, height if height is not None else 2 * radius)
    raise ValueError(f"unknown shape {kind!r}")
