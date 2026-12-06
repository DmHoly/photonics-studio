"""Vectorial 3D Plane Wave Expansion for fully 3D-periodic dielectric structures.

Not to be confused with a photonic membrane (periodic in plane only): that is a different problem
(supercell or RCWA), see the 2D PWE and RCWA solvers.

Formulation (a = 1, c = 1, a/lambda = omega a / 2 pi c): magnetic-field master equation

    curl( eps^-1 curl H ) = (omega/c)^2 H,     div H = 0.

H is expanded on the *transverse* basis  H = sum_{G, l=1,2} h_{G,l} e_l(G) exp(i (k+G).r)  with e_l(G) a real
orthonormal pair perpendicular to k+G. Transversality is therefore exact: no longitudinal (spurious) modes
appear. With q_l(G) = (k+G) x e_l(G) the operator is the Hermitian matrix

    M_{(G l),(G' l')} = eta_{G-G'}  q_l(G) . q_l'(G'),

eta = Fourier coefficients of 1/eps, via the inverse of the eps Toeplitz matrix (``inverse``, default) or
directly (``laurent``). At k+G = 0 the transverse pair is arbitrary and gives zero-frequency modes.
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field

import numpy as np
from scipy.linalg import eigh
from scipy.special import j1

__all__ = ["Lattice3D", "Sphere", "ZCylinder", "Cell3D", "PWE3D", "Bands3D", "simple_cubic", "fcc", "bcc", "diamond_cell"]


# --------------------------------------------------------------------------- lattices
@dataclass(frozen=True)
class Lattice3D:
    kind: str
    A: np.ndarray                                  # rows a1, a2, a3 (units of the cubic lattice constant a)
    points: dict = field(default_factory=dict)     # high-symmetry points, Cartesian, units 2 pi / a
    path: tuple = ()

    @property
    def B(self) -> np.ndarray:
        return 2 * np.pi * np.linalg.inv(self.A).T

    @property
    def volume(self) -> float:
        return float(abs(np.linalg.det(self.A)))

    def k_path(self, n_per_segment: int = 12, labels: tuple | None = None):
        labels = labels or self.path
        pts = [np.array(self.points[l]) * 2 * np.pi for l in labels]
        ks, xs, ticks, x0 = [], [], [], 0.0
        for i in range(len(pts) - 1):
            t = np.linspace(0, 1, n_per_segment + 1)
            if i < len(pts) - 2:
                t = t[:-1]
            ks.append(pts[i] + np.outer(t, pts[i + 1] - pts[i]))
            d = float(np.linalg.norm(pts[i + 1] - pts[i]))
            xs.append(x0 + t * d)
            ticks.append((x0, labels[i]))
            x0 += d
        ticks.append((x0, labels[-1]))
        return np.vstack(ks), np.concatenate(xs), ticks


def simple_cubic() -> Lattice3D:
    return Lattice3D("sc", np.eye(3), {"Γ": (0, 0, 0), "X": (.5, 0, 0), "M": (.5, .5, 0), "R": (.5, .5, .5)}, ("Γ", "X", "M", "R", "Γ"))


def fcc() -> Lattice3D:
    A = np.array([[0, .5, .5], [.5, 0, .5], [.5, .5, 0]])
    pts = {"Γ": (0, 0, 0), "X": (0, 1, 0), "W": (.5, 1, 0), "K": (.75, .75, 0), "L": (.5, .5, .5), "U": (.25, 1, .25)}
    return Lattice3D("fcc", A, pts, ("Γ", "X", "W", "K", "Γ", "L", "U", "W", "L", "K"))


def bcc() -> Lattice3D:
    A = np.array([[-.5, .5, .5], [.5, -.5, .5], [.5, .5, -.5]])
    return Lattice3D("bcc", A, {"Γ": (0, 0, 0), "H": (0, 1, 0), "N": (.5, .5, 0), "P": (.5, .5, .5)}, ("Γ", "H", "N", "Γ", "P", "H"))


# --------------------------------------------------------------------------- shapes
@dataclass(frozen=True)
class Sphere:
    radius: float
    center: tuple = (0.0, 0.0, 0.0)

    def volume(self) -> float:
        return 4 / 3 * np.pi * self.radius**3

    def ft(self, G: np.ndarray, cell_volume: float) -> np.ndarray:
        x = np.linalg.norm(G, axis=-1) * self.radius
        f = self.volume() / cell_volume
        out = np.full(x.shape, f, dtype=complex)
        nz = x > 1e-8
        out[nz] = f * 3 * (np.sin(x[nz]) - x[nz] * np.cos(x[nz])) / x[nz] ** 3
        return out * np.exp(-1j * (G @ np.array(self.center)))


@dataclass(frozen=True)
class ZCylinder:
    """Cylinder along z spanning the whole cell (simple-cubic style lattice with a3 = (0, 0, L))."""
    radius: float
    height: float = 1.0                                  # = a3 length
    center: tuple = (0.0, 0.0, 0.0)

    def volume(self) -> float:
        return np.pi * self.radius**2 * self.height

    def ft(self, G: np.ndarray, cell_volume: float) -> np.ndarray:
        gp = np.hypot(G[..., 0], G[..., 1]) * self.radius
        f = self.volume() / cell_volume
        out = np.full(gp.shape, f, dtype=complex)
        nz = gp > 1e-9
        out[nz] = f * 2 * j1(gp[nz]) / gp[nz]
        out = np.where(np.abs(G[..., 2]) < 1e-9, out, 0.0)
        return out * np.exp(-1j * (G @ np.array(self.center)))


@dataclass(frozen=True)
class Cell3D:
    lattice: Lattice3D
    eps_bg: float
    inclusions: tuple = ()                               # ((shape, eps), ...), non-overlapping

    def fourier_table(self, mmax: int, inverse: bool = False) -> np.ndarray:
        f = (lambda e: 1.0 / e) if inverse else (lambda e: e)
        m = np.arange(-mmax, mmax + 1)
        M = np.stack(np.meshgrid(m, m, m, indexing="ij"), -1)
        G = M @ self.lattice.B
        tab = np.zeros(M.shape[:3], dtype=complex)
        tab[mmax, mmax, mmax] += f(self.eps_bg)
        for shape, eps in self.inclusions:
            tab += (f(eps) - f(self.eps_bg)) * shape.ft(G, self.lattice.volume)
        return tab

    def fill_factor(self) -> float:
        return sum(s.volume() for s, _ in self.inclusions) / self.lattice.volume


def diamond_cell(radius: float, eps_sphere: float, eps_bg: float = 1.0) -> Cell3D:
    """Two spheres per fcc primitive cell at 0 and (1/4, 1/4, 1/4) a: the diamond structure."""
    return Cell3D(fcc(), eps_bg, ((Sphere(radius), eps_sphere), (Sphere(radius, (.25, .25, .25)), eps_sphere)))


# --------------------------------------------------------------------------- solver
@dataclass
class Bands3D:
    freq: np.ndarray
    k: np.ndarray
    n_plane_waves: int
    seconds: float
    vectors: list | None = None


def make_gset(lattice: Lattice3D, cutoff: float):
    """All G with |G| <= cutoff * 2 pi / a (a circular, i.e. spherical, cutoff)."""
    B = lattice.B
    gmax = cutoff * 2 * np.pi + 1e-9
    span = int(np.ceil(gmax / min(np.linalg.norm(b) for b in B) * 2)) + 2
    r = np.arange(-span, span + 1)
    m = np.stack(np.meshgrid(r, r, r, indexing="ij"), -1).reshape(-1, 3)
    G = m @ B
    keep = np.linalg.norm(G, axis=1) <= gmax
    m, G = m[keep], G[keep]
    o = np.argsort(np.linalg.norm(G, axis=1), kind="stable")
    return m[o], G[o]


def _transverse_basis(kg: np.ndarray) -> np.ndarray:
    """(N, 2, 3) real orthonormal vectors perpendicular to each row of kg (arbitrary pair when kg = 0)."""
    n = kg / np.maximum(np.linalg.norm(kg, axis=1, keepdims=True), 1e-300)
    zero = np.linalg.norm(kg, axis=1) < 1e-9
    n[zero] = (0, 0, 1)
    helper = np.where(np.abs(n[:, 2:3]) < 0.9, np.array([[0.0, 0.0, 1.0]]), np.array([[1.0, 0.0, 0.0]]))
    e1 = np.cross(n, helper)
    e1 /= np.linalg.norm(e1, axis=1, keepdims=True)
    e2 = np.cross(n, e1)
    return np.stack([e1, e2], axis=1)


@dataclass
class PWE3D:
    cell: Cell3D
    cutoff: float = 3.0
    eta_rule: str = "inverse"
    _cache: dict = field(default_factory=dict, repr=False)

    def __post_init__(self) -> None:
        if self.eta_rule not in ("inverse", "laurent"):
            raise ValueError("eta_rule must be 'inverse' or 'laurent'")
        self.m, self.G = make_gset(self.cell.lattice, self.cutoff)

    @property
    def n(self) -> int:
        return len(self.m)

    def _toeplitz(self, inverse: bool) -> np.ndarray:
        mmax = int(np.abs(self.m).max())
        tab = self.cell.fourier_table(2 * mmax, inverse)
        d = self.m[:, None, :] - self.m[None, :, :] + 2 * mmax
        return tab[d[..., 0], d[..., 1], d[..., 2]]

    def eta(self) -> np.ndarray:
        if "eta" not in self._cache:
            self._cache["eta"] = np.linalg.inv(self._toeplitz(False)) if self.eta_rule == "inverse" else self._toeplitz(True)
        return self._cache["eta"]

    def solve(self, k_cart: np.ndarray, n_bands: int = 8, vectors: bool = False) -> Bands3D:
        k_cart = np.atleast_2d(k_cart)
        N = self.n
        eta = self.eta()
        t0 = time.perf_counter()
        nb = min(n_bands, 2 * N)
        freq, vecs = np.empty((len(k_cart), nb)), []
        for i, k in enumerate(k_cart):
            kg = k[None, :] + self.G
            e = _transverse_basis(kg)                            # (N, 2, 3)
            q = np.cross(kg[:, None, :], e)                      # (N, 2, 3) = (k+G) x e_l
            Q = q.reshape(2 * N, 3)
            idx = np.repeat(np.arange(N), 2)
            M = (Q @ Q.T) * eta[np.ix_(idx, idx)]                # eta_{G-G'} q_l(G).q_l'(G')
            M = 0.5 * (M + M.conj().T)
            w, v = eigh(M, subset_by_index=[0, nb - 1])
            freq[i] = np.sqrt(np.clip(w, 0, None)) / (2 * np.pi)
            if vectors:
                vecs.append((v, e))
        return Bands3D(freq, k_cart, N, time.perf_counter() - t0, vecs if vectors else None)

    def band_structure(self, n_bands: int = 8, n_per_segment: int = 10, path: tuple | None = None):
        ks, xs, ticks = self.cell.lattice.k_path(n_per_segment, path)
        return ks, xs, ticks, self.solve(ks, n_bands)

    def field_slice(self, bands: Bands3D, ik: int, band: int, axis: int = 2, position: float = 0.0, n: int = 48, extent: float = 1.0) -> dict:
        """|H|^2 and |H_x|... on a plane ``axis = position`` (Cartesian, units of a) over an extent x extent square."""
        v, e = bands.vectors[ik]
        h = v[:, band].reshape(self.n, 2)
        Hvec = np.einsum("nl,nlc->nc", h, e)                     # (N, 3) complex vector amplitude per plane wave
        kg = bands.k[ik][None, :] + self.G
        u = (np.arange(n) / n - 0.5) * extent
        U, V = np.meshgrid(u, u, indexing="ij")
        axes = [i for i in range(3) if i != axis]
        pts = np.zeros((n, n, 3))
        pts[..., axes[0]], pts[..., axes[1]], pts[..., axis] = U, V, position
        ph = np.exp(1j * (pts.reshape(-1, 3) @ kg.T))            # (n*n, N)
        H = (ph @ Hvec).reshape(n, n, 3)
        I = np.sum(np.abs(H) ** 2, -1)
        eps = self.cell.eps_bg + 0 * I
        for shape, e_in in self.cell.inclusions:
            P = pts.reshape(-1, 3)
            inside = np.zeros(len(P), dtype=bool)
            for d in np.ndindex(3, 3, 3):
                shift = (np.array(d) - 1) @ self.cell.lattice.A
                rel = P - shift - np.array(shape.center)
                inside |= (np.sum(rel**2, 1) <= shape.radius**2) if isinstance(shape, Sphere) else (np.sum(rel[:, :2] ** 2, 1) <= shape.radius**2)
            eps = np.where(inside.reshape(n, n), e_in, eps)
        return {"intensity": I / I.max(), "eps": eps, "freq": float(bands.freq[ik, band])}
