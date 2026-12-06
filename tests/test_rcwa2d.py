"""2D vectorial RCWA: consistency with the 1D solver, symmetries, conservation."""
import numpy as np
import pytest
from phot_geometry import Cell, Rectangle, pillar_cell, square, triangular
from phot_rcwa import Layer, Structure, solve
from phot_rcwa.rcwa2d import Layer2D, Structure2D, field_slice, solve2d

LAT = np.eye(2)


@pytest.mark.parametrize("theta,phi", [(0, 0), (30, 0), (30, 40), (60, 123)])
def test_homogeneous_slab_equals_1d_for_both_polarisations(theta, phi):
    st2 = Structure2D(LAT, (Layer2D(0.3, 4.0),), 1.0, 2.25)
    st1 = Structure(1.0, (Layer(0.3, 4.0),), 1.0, 2.25)
    s = solve2d(st2, 0.8, theta, phi, 0, 1, cutoff=1.5)
    p = solve2d(st2, 0.8, theta, phi, 1, 0, cutoff=1.5)
    assert abs(s.R - solve(st1, 0.8, theta, "TE", 2).R) < 1e-12
    assert abs(p.R - solve(st1, 0.8, theta, "TM", 2).R) < 1e-12
    assert abs(s.R + s.T - 1) < 1e-12


def test_mixed_polarisation_of_a_slab_is_the_weighted_sum():
    st = Structure2D(LAT, (Layer2D(0.3, 4.0),), 1.0, 2.25)
    r = solve2d(st, 0.8, 30, 0, 0.6, 0.8j, cutoff=1.5)
    rs, rp = solve2d(st, 0.8, 30, 0, 0, 1, cutoff=1.5).R, solve2d(st, 0.8, 30, 0, 1, 0, cutoff=1.5).R
    assert abs(r.R - (0.36 * rp + 0.64 * rs)) < 1e-12


@pytest.mark.parametrize("pol", ["s", "p"])
def test_lamellar_grating_equals_1d_solver_with_the_same_factorisation(pol):
    """A rectangle spanning the whole y period is a 1D grating: 2D (s, p) = 1D (TE, TM with the grcwa rule)."""
    cell = Cell(square(), 1.0, ((Rectangle(0.4, 1.0), 6.0),))
    st2 = Structure2D(LAT, (Layer2D(0.5, 1.0, cell),), 1.0, 2.25)
    st1 = Structure(1.0, (Layer(0.5, 1.0, ((0.3, 0.7, 6.0),)),), 1.0, 2.25)
    r2 = solve2d(st2, 0.9, 20, 0, 1 if pol == "p" else 0, 1 if pol == "s" else 0, cutoff=4)
    r1 = solve(st1, 0.9, 20, "TM" if pol == "p" else "TE", 4, "grcwa")
    assert abs(r2.R - r1.R) < 1e-6 and abs(r2.T - r1.T) < 1e-6


def test_energy_conservation_and_c4_symmetry_for_a_pillar_array():
    st = Structure2D(LAT, (Layer2D(0.5, 1.0, pillar_cell(square(), 0.3, 6.0)),), 1.0, 2.25)
    a = solve2d(st, 0.9, 25, 0, 0, 1, cutoff=4)
    assert abs(a.R + a.T - 1) < 1e-10
    b = solve2d(st, 0.9, 25, 90, 0, 1, cutoff=4)                # rotate the plane of incidence by 90 degrees
    assert abs(a.R - b.R) < 1e-9 and abs(a.T - b.T) < 1e-9
    n = solve2d(st, 0.9, 0, 0, 0, 1, cutoff=4); m = solve2d(st, 0.9, 0, 0, 1, 0, cutoff=4)
    assert abs(n.R - m.R) < 1e-9                                 # normal incidence: s and p equivalent on a C4 lattice


def test_triangular_lattice_conserves_energy_and_has_six_fold_symmetry():
    lat = triangular().A
    st = Structure2D(lat, (Layer2D(0.4, 1.0, pillar_cell(triangular(), 0.25, 5.0)),), 1.0, 1.5)
    a = solve2d(st, 0.8, 20, 0, 0, 1, cutoff=4)
    b = solve2d(st, 0.8, 20, 60, 0, 1, cutoff=4)
    assert abs(a.R + a.T - 1) < 1e-10 and abs(a.R - b.R) < 1e-8


def test_field_slice_is_finite_and_has_the_unit_cell_shape():
    st = Structure2D(LAT, (Layer2D(0.5, 1.0, pillar_cell(square(), 0.3, 6.0)),), 1.0, 2.25)
    r = solve2d(st, 0.9, 0, 0, 0, 1, cutoff=3, keep=True)
    f = field_slice(r, 0, 0.25, 0.9, nxy=24)
    assert f["intensity"].shape == (24, 24) and np.isfinite(f["intensity"]).all() and f["intensity"].max() > 0
