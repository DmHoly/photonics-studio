"""Plane Wave Expansion solver for 2D photonic crystals.

Original implementation from Maxwell's equations; see ``docs/THEORY.md`` for the derivation and
the conventions. Independent of any web framework, usable from a script or a notebook.

Units: ``a = 1``, ``c = 1``. Frequencies are reported as ``a / lambda = omega a / (2 pi c)``.
Wave vectors are in rad / a, so the Brillouin zone edge of a square lattice is ``pi``.

Polarisations (fields in the plane of periodicity, propagation in the xy plane, k_z = 0)
    TM : E = E_z(x, y) z.   (-nabla^2) E = (omega/c)^2 eps E                 (generalised Hermitian problem)
    TE : H = H_z(x, y) z.   nabla . (eps^-1 nabla H) = -(omega/c)^2 H        (standard Hermitian problem)
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field

import numpy as np
from phot_geometry import Cell, Lattice
from scipy.linalg import eigh

__all__ = ["PWE", "BandResult", "Gap", "find_gaps", "intersect_gaps", "convergence_study", "full_bz_bands"]

TWO_PI = 2 * np.pi


# --------------------------------------------------------------------------- results
@dataclass
class Gap:
    band: int            # gap between band `band` and `band + 1` (1-based)
    lo: float            # top of the lower band (a/lambda)
    hi: float            # bottom of the upper band
    scope: str           # "path" | "bz" | "common"

    @property
    def mid(self) -> float:
        return 0.5 * (self.lo + self.hi)

    @property
    def width(self) -> float:
        return self.hi - self.lo

    @property
    def relative(self) -> float:
        return self.width / self.mid if self.mid > 0 else 0.0

    def to_dict(self) -> dict:
        return {"band": self.band, "lo": self.lo, "hi": self.hi, "mid": self.mid,
                "width": self.width, "relative": self.relative, "scope": self.scope}


@dataclass
class BandResult:
    freq: np.ndarray                         # (nk, nb) normalised frequency a/lambda
    k: np.ndarray                            # (nk, 2) Cartesian wave vectors, rad / a
    pol: str
    n_plane_waves: int
    seconds: float
    vectors: list[np.ndarray] | None = None  # per k: (N, nb) eigenvectors in the G basis
    gset: "GSet | None" = None


# --------------------------------------------------------------------------- plane-wave basis
@dataclass
class GSet:
    m: np.ndarray        # (N, 2) integer indices
    G: np.ndarray        # (N, 2) Cartesian reciprocal vectors
    mmax: int

    @property
    def n(self) -> int:
        return len(self.m)


def make_gset(lattice: Lattice, harmonics: int) -> GSet:
    """All reciprocal vectors with |G| <= harmonics * min|b| (a circular cutoff, isotropic in k-space).

    ``harmonics = 1`` keeps the first shell (5 plane waves on the square lattice, 7 on the triangular one).
    """
    B = lattice.B
    gmax = harmonics * min(np.linalg.norm(B[0]), np.linalg.norm(B[1])) + 1e-9
    span = int(np.ceil(gmax / min(np.linalg.norm(B[0]), np.linalg.norm(B[1])) * 3)) + 1
    r = np.arange(-span, span + 1)
    M1, M2 = np.meshgrid(r, r, indexing="ij")
    m = np.stack([M1.ravel(), M2.ravel()], 1)
    G = m @ B
    keep = np.hypot(G[:, 0], G[:, 1]) <= gmax
    m, G = m[keep], G[keep]
    order = np.argsort(np.hypot(G[:, 0], G[:, 1]), kind="stable")
    m, G = m[order], G[order]
    return GSet(m, G, int(np.abs(m).max()))


def _toeplitz(table: np.ndarray, gs: GSet) -> np.ndarray:
    """T[i, j] = f(G_i - G_j) from a coefficient table indexed by integer difference."""
    d = gs.m[:, None, :] - gs.m[None, :, :]
    off = (table.shape[0] - 1) // 2
    return table[d[..., 0] + off, d[..., 1] + off]


# --------------------------------------------------------------------------- solver
@dataclass
class PWE:
    """Plane-wave solver for one unit cell.

    Parameters
    ----------
    cell        : geometry and permittivities (real, positive; lossless).
    harmonics   : cutoff radius in units of the shortest reciprocal vector (see :func:`make_gset`).
    fourier     : ``"analytic"`` (exact coefficients of circles/rectangles) or ``"fft"`` (any sampled profile).
    te_rule     : ``"inverse"`` (Ho-Chan-Soukoulis: inverse of the eps Toeplitz matrix, default) or
                  ``"laurent"`` (Fourier coefficients of 1/eps). Only affects TE.
    """
    cell: Cell
    harmonics: int = 8
    fourier: str = "analytic"
    te_rule: str = "inverse"
    _cache: dict = field(default_factory=dict, repr=False)

    def __post_init__(self) -> None:
        if self.fourier not in ("analytic", "fft"):
            raise ValueError("fourier must be 'analytic' or 'fft'")
        if self.te_rule not in ("inverse", "laurent"):
            raise ValueError("te_rule must be 'inverse' or 'laurent'")
        eps = [self.cell.eps_bg] + [e for _, e in self.cell.inclusions]
        if min(eps) <= 0:
            raise ValueError("permittivities must be positive (lossless dielectrics)")
        self.gset = make_gset(self.cell.lattice, self.harmonics)

    # -- operators -----------------------------------------------------------------
    def _table(self, inverse: bool) -> np.ndarray:
        tf = (lambda e: 1.0 / e) if inverse else (lambda e: e)
        mm = 2 * self.gset.mmax
        if self.fourier == "analytic":
            return self.cell.fourier_table(mm, tf)
        return self.cell.fft_table(mm, tf)

    def eps_matrix(self) -> np.ndarray:
        if "eps" not in self._cache:
            self._cache["eps"] = _toeplitz(self._table(False), self.gset)
        return self._cache["eps"]

    def eta_matrix(self) -> np.ndarray:
        """Matrix representing multiplication by 1/eps in the TE operator."""
        if "eta" not in self._cache:
            if self.te_rule == "inverse":
                self._cache["eta"] = np.linalg.inv(self.eps_matrix())
            else:
                self._cache["eta"] = _toeplitz(self._table(True), self.gset)
        return self._cache["eta"]

    # -- eigenproblem ------------------------------------------------------------------
    def solve(self, k_cart: np.ndarray, pol: str = "TM", n_bands: int = 8, vectors: bool = False) -> BandResult:
        """Bands at the given Cartesian wave vectors (rad / a). Returns frequencies a/lambda, ascending."""
        pol = pol.upper()
        if pol not in ("TE", "TM"):
            raise ValueError("pol must be 'TE' or 'TM'")
        k_cart = np.atleast_2d(np.asarray(k_cart, dtype=float))
        N = self.gset.n
        nb = min(n_bands, N)
        t0 = time.perf_counter()
        freq = np.empty((len(k_cart), nb))
        vecs: list[np.ndarray] = []
        eps = self.eps_matrix() if pol == "TM" else None
        eta = self.eta_matrix() if pol == "TE" else None
        for i, k in enumerate(k_cart):
            kg = k[None, :] + self.gset.G                      # (N, 2) = k + G
            if pol == "TM":
                A = np.diag(np.einsum("ij,ij->i", kg, kg)).astype(complex)
                w, v = eigh(A, eps, subset_by_index=[0, nb - 1])
            else:
                K = kg[:, 0, None] * eta * kg[None, :, 0] + kg[:, 1, None] * eta * kg[None, :, 1]
                K = 0.5 * (K + K.conj().T)                      # remove round-off asymmetry
                w, v = eigh(K, subset_by_index=[0, nb - 1])
            freq[i] = np.sqrt(np.clip(w, 0.0, None)) / TWO_PI
            if vectors:
                vecs.append(v)
        return BandResult(freq, k_cart, pol, N, time.perf_counter() - t0, vecs if vectors else None, self.gset)

    def band_structure(self, pol: str = "TM", n_bands: int = 8, n_per_segment: int = 20,
                       path: list[str] | None = None, vectors: bool = False):
        kp = self.cell.lattice.k_path(path, n_per_segment)
        return kp, self.solve(kp.cart, pol, n_bands, vectors)

    # -- fields -----------------------------------------------------------------------
    def field(self, result: BandResult, ik: int, band: int, n: int = 64) -> dict:
        """Bloch mode (k index ``ik``, 0-based band) on an ``n x n`` fractional grid of the unit cell.

        Returns the scalar field (E_z for TM, H_z for TE) as ``Re[exp(i k.r) u(r)]`` with the global
        phase chosen to maximise the real part, plus ``|psi|^2``. Degenerate modes are arbitrary
        orthonormal combinations: any phase/mixing is physically equivalent.
        """
        if result.vectors is None:
            raise ValueError("solve(..., vectors=True) is required")
        c = result.vectors[ik][:, band]
        m = self.gset.m
        U = np.zeros((n, n), dtype=complex)
        U[m[:, 0] % n, m[:, 1] % n] = c
        u = np.fft.ifft2(U) * U.size                           # sum_G c_G exp(i G.r) at fractional points
        f = (np.arange(n)) / n
        F1, F2 = np.meshgrid(f, f, indexing="ij")
        r = np.stack([F1, F2], -1) @ self.cell.lattice.A
        psi = np.exp(1j * (r @ result.k[ik])) * u
        phase = 0.5 * np.angle(np.sum(psi ** 2))
        psi *= np.exp(-1j * phase)
        scale = np.abs(psi.real).max() or 1.0
        return {"re": (psi.real / scale), "intensity": np.abs(psi) ** 2 / (np.abs(psi) ** 2).max(),
                "freq": float(result.freq[ik, band]), "n": n}

    def eps_map(self, n: int = 64) -> np.ndarray:
        return self.cell.raster(n, n)


# --------------------------------------------------------------------------- analysis
def find_gaps(freq: np.ndarray, scope: str = "path", min_rel: float = 1e-4) -> list[Gap]:
    """Gaps between consecutive bands over all sampled k: ``max(band n) < min(band n+1)``.

    The last computed band is skipped: its upper neighbour was not computed.
    ``scope`` records how the k-points were chosen (it does not change the arithmetic).
    """
    hi = freq.max(axis=0)
    lo = freq.min(axis=0)
    gaps = []
    for n in range(freq.shape[1] - 1):
        if lo[n + 1] > hi[n]:
            g = Gap(n + 1, float(hi[n]), float(lo[n + 1]), scope)
            if g.relative >= min_rel:
                gaps.append(g)
    return gaps


def intersect_gaps(a: list[Gap], b: list[Gap]) -> list[Gap]:
    """Frequency ranges lying in a gap of both lists (e.g. TE and TM): the in-plane complete gap."""
    out = []
    for g in a:
        for h in b:
            lo, hi = max(g.lo, h.lo), min(g.hi, h.hi)
            if hi > lo:
                out.append(Gap(g.band, lo, hi, "common"))
    return out


def full_bz_bands(pwe: PWE, pol: str, n_bands: int, n_sub: int = 8,
                  extra_frac: np.ndarray | None = None) -> tuple[np.ndarray, BandResult]:
    """Bands sampled over the irreducible Brillouin zone: a necessary basis for a *complete* gap claim.

    Returns ``(frac_k, result)``. A finite sample can only miss band extrema between samples, so the
    resulting gaps are upper bounds: refine ``n_sub`` to tighten them. ``extra_frac`` adds k-points
    (e.g. a high-symmetry path) so that the zone sample always contains them.
    """
    fk = pwe.cell.lattice.irreducible_samples(n_sub)
    if extra_frac is not None:
        fk = np.vstack([fk, extra_frac])
    return fk, pwe.solve(pwe.cell.lattice.frac_to_cart_k(fk), pol, n_bands)


def convergence_study(cell: Cell, pol: str, k_cart: np.ndarray, harmonics: list[int], n_bands: int = 6, **kw) -> dict:
    """Frequencies versus plane-wave cutoff at one wave vector; error relative to the largest cutoff."""
    rows = []
    for h in harmonics:
        p = PWE(cell, harmonics=h, **kw)
        r = p.solve(k_cart, pol, n_bands)
        rows.append({"harmonics": h, "n_plane_waves": r.n_plane_waves, "freq": r.freq[0].tolist(), "seconds": r.seconds})
    ref = np.array(rows[-1]["freq"])
    for row in rows:
        f = np.array(row["freq"])
        row["rel_error"] = (np.abs(f - ref) / np.maximum(ref, 1e-6)).tolist()
    return {"pol": pol, "rows": rows}
