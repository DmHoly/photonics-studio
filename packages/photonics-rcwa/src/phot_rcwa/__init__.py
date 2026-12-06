"""RCWA / Fourier Modal Method for 1D-periodic gratings and multilayers (planar diffraction).

Geometry: period ``period`` along x, layers stacked along z (z increases from the superstrate towards
the substrate), invariant along y. Light is incident from the superstrate in the xz plane at angle
``theta`` from the z axis. Time dependence exp(-i omega t). Lengths share one unit (the wavelength and
the period use the same one); ``k0 = 2 pi / wavelength`` normalises everything.

Polarisations
    TE : E = E_y(x, z) y.  Unknown U = E_y, V = dU/dz'  (z' = k0 z).  Both continuous across z-interfaces.
    TM : H = H_y(x, z) y.  Unknown U = H_y, V = E_x (units of 1/eta0). Both continuous across z-interfaces.

Fourier factorisation (Li 1996, "Laurent" vs "inverse" rules for a lamellar grating with vertical walls)
    TE : only eps multiplies E_y: Laurent rule, matrix [eps].
    TM : eps^-1 multiplies d_x H_y (discontinuous), and D_x = eps E_x: the continuous product needs the
         inverse rule, [eps]^-1 and [eps^-1]^-1.  ``factorization="naive"`` uses the Laurent matrices
         instead, for comparison only.

Assembly: each layer is diagonalised, interface scattering matrices connect the layer modes, the
Redheffer star product chains them. Every exponential is exp(i q d) with Im q >= 0, so nothing grows:
thick layers and evanescent orders are numerically stable (no transfer matrices).
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

__all__ = ["Layer", "Structure", "Result", "solve", "fields", "star"]


# --------------------------------------------------------------------------- structure
@dataclass(frozen=True)
class Layer:
    """A layer of thickness ``thickness``: uniform (``eps``) or a lamellar grating.

    ``segments`` is a tuple of ``(x_start, x_end, eps)`` with x in fractions of the period (0 <= x < 1,
    x_end may exceed 1 to wrap), painted over the background permittivity ``eps``.
    """
    thickness: float
    eps: complex = 1.0
    segments: tuple[tuple[float, float, complex], ...] = ()

    def fourier(self, mmax: int, inverse: bool = False) -> np.ndarray:
        """Fourier coefficients of eps (or 1/eps) for integer orders -mmax..mmax (length 2 mmax + 1)."""
        m = np.arange(-mmax, mmax + 1)
        f = (lambda e: 1.0 / e) if inverse else (lambda e: e)
        out = np.zeros(m.shape, dtype=complex)
        out[mmax] = f(self.eps)
        for x0, x1, e in self.segments:
            d = f(e) - f(self.eps)
            with np.errstate(invalid="ignore", divide="ignore"):
                c = (np.exp(-2j * np.pi * m * x0) - np.exp(-2j * np.pi * m * x1)) / (2j * np.pi * m)
            c[mmax] = x1 - x0
            out += d * c
        return out


@dataclass(frozen=True)
class Structure:
    period: float
    layers: tuple[Layer, ...]
    eps_sup: complex = 1.0           # superstrate (incidence medium), must be lossless
    eps_sub: complex = 1.0           # substrate


@dataclass
class Result:
    orders: np.ndarray               # diffraction orders n = -N..N
    kx: np.ndarray                   # normalised tangential wave vectors kx/k0
    R_orders: np.ndarray             # reflected efficiency per order (propagating only, else 0)
    T_orders: np.ndarray
    r_amp: np.ndarray                # complex amplitudes (reflected into superstrate, transmitted)
    t_amp: np.ndarray
    pol: str
    n_orders: int
    layer_data: list = field(default_factory=list, repr=False)

    @property
    def R(self) -> float:
        return float(self.R_orders.sum())

    @property
    def T(self) -> float:
        return float(self.T_orders.sum())


# --------------------------------------------------------------------------- linear algebra
def _toeplitz(c: np.ndarray, n: int) -> np.ndarray:
    """(2n+1)x(2n+1) matrix T[i, j] = c(i - j) from coefficients of orders -2n..2n."""
    idx = np.arange(-n, n + 1)
    return c[(idx[:, None] - idx[None, :]) + 2 * n]


def _sqrt_decay(x: np.ndarray) -> np.ndarray:
    """sqrt with Im >= 0 (and Re >= 0 on the real axis): forward / decaying branch for exp(+i q z)."""
    q = np.sqrt(x.astype(complex))
    q = np.where(q.imag < 0, -q, q)
    q = np.where((np.abs(q.imag) < 1e-14) & (q.real < 0), -q, q)
    return np.where(np.abs(q) < 1e-9, 1e-9 * (1 + 1j), q)      # Wood anomaly (q = 0) would make the interface singular


def star(A: tuple, B: tuple) -> tuple:
    """Redheffer star product of two scattering matrices (S11, S12, S21, S22), A above B."""
    A11, A12, A21, A22 = A
    B11, B12, B21, B22 = B
    I = np.eye(A11.shape[0])
    D = np.linalg.solve(I - B11 @ A22, np.hstack([B11 @ A21, B12]))
    n = A11.shape[0]
    F1, F2 = D[:, :n], D[:, n:]
    return (A11 + A12 @ F1, A12 @ F2, B21 @ (A21 + A22 @ F1), B22 + B21 @ A22 @ F2)


def _layer_modes(layer: Layer, kx: np.ndarray, pol: str, N: int, factorization: str):
    """Modes of one layer: ``U = W (f e^{iqz'} + b e^{-iq(z'-d')})``, ``V = V1 (f e^{..} - b e^{..})``.

    TE:  (E - Kx^2) W = W q^2,                    V1 = i W q                     (V = dU/dz')
    TM (Li):    [1/eps]^-1 (I - Kx [eps]^-1 Kx) W = W q^2,   V1 = [1/eps] W q
    TM (naive): [eps] (I - Kx [1/eps] Kx) W = W q^2,         V1 = [eps]^-1 W q
    TM (grcwa): [eps] (I - Kx [eps]^-1 Kx) W = W q^2,        V1 = [eps]^-1 W q   (mixed rule used by grcwa)
    from  dU/dz' = i D V  and  dV/dz' = i (I - Kx G Kx) U  with (D, G) = ([1/eps]^-1, [eps]^-1) or ([eps], [1/eps]).
    """
    n = 2 * N + 1
    if not layer.segments:                                    # homogeneous: diagonal, analytic
        e = complex(layer.eps)
        q = _sqrt_decay(e - kx ** 2)
        W = np.eye(n, dtype=complex)
        V1 = 1j * W * q[None, :] if pol == "TE" else W * q[None, :] / e
        return W, q, V1
    E = _toeplitz(layer.fourier(2 * N), N)
    if pol == "TE":
        lam, W = np.linalg.eig(E - np.diag(kx ** 2))
        q = _sqrt_decay(lam)
        return W, q, 1j * W * q[None, :]
    P = _toeplitz(layer.fourier(2 * N, inverse=True), N)       # [1/eps]
    Kx = np.diag(kx)
    I = np.eye(n)
    if factorization == "li":
        D, G, Vmat = np.linalg.inv(P), np.linalg.inv(E), P
    elif factorization == "grcwa":                             # Laurent eps with an inverse [eps]^-1 (as grcwa does)
        D, G, Vmat = E, np.linalg.inv(E), np.linalg.inv(E)
    else:
        D, G, Vmat = E, P, np.linalg.inv(E)
    lam, W = np.linalg.eig(D @ (I - Kx @ G @ Kx))
    q = _sqrt_decay(lam)
    return W, q, (Vmat @ W) * q[None, :]


def _interface(top, bot):
    """Scattering matrix of the interface between layer ``top`` (above) and ``bot`` (below)."""
    Wa, Va = top
    Wb, Vb = bot
    n = Wa.shape[0]
    Ma1 = np.vstack([Wa, Va])
    Ma2 = np.vstack([Wa, -Va])
    Mb1 = np.vstack([Wb, Vb])
    Mb2 = np.vstack([Wb, -Vb])
    left = np.hstack([Ma2, -Mb1])
    right = np.hstack([-Ma1, Mb2])
    S = np.linalg.solve(left, right)                          # [a-; b+] = S [a+; b-]
    return S[:n, :n], S[:n, n:], S[n:, :n], S[n:, n:]


def _prop(q: np.ndarray, d: float, k0: float):
    X = np.diag(np.exp(1j * q * k0 * d))
    Z = np.zeros_like(X)
    return Z, X, X, Z


# --------------------------------------------------------------------------- solver
def solve(structure: Structure, wavelength: float, theta_deg: float = 0.0, pol: str = "TE",
          n_orders: int = 10, factorization: str = "li", keep: bool = False) -> Result:
    """Reflection and transmission efficiencies of every diffraction order.

    ``n_orders`` = N keeps orders -N..N. Efficiencies are power fractions of the incident beam.
    """
    pol = pol.upper()
    if pol not in ("TE", "TM"):
        raise ValueError("pol must be 'TE' or 'TM'")
    if factorization not in ("li", "naive", "grcwa"):
        raise ValueError("factorization must be 'li', 'naive' or 'grcwa'")
    if abs(np.imag(structure.eps_sup)) > 0:
        raise ValueError("the superstrate must be lossless")
    N = n_orders
    n = 2 * N + 1
    k0 = 2 * np.pi / wavelength
    orders = np.arange(-N, N + 1)
    n_sup = np.sqrt(structure.eps_sup.real if isinstance(structure.eps_sup, complex) else structure.eps_sup)
    kx = n_sup * np.sin(np.deg2rad(theta_deg)) - orders * wavelength / structure.period

    ends = (Layer(0.0, structure.eps_sup), Layer(0.0, structure.eps_sub))
    modes = [_layer_modes(L, kx, pol, N, factorization) for L in (ends[0], *structure.layers, ends[1])]
    S = None
    for j in range(len(modes) - 1):
        Wa, qa, Va = modes[j]
        Wb, qb, Vb = modes[j + 1]
        Si = _interface((Wa, Va), (Wb, Vb))
        S = Si if S is None else star(S, Si)
        if j + 1 <= len(structure.layers):                    # propagate through layer j+1 (not the substrate)
            S = star(S, _prop(qb, structure.layers[j].thickness, k0))
    S11, S12, S21, S22 = S
    c_in = np.zeros(n, dtype=complex)
    c_in[N] = 1.0
    # the superstrate/substrate modes are plane waves: amplitudes are the diffracted field coefficients
    r = S11 @ c_in
    t = S21 @ c_in

    q_sup = _sqrt_decay(structure.eps_sup - kx ** 2)
    q_sub = _sqrt_decay(structure.eps_sub - kx ** 2)
    if pol == "TE":
        wr, wt, win = q_sup.real, q_sub.real, q_sup[N].real
    else:
        wr, wt, win = (q_sup / structure.eps_sup).real, (q_sub / structure.eps_sub).real, (q_sup[N] / structure.eps_sup).real
    R = np.abs(r) ** 2 * wr / win
    T = np.abs(t) ** 2 * wt / win
    res = Result(orders, kx, R, T, r, t, pol, N)
    if keep:
        res.layer_data = [modes, structure, wavelength, k0]
    return res


# --------------------------------------------------------------------------- internal fields
def fields(structure: Structure, result: Result, wavelength: float, nx: int = 128, nz_per_layer: int = 40,
           factorization: str = "li", pad: float = 0.5) -> dict:
    """Field map U(x, z) (E_y for TE, H_y for TM) through the whole stack, incident amplitude 1.

    All layer amplitudes are found together from the interface-matching equations (unknowns: forward
    amplitude at each layer's top plane, backward amplitude at its bottom plane), a formulation that only
    contains decaying exponentials. ``pad`` is the thickness of superstrate and substrate shown, in periods.
    Returns x (nx), z (nz) and the complex U of shape (nz, nx); z = 0 is the first interface.
    """
    pol, N = result.pol, result.n_orders
    n = 2 * N + 1
    k0 = 2 * np.pi / wavelength
    kx = result.kx
    layers = [Layer(0.0, structure.eps_sup), *structure.layers, Layer(0.0, structure.eps_sub)]
    modes = [_layer_modes(L, kx, pol, N, factorization) for L in layers]
    K = len(layers)
    X = [np.exp(1j * m[1] * k0 * L.thickness) for m, L in zip(modes, layers, strict=True)]
    f_ = lambda j: slice(2 * j * n, (2 * j + 1) * n)          # noqa: E731
    b_ = lambda j: slice((2 * j + 1) * n, (2 * j + 2) * n)    # noqa: E731
    A = np.zeros((2 * n * K, 2 * n * K), dtype=complex)
    rhs = np.zeros(2 * n * K, dtype=complex)
    row = 0
    for j in range(K - 1):
        (Wa, _, Va), (Wb, _, Vb) = modes[j], modes[j + 1]
        r1, r2 = slice(row, row + n), slice(row + n, row + 2 * n)
        A[r1, f_(j)], A[r1, b_(j)] = Wa * X[j][None, :], Wa
        A[r1, f_(j + 1)], A[r1, b_(j + 1)] = -Wb, -Wb * X[j + 1][None, :]
        A[r2, f_(j)], A[r2, b_(j)] = Va * X[j][None, :], -Va
        A[r2, f_(j + 1)], A[r2, b_(j + 1)] = -Vb, Vb * X[j + 1][None, :]
        row += 2 * n
    A[row:row + n, f_(0)] = np.eye(n)                         # incident beam
    rhs[row + N] = 1.0
    A[row + n:row + 2 * n, b_(K - 1)] = np.eye(n)             # nothing enters from the substrate
    sol = np.linalg.solve(A, rhs)

    xs = np.linspace(0, structure.period, nx, endpoint=False)
    phase = np.exp(1j * k0 * np.outer(kx, xs))
    thick = [pad * structure.period, *[L.thickness for L in structure.layers], pad * structure.period]
    zs, rows, tops, z_start = [], [], [], -pad * structure.period
    for j in range(K):
        W, q, _ = modes[j]
        f, b, d = sol[f_(j)], sol[b_(j)], thick[j]
        if j == 0:                                             # exact boundary data: round-off in evanescent
            f = np.zeros(n, dtype=complex); f[N] = 1.0         # orders would be amplified by the growing exponential
        if j == K - 1:
            b = np.zeros(n, dtype=complex)
        npts = max(nz_per_layer // 2, 2) if j in (0, K - 1) else nz_per_layer
        for zl in np.linspace(0, d, npts, endpoint=False):
            if j == 0:                                         # planes of the first interface sit at the superstrate bottom
                zz = zl - d
                c = f * np.exp(1j * q * k0 * zz) + b * np.exp(-1j * q * k0 * zz)
            else:
                c = f * np.exp(1j * q * k0 * zl) + b * np.exp(-1j * q * k0 * (zl - (0 if j == K - 1 else d)))
            rows.append((W @ c) @ phase)
            zs.append(z_start + zl)
        tops.append(z_start)
        z_start += d
    return {"x": xs, "z": np.array(zs), "U": np.array(rows), "layer_tops": tops, "z_end": z_start}
