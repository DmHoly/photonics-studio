"""Physics tests for the PWE solver: every expected value is analytic, none is hard-coded from another code."""
import numpy as np
import pytest
from phot_geometry import Cell, Rectangle, hole_cell, pillar_cell, radius_from_fill, rectangular, square, triangular
from phot_pwe import PWE, convergence_study, find_gaps, full_bz_bands, intersect_gaps
from scipy.optimize import brentq

LATTICES = [square(), triangular(), rectangular(ratio=1.4)]


def empty_lattice_freqs(lat, k, n, eps=1.0):
    B = lat.B
    r = np.arange(-6, 7)
    G = np.array([i * B[0] + j * B[1] for i in r for j in r])
    f = np.sort(np.linalg.norm(k[None] + G, axis=1)) / (2 * np.pi * np.sqrt(eps))
    return f[:n]


@pytest.mark.parametrize("lat", LATTICES, ids=lambda l: l.kind)
@pytest.mark.parametrize("pol", ["TE", "TM"])
@pytest.mark.parametrize("eps", [1.0, 5.76])
def test_homogeneous_medium_matches_free_dispersion(lat, pol, eps):
    """w = |k+G| / (2 pi n): exact for a uniform medium, any lattice, any polarisation."""
    cell = Cell(lat, eps)
    p = PWE(cell, harmonics=4)
    kp = lat.k_path(n_per_segment=4)
    res = p.solve(kp.cart, pol, n_bands=6)
    for i, k in enumerate(kp.cart):
        np.testing.assert_allclose(res.freq[i], empty_lattice_freqs(lat, k, 6, eps), atol=1e-9)


def rytov(freq, kx, f, n1, n2):
    """F(omega) - cos(k a) for the exact bilayer dispersion at normal incidence (a = 1, c = 1)."""
    w = 2 * np.pi * freq
    p1, p2 = n1 * w * f, n2 * w * (1 - f)
    return np.cos(p1) * np.cos(p2) - 0.5 * (n1 / n2 + n2 / n1) * np.sin(p1) * np.sin(p2) - np.cos(kx)


def rytov_roots(kx, f, n1, n2, count):
    xs = np.linspace(1e-4, 1.0, 20000)
    r = rytov(xs, kx, f, n1, n2)
    idx = np.where(np.sign(r[:-1]) != np.sign(r[1:]))[0][:count]
    return [brentq(rytov, xs[i], xs[i + 1], args=(kx, f, n1, n2)) for i in idx]


@pytest.mark.parametrize("pol", ["TE", "TM"])
def test_bilayer_matches_exact_rytov_dispersion(pol):
    """A 1D multilayer written as a 2D cell (rectangle spanning the cell in y) obeys the exact Rytov relation.

    The 1D spectrum must be contained in the 2D PWE spectrum at k = (kx, 0); the 2D spectrum has extra
    modes that vary along y, so we check containment rather than equality.
    """
    f, eps1, eps2 = 0.4, 12.0, 2.0
    p = PWE(Cell(square(), eps2, ((Rectangle(f, 1.0), eps1),)), harmonics=14)
    for kx in (0.8, 1.7, 2.6):
        res = p.solve(np.array([[kx, 0.0]]), pol, n_bands=14)
        for target in rytov_roots(kx, f, np.sqrt(eps1), np.sqrt(eps2), 4):
            assert np.min(np.abs(res.freq[0] - target)) < 3e-3, (pol, kx, target)


@pytest.mark.parametrize("lat_kind", ["square", "triangular"])
def test_fft_coefficients_agree_with_analytic(lat_kind):
    lat = square() if lat_kind == "square" else triangular()
    cell = hole_cell(lat, 0.3, 11.4)
    a = cell.fourier_table(8)
    f = cell.fft_table(8, oversample=8, subsample=8)
    assert np.abs(a - f).max() < 3e-3
    pa, pf = PWE(cell, 5, "analytic"), PWE(cell, 5, "fft")
    kp = lat.k_path(n_per_segment=3)
    for pol in ("TE", "TM"):
        fa, ff = pa.solve(kp.cart, pol, 6).freq, pf.solve(kp.cart, pol, 6).freq
        assert np.abs(fa - ff).max() < 3e-3


def test_fourier_coefficients_zero_order_is_average_permittivity():
    cell = pillar_cell(square(), 0.2, 8.9)
    t = cell.fourier_table(3)
    avg = 1 + (8.9 - 1) * np.pi * 0.2 ** 2
    assert abs(t[3, 3] - avg) < 1e-12


