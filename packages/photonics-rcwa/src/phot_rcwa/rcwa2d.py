"""Vectorial RCWA for structures periodic in x and y and stratified along z.

Conventions as in ``phot_rcwa`` (1D): z increases from the superstrate to the substrate, exp(-i omega t),
lengths share one unit, ``k0 = 2 pi / wavelength``, ``z' = k0 z``, fields normalised with ``h = eta0 H``.
The in-plane lattice is any 2D lattice (rows of ``lattice`` = a1, a2); harmonics are ``G = m1 b1 + m2 b2``.

Equations (u = [Ex; Ey], h = [hx; hy], Kx, Ky = diag(k_t / k0)), derived by eliminating Ez and hz::

    u' = i A h,   A = [[ Kx E^-1 Ky,   I - Kx E^-1 Kx],
                       [-(I - Ky E^-1 Ky), -Ky E^-1 Kx]]
    h' = i B u,   B = [[-Kx Ky, -(E - Kx^2)],
                       [ E - Ky^2,  Ky Kx ]]

``E`` is the Toeplitz (Laurent) matrix of epsilon for the tangential products and ``E^-1`` its matrix
inverse for the Ez = D_z / eps relation (the inverse rule). This is the same factorisation as grcwa's
default and is exact only to the extent that Laurent's rule is acceptable for the tangential products:
for high-contrast, non-separable profiles convergence in the number of harmonics is slow. The modes are
the eigenvectors of A B (eigenvalues q^2); layers are joined by scattering matrices (stable).
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from phot_geometry import Cell

from . import _interface, _prop, _sqrt_decay, star

__all__ = ["Layer2D", "Structure2D", "Result2D", "solve2d", "field_slice"]


@dataclass(frozen=True)
class Layer2D:
    """A layer: uniform (``eps``) or patterned (``cell``: a ``phot_geometry.Cell``; its own ``eps_bg`` and inclusions)."""
    thickness: float
    eps: complex = 1.0
    cell: Cell | None = None


@dataclass(frozen=True)
class Structure2D:
    lattice: np.ndarray            # 2x2, rows a1, a2, same length unit as the wavelength
    layers: tuple[Layer2D, ...]
    eps_sup: float = 1.0
    eps_sub: float = 1.0


@dataclass
class Result2D:
    orders: np.ndarray             # (n, 2) integer (m1, m2)
    kt: np.ndarray                 # (n, 2) k_t / k0
    R_orders: np.ndarray
    T_orders: np.ndarray
    r_amp: np.ndarray              # complex (2n,) reflected [Ex; Ey]
    t_amp: np.ndarray
    n_harmonics: int
    _state: dict

    @property
    def R(self) -> float:
        return float(self.R_orders.sum())

    @property
    def T(self) -> float:
        return float(self.T_orders.sum())


def harmonics(lattice: np.ndarray, cutoff: float) -> tuple[np.ndarray, np.ndarray]:
    """All (m1, m2) with |G| <= cutoff * 2pi / sqrt(area) (a circular truncation, ordered by |G|)."""
    B = 2 * np.pi * np.linalg.inv(lattice).T
    gmax = cutoff * 2 * np.pi / np.sqrt(abs(np.linalg.det(lattice)))
    span = int(np.ceil(gmax / min(np.linalg.norm(B[0]), np.linalg.norm(B[1])))) + 2
    r = np.arange(-span, span + 1)
    m = np.stack(np.meshgrid(r, r, indexing="ij"), -1).reshape(-1, 2)
    G = m @ B
    keep = np.hypot(G[:, 0], G[:, 1]) <= gmax + 1e-9
    m, G = m[keep], G[keep]
    o = np.argsort(np.hypot(G[:, 0], G[:, 1]), kind="stable")
    return m[o], G[o]


def _conv(cell: Cell, m: np.ndarray) -> np.ndarray:
    mmax = int(np.abs(m).max())
    tab = cell.fourier_table(2 * mmax)
    d = m[:, None, :] - m[None, :, :]
    return tab[d[..., 0] + 2 * mmax, d[..., 1] + 2 * mmax]


def _AB(E: np.ndarray, Kx: np.ndarray, Ky: np.ndarray):
    n = E.shape[0]
    I = np.eye(n)
    Ei = np.linalg.inv(E)
    A = np.block([[Kx @ Ei @ Ky, I - Kx @ Ei @ Kx], [-(I - Ky @ Ei @ Ky), -Ky @ Ei @ Kx]])
    B = np.block([[-Kx @ Ky, -(E - Kx @ Kx)], [E - Ky @ Ky, Ky @ Kx]])
    return A, B


def _modes(layer: Layer2D, Kx: np.ndarray, Ky: np.ndarray, m: np.ndarray):
    n = len(m)
    kxy2 = np.diag(Kx) ** 2 + np.diag(Ky) ** 2
    if layer.cell is None:                                     # homogeneous: plane waves, analytic
        e = complex(layer.eps)
        A, _ = _AB(e * np.eye(n), Kx, Ky)
        q1 = _sqrt_decay(e - kxy2)
        q = np.concatenate([q1, q1])
        W = np.eye(2 * n, dtype=complex)
        return W, q, np.linalg.solve(A, W * q[None, :])
    E = _conv(layer.cell, m)
    A, B = _AB(E, Kx, Ky)
    lam, W = np.linalg.eig(A @ B)
    q = _sqrt_decay(lam)
    return W, q, np.linalg.solve(A, W * q[None, :])


def _flux(u: np.ndarray, h: np.ndarray) -> float:
    """Total z-flux Re(Ex hy* - Ey hx*) summed over orders (u, h stacked as [x; y])."""
    return float(_flux_per_order(u, h, len(u) // 2).sum())


def solve2d(structure: Structure2D, wavelength: float, theta_deg: float = 0.0, phi_deg: float = 0.0,
            p_amp: complex = 0.0, s_amp: complex = 1.0, cutoff: float = 3.0, keep: bool = False) -> Result2D:
    """Reflection and transmission per diffraction order for a plane wave (p/s amplitudes at angles theta, phi).

    ``cutoff`` sets the truncation radius in units of the shortest-reciprocal-vector scale
    ``2 pi / sqrt(area)``; the number of harmonics grows like cutoff**2.
    """
    k0 = 2 * np.pi / wavelength
    m, G = harmonics(structure.lattice, cutoff)
    n = len(m)
    th, ph = np.radians(theta_deg), np.radians(phi_deg)
    n1 = np.sqrt(structure.eps_sup)
    kin = n1 * np.sin(th) * np.array([np.cos(ph), np.sin(ph)])
    kt = kin[None, :] + G / k0
    Kx, Ky = np.diag(kt[:, 0]), np.diag(kt[:, 1])

    sup, sub = Layer2D(0.0, structure.eps_sup), Layer2D(0.0, structure.eps_sub)
    modes = [_modes(L, Kx, Ky, m) for L in (sup, *structure.layers, sub)]
    S = None
    for j in range(len(modes) - 1):
        Si = _interface((modes[j][0], modes[j][2]), (modes[j + 1][0], modes[j + 1][2]))
        S = Si if S is None else star(S, Si)
        if j < len(structure.layers):
            S = star(S, _prop(modes[j + 1][1], structure.layers[j].thickness, k0))
    S11, _, S21, _ = S

    i0 = int(np.where((m == 0).all(1))[0][0])
    s_hat = np.array([-np.sin(ph), np.cos(ph)])
    p_hat = np.cos(th) * np.array([np.cos(ph), np.sin(ph)])
    e_in = p_amp * p_hat + s_amp * s_hat                      # tangential E of the incident wave
    c_in = np.zeros(2 * n, dtype=complex)
    c_in[i0], c_in[n + i0] = e_in
    r, t = S11 @ c_in, S21 @ c_in

    Wsup, qsup, Vsup = modes[0]
    Wsub, qsub, Vsub = modes[-1]
    p_in = _flux(Wsup @ c_in, Vsup @ c_in)
    # reflected wave: u = W r, h = -V r (backward) ; transmitted: u = W t, h = V t
    fr = _flux_per_order(Wsup @ r, -Vsup @ r, n)
    ft = _flux_per_order(Wsub @ t, Vsub @ t, n)
    R_orders = -fr / p_in
    T_orders = ft / p_in
    # evanescent orders carry no net flux; tiny negative values are round-off
    R_orders = np.where(qsup[:n].real > 1e-9, R_orders, 0.0)
    T_orders = np.where(qsub[:n].real > 1e-9, T_orders, 0.0)
    state = {"modes": modes, "k0": k0, "structure": structure, "m": m, "Kx": Kx, "Ky": Ky, "kt": kt, "c_in": c_in} if keep else {}
    return Result2D(m, kt, R_orders, T_orders, r, t, n, state)


def _flux_per_order(u: np.ndarray, h: np.ndarray, n: int) -> np.ndarray:
    """Per-order z-flux Re(Ex hy* - Ey hx*)."""
    return (u[:n] * h[n:].conj() - u[n:] * h[:n].conj()).real


def field_slice(result: Result2D, layer: int, depth: float, wavelength: float, nxy: int = 64) -> dict:
    """|E|^2 and E components over one unit cell at ``depth`` below the top of layer ``layer`` (0-based).

    Requires ``solve2d(..., keep=True)``. Amplitudes are found from the stable all-layers linear system.
    """
    st = result._state
    if not st:
        raise ValueError("call solve2d(..., keep=True)")
    modes, k0, structure, m, Kx, Ky = st["modes"], st["k0"], st["structure"], st["m"], st["Kx"], st["Ky"]
    n = len(m)
    K = len(modes)
    layers = [Layer2D(0.0, structure.eps_sup), *structure.layers, Layer2D(0.0, structure.eps_sub)]
    X = [np.exp(1j * md[1] * k0 * L.thickness) for md, L in zip(modes, layers, strict=True)]
    nn = 2 * n
    f_ = lambda j: slice(2 * j * nn, (2 * j + 1) * nn)         # noqa: E731
    b_ = lambda j: slice((2 * j + 1) * nn, (2 * j + 2) * nn)   # noqa: E731
    A = np.zeros((2 * nn * K, 2 * nn * K), dtype=complex)
    rhs = np.zeros(2 * nn * K, dtype=complex)
    row = 0
    for j in range(K - 1):
        (Wa, _, Va), (Wb, _, Vb) = modes[j], modes[j + 1]
        r1, r2 = slice(row, row + nn), slice(row + nn, row + 2 * nn)
        A[r1, f_(j)], A[r1, b_(j)] = Wa * X[j][None, :], Wa
        A[r1, f_(j + 1)], A[r1, b_(j + 1)] = -Wb, -Wb * X[j + 1][None, :]
        A[r2, f_(j)], A[r2, b_(j)] = Va * X[j][None, :], -Va
        A[r2, f_(j + 1)], A[r2, b_(j + 1)] = -Vb, Vb * X[j + 1][None, :]
        row += 2 * nn
    A[row:row + nn, f_(0)] = np.eye(nn)
    rhs[row:row + nn] = st["c_in"]
    A[row + nn:row + 2 * nn, b_(K - 1)] = np.eye(nn)
    sol = np.linalg.solve(A, rhs)
    j = layer + 1
    W, q, V = modes[j]
    d = layers[j].thickness
    z = float(np.clip(depth, 0, d))
    c = sol[f_(j)] * np.exp(1j * q * k0 * z) + sol[b_(j)] * np.exp(-1j * q * k0 * (z - d))
    cb = sol[f_(j)] * np.exp(1j * q * k0 * z) - sol[b_(j)] * np.exp(-1j * q * k0 * (z - d))
    u, h = W @ c, V @ cb
    L = layers[j]
    E = _conv(L.cell, m) if L.cell is not None else complex(L.eps) * np.eye(n)
    Ez = np.linalg.solve(E, Ky @ h[:n] - Kx @ h[n:])
    lat = structure.lattice
    f = np.arange(nxy) / nxy
    F1, F2 = np.meshgrid(f, f, indexing="ij")
    phase = np.exp(2j * np.pi * (np.einsum("n,ij->nij", m[:, 0], F1) + np.einsum("n,ij->nij", m[:, 1], F2)))
    kin = st["kt"][int(np.where((m == 0).all(1))[0][0])]
    xy = np.stack([F1, F2], -1) @ lat
    bloch = np.exp(1j * k0 * (xy @ kin))
    comp = [np.tensordot(v, phase, axes=(0, 0)) * bloch for v in (u[:n], u[n:], Ez)]
    I2 = sum(np.abs(c) ** 2 for c in comp)
    return {"xy": xy, "Ex": comp[0], "Ey": comp[1], "Ez": comp[2], "intensity": I2}
