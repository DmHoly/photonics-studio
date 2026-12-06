import numpy as np
import pytest
from fastapi.testclient import TestClient
from ukernel import create_app


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    d = tmp_path_factory.mktemp("np")
    cfg = d / "soft.toml"
    cfg.write_text(f"""[soft]\nname = "t"\n[plugins]\nenabled = ["photonics", "nanopillars"]\n[auth]\nenabled = false\n[storage]\npath = '{d}/db.sqlite3'\n""")
    with TestClient(create_app(str(cfg)), headers={"X-UKernel-Request": "1"}) as c:
        yield c


def test_presets_conserve_energy(client):
    for p in client.get("/api/nanopillars/presets").json():
        spec = {**p["spec"], "sweep": {**p["spec"]["sweep"], "n": 3}, "cutoff": 3}
        r = client.post("/api/nanopillars/spectrum", json=spec)
        assert r.status_code == 200, (p["id"], r.text)
        d = r.json()
        assert np.allclose(np.array(d["R"]) + np.array(d["T"]), 1, atol=1e-8), p["id"]


def test_field_and_validation_errors(client):
    f = client.post("/api/nanopillars/field", json={"wavelength": 500, "cutoff": 3, "grid": 24}).json()
    assert np.array(f["intensity"]).shape == (24, 24) and abs(max(map(max, f["intensity"])) - 1) < 1e-12
    assert client.post("/api/nanopillars/spectrum", json={"radius": 250, "period": 400}).status_code == 422
    assert client.post("/api/nanopillars/spectrum", json={"cutoff": 50}).status_code == 422


def test_membrane_holes_with_air_both_sides_conserves_energy(client):
    spec = {"motif": "holes", "lattice": "triangular", "period": 300, "radius": 80, "height": 130, "substrate": "air",
            "sweep": {"min": 400, "max": 700, "n": 4}, "cutoff": 3}
    d = client.post("/api/nanopillars/spectrum", json=spec).json()
    assert np.allclose(np.array(d["R"]) + np.array(d["T"]), 1, atol=1e-8)
    assert 0 < min(d["R"]) and max(d["T"]) <= 1 and d["holes"]