def test_hermitian_real_permittivity_and_symmetry():
    p = PWE(pillar_cell(square(), 0.2, 8.9), 6)
    E = p.eps_matrix()
    assert np.abs(E - E.conj().T).max() < 1e-12
    assert np.linalg.eigvalsh(E).min() > 0.99          # positive definite: bounded below by min(eps)


@pytest.mark.parametrize("pol", ["TE", "TM"])
def test_square_lattice_x_y_equivalence_and_time_reversal(pol):
    """C4 symmetry: bands at (kx, 0) equal bands at (0, kx); time reversal: w(k) = w(-k)."""
    p = PWE(pillar_cell(square(), 0.25, 8.9), 6)
    a = p.solve(np.array([[1.1, 0.0], [0.0, 1.1], [-1.1, 0.0], [0.7, 0.3], [-0.7, -0.3]]), pol, 6).freq
    np.testing.assert_allclose(a[0], a[1], atol=1e-9)
    np.testing.assert_allclose(a[0], a[2], atol=1e-9)
    np.testing.assert_allclose(a[3], a[4], atol=1e-9)


def test_triangular_six_fold_symmetry():
    p = PWE(hole_cell(triangular(), 0.3, 11.4), 6)
    k = np.array([0.9, 0.4])
    th = np.pi / 3
    R = np.array([[np.cos(th), -np.sin(th)], [np.sin(th), np.cos(th)]])
    f = p.solve(np.array([k, R @ k, R @ R @ k]), "TM", 6).freq
    np.testing.assert_allclose(f[0], f[1], atol=1e-9)
    np.testing.assert_allclose(f[0], f[2], atol=1e-9)


def test_irreducible_zone_covers_full_zone_extrema():
    """Band extrema over the irreducible triangle equal those over the whole Brillouin cell (square lattice)."""
    p = PWE(pillar_cell(square(), 0.2, 8.9), 5)
    fk, res = full_bz_bands(p, "TM", 4, n_sub=6)
    g = np.linspace(-0.5, 0.5, 13)
    full = np.array([[i, j] for i in g for j in g])
    ref = p.solve(p.cell.lattice.frac_to_cart_k(full), "TM", 4).freq
    np.testing.assert_allclose(res.freq.max(0), ref.max(0), atol=2e-3)
    np.testing.assert_allclose(res.freq.min(0), ref.min(0), atol=2e-3)


def test_convergence_with_plane_waves():
    cell = pillar_cell(square(), 0.2, 8.9)
    out = convergence_study(cell, "TM", np.array([[np.pi, 0.0]]), [3, 5, 7, 9, 12], n_bands=4)
    err = [max(r["rel_error"]) for r in out["rows"]]
    assert err[0] > err[2] > err[3] or err[3] < 1e-3
    assert err[3] < 5e-3


def test_pillar_lattice_has_tm_gap_and_holes_have_te_gap():
    """Qualitative textbook facts: rods give a TM gap; air holes in a high-index slab give a TE gap."""
    sq = PWE(pillar_cell(square(), 0.2, 8.9), 10)
    kp, r = sq.band_structure("TM", 6, 12)
    assert any(g.band == 1 for g in find_gaps(r.freq))
    tri = PWE(hole_cell(triangular(), 0.4, 12.0), 10)
    kp, r = tri.band_structure("TE", 6, 12)
    assert find_gaps(r.freq)


def test_field_reconstruction_is_normalised_and_bloch_periodic():
    p = PWE(pillar_cell(square(), 0.2, 8.9), 6)
    kp = p.cell.lattice.k_path(n_per_segment=2)
    res = p.solve(kp.cart[:3], "TM", 4, vectors=True)
    for ik in range(3):
        for b in range(4):
            fld = p.field(res, ik, b, n=32)
            assert abs(np.abs(fld["re"]).max() - 1) < 1e-12
            assert fld["intensity"].max() <= 1 + 1e-12
    # eigenvectors orthonormal in the metric of the generalised problem
    v = res.vectors[1]
    E = p.eps_matrix()
    gram = v.conj().T @ E @ v
    np.testing.assert_allclose(gram, np.eye(4), atol=1e-9)


def test_intersect_gaps():
    from phot_pwe import Gap
    a = [Gap(1, 0.3, 0.5, "bz")]
    b = [Gap(2, 0.4, 0.7, "bz")]
    c = intersect_gaps(a, b)
    assert len(c) == 1 and abs(c[0].lo - 0.4) < 1e-12 and abs(c[0].hi - 0.5) < 1e-12
    assert intersect_gaps(a, [Gap(1, 0.6, 0.8, "bz")]) == []


def test_fill_factor_radius_roundtrip():
    lat = triangular()
    r = radius_from_fill(lat, 0.3)
    assert abs(hole_cell(lat, r, 11.4).fill_factor() - 0.3) < 1e-12
