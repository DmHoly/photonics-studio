"""3D PWE: analytic and cross-solver checks."""
import numpy as np
import pytest
from phot_geometry import pillar_cell, square
from phot_pwe import PWE, find_gaps
from phot_pwe3d import PWE3D, Cell3D, Sphere, ZCylinder, bcc, diamond_cell, fcc, simple_cubic


@pytest.mark.parametrize("lat", [simple_cubic(), fcc(), bcc()], ids=lambda l: l.kind)
def test_homogeneous_medium(lat):
    p = PWE3D(Cell3D(lat, 5.0), 2.5)
    k = np.array([[0.7, 0.3, 0.1]])
    f = p.solve(k, 12).freq[0]
    B = lat.B
    G = np.array([i * B[0] + j * B[1] + l * B[2] for i in range(-5, 6) for j in range(-5, 6) for l in range(-5, 6)])
    ref = np.sort(np.repeat(np.linalg.norm(k[0] + G, axis=1), 2))[:12] / (2 * np.pi * np.sqrt(5.0))
    np.testing.assert_allclose(f, ref, atol=1e-10)


def test_rods_at_kz_zero_reproduce_the_2d_te_and_tm_bands():
    """Cylinders along z in a simple cubic lattice: the 3D bands at k_z = 0 are the union of 2D TE and TM bands (below any z-folded mode)."""
    r, eps = 0.2, 8.9
    k = np.array([[np.pi, 0.0, 0.0], [np.pi, np.pi, 0.0], [1.0, 0.5, 0.0]])
    p3 = PWE3D(Cell3D(simple_cubic(), 1.0, ((ZCylinder(r), eps),)), 5.0, "inverse")
    f3 = p3.solve(k, 10).freq
    p2 = PWE(pillar_cell(square(), r, eps), 8)
    for i in range(len(k)):
        both = np.sort(np.concatenate([p2.solve(k[i:i + 1, :2], "TE", 6).freq[0], p2.solve(k[i:i + 1, :2], "TM", 6).freq[0]]))
        both = both[both < 0.3]
        np.testing.assert_allclose(f3[i][:len(both)], both, atol=6e-3)


def test_cubic_symmetry_and_time_reversal():
    p = PWE3D(Cell3D(simple_cubic(), 1.0, ((Sphere(0.3), 8.9),)), 3.0)
    k = np.array([[1.1, 0.4, 0.2], [0.4, 0.2, 1.1], [0.2, 1.1, 0.4], [-1.1, -0.4, -0.2], [-1.1, 0.4, 0.2]])
    f = p.solve(k, 8).freq
    for i in (1, 2, 3, 4):
        np.testing.assert_allclose(f[0], f[i], atol=1e-9)


def test_operator_is_hermitian_and_modes_orthonormal():
    p = PWE3D(Cell3D(fcc(), 1.0, ((Sphere(0.25), 6.0),)), 3.0)
    eta = p.eta()
    assert np.abs(eta - eta.conj().T).max() < 1e-10
    b = p.solve(np.array([[1.0, 0.7, 0.2]]), 6, vectors=True)
    v, _ = b.vectors[0]
    np.testing.assert_allclose(v.conj().T @ v, np.eye(6), atol=1e-10)


def test_fields_are_divergence_free():
    p = PWE3D(Cell3D(simple_cubic(), 1.0, ((Sphere(0.3), 8.9),)), 2.5)
    b = p.solve(np.array([[1.0, 0.5, 0.3]]), 5, vectors=True)
    v, e = b.vectors[0]
    kg = b.k[0][None, :] + p.G
    for band in range(5):
        H = np.einsum("nl,nlc->nc", v[:, band].reshape(p.n, 2), e)
        assert np.abs(np.einsum("nc,nc->n", kg, H)).max() < 1e-10


def test_diamond_of_dielectric_spheres_has_the_known_gap():
    """Ho-Chan-Soukoulis: touching eps = 13 spheres on diamond, gap between bands 2 and 3 of roughly 15 percent."""
    p = PWE3D(diamond_cell(np.sqrt(3) / 8, 13.0), 4.0)
    _, _, _, b = p.band_structure(6, 4)
    g = [x for x in find_gaps(b.freq, "path") if x.band == 2]
    assert g and 0.10 < g[0].relative < 0.25


def test_field_slice_shapes():
    p = PWE3D(Cell3D(simple_cubic(), 1.0, ((Sphere(0.3), 8.9),)), 2.5)
    b = p.solve(np.array([[1.0, 0.5, 0.3]]), 4, vectors=True)
    s = p.field_slice(b, 0, 1, axis=2, position=0.0, n=16)
    assert s["intensity"].shape == (16, 16) and abs(s["intensity"].max() - 1) < 1e-12
    assert s["eps"].max() == 8.9
