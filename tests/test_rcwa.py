"""RCWA 1D tests against analytic results (Airy thin film, Fresnel), conservation and symmetry."""
import numpy as np
import pytest
from phot_rcwa import Layer, Structure, fields, solve


def airy_R(eps_f, d, lam, th, pol, n1=1.0, n3=1.5):
    n2 = np.sqrt(eps_f); k0 = 2 * np.pi / lam
    s = n1 * np.sin(np.radians(th)); c1 = n1 * np.cos(np.radians(th)); c2 = np.sqrt(n2**2 - s**2 + 0j); c3 = np.sqrt(n3**2 - s**2)
    if pol == "TE":
        r12, r23 = (c1 - c2) / (c1 + c2), (c2 - c3) / (c2 + c3)
    else:
        r12 = (c1 / n1**2 - c2 / n2**2) / (c1 / n1**2 + c2 / n2**2)
        r23 = (c2 / n2**2 - c3 / n3**2) / (c2 / n2**2 + c3 / n3**2)
    ph = np.exp(2j * k0 * c2 * d)
    return abs((r12 + r23 * ph) / (1 + r12 * r23 * ph)) ** 2


@pytest.mark.parametrize("pol", ["TE", "TM"])
@pytest.mark.parametrize("theta", [0.0, 30.0, 60.0])
def test_thin_film_matches_airy(pol, theta):
    r = solve(Structure(1.0, (Layer(0.3, 4.0),), 1.0, 2.25), 0.8, theta, pol, 4)
    assert abs(r.R - airy_R(4.0, 0.3, 0.8, theta, pol)) < 1e-12
    assert abs(r.R + r.T - 1) < 1e-12


@pytest.mark.parametrize("pol", ["TE", "TM"])
def test_fresnel_interface_and_brewster(pol):
    th = np.degrees(np.arctan(1.5))
    r = solve(Structure(1.0, (), 1.0, 2.25), 0.7, th, pol, 2)
    assert abs(r.R) < 1e-12 if pol == "TM" else r.R > 0.1


def test_total_internal_reflection_and_thick_evanescent_layer_is_stable():
    """A very thick lossless layer beyond the critical angle: R = 1, no overflow (stable assembly)."""
    st = Structure(2.25, (Layer(50.0, 1.0),), 2.25, 2.25)
    r = solve(st, 1.0, 60.0, "TE", 3)
    assert abs(r.R - 1) < 1e-9 and r.T < 1e-9


GRATING = Structure(1.0, (Layer(0.6, 1.0, ((0.25, 0.65, 12.0),)), Layer(0.4, 2.25)), 1.0, 2.25)


@pytest.mark.parametrize("pol", ["TE", "TM"])
@pytest.mark.parametrize("theta", [0.0, 25.0, 50.0])
def test_energy_conservation_for_a_grating(pol, theta):
    r = solve(GRATING, 0.9, theta, pol, 12)
    assert abs(r.R + r.T - 1) < 1e-9


@pytest.mark.parametrize("pol", ["TE", "TM"])
def test_symmetric_grating_has_symmetric_orders_at_normal_incidence(pol):
    st = Structure(1.0, (Layer(0.5, 1.0, ((0.3, 0.7, 6.0),)),), 1.0, 2.25)
    r = solve(st, 0.8, 0.0, pol, 8)
    N = r.n_orders
    np.testing.assert_allclose(r.T_orders[N + 1:], r.T_orders[:N][::-1], atol=1e-10)
    np.testing.assert_allclose(r.R_orders[N + 1:], r.R_orders[:N][::-1], atol=1e-10)


@pytest.mark.parametrize("pol", ["TE", "TM"])
def test_mirror_symmetry(pol):
    st = Structure(1.0, (Layer(0.5, 1.0, ((0.1, 0.45, 6.0),)),), 1.0, 2.25)
    mir = Structure(1.0, (Layer(0.5, 1.0, ((0.55, 0.9, 6.0),)),), 1.0, 2.25)      # x -> 1 - x
    a, b = solve(st, 0.8, 20.0, pol, 10), solve(mir, 0.8, -20.0, pol, 10)
    assert abs(a.R - b.R) < 1e-10 and abs(a.T - b.T) < 1e-10


def test_uniform_grating_layer_equals_uniform_layer():
    """A 'grating' layer whose segment has the background permittivity must equal the plain layer."""
    a = solve(Structure(1.0, (Layer(0.4, 3.0, ((0.2, 0.6, 3.0),)),), 1.0, 2.25), 0.8, 15.0, "TM", 6)
    b = solve(Structure(1.0, (Layer(0.4, 3.0),), 1.0, 2.25), 0.8, 15.0, "TM", 6)
    assert abs(a.R - b.R) < 1e-10


def test_tm_li_rule_converges_faster_than_naive():
    st = Structure(1.0, (Layer(0.5, 1.0, ((0.25, 0.75, 12.0),)),), 1.0, 1.0)
    ref = solve(st, 1.1, 10.0, "TM", 80).T
    err = lambda fac, n: abs(solve(st, 1.1, 10.0, "TM", n, fac).T - ref)    # noqa: E731
    assert err("li", 10) < 0.2 * err("naive", 10)


def test_field_in_superstrate_matches_reflected_amplitudes():
    r = solve(GRATING, 0.9, 20.0, "TE", 8)
    f = fields(GRATING, r, 0.9, nx=16, nz_per_layer=10, pad=0.5)
    k0 = 2 * np.pi / 0.9
    q = np.sqrt(1.0 - r.kx**2 + 0j); q = np.where(q.imag < 0, -q, q)
    x = f["x"]; z = f["z"][0]                                  # first sample, in the superstrate (z < 0)
    ref = np.exp(1j * k0 * (r.kx[8] * x + q[8] * z))
    for n in range(17):
        ref = ref + r.r_amp[n] * np.exp(1j * k0 * (r.kx[n] * x - q[n] * z))
    ref = ref - np.exp(1j * k0 * (r.kx[8] * x + q[8] * z)) * 0       # (incident already included once)
    np.testing.assert_allclose(f["U"][0], ref, atol=1e-8)


def test_fields_are_continuous_across_interfaces():
    r = solve(GRATING, 0.9, 0.0, "TE", 20)
    f = fields(GRATING, r, 0.9, nx=64, nz_per_layer=400)
    U = f["U"]
    jumps = np.abs(np.diff(U, axis=0)).max(axis=1)
    assert jumps.max() < 0.5       # no tearing at the interfaces (steps between 400-point samples are small)
