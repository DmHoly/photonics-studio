import numpy as np
import pytest
from fastapi.testclient import TestClient
from ukernel import create_app


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    d = tmp_path_factory.mktemp("p3")
    cfg = d / "soft.toml"
    cfg.write_text(f"""[soft]\nname = "t"\n[plugins]\nenabled = ["photonics", "pwe3d"]\n[auth]\nenabled = false\n[storage]\npath = '{d}/db.sqlite3'\n""")
    with TestClient(create_app(str(cfg)), headers={"X-UKernel-Request": "1"}) as c:
        yield c


def test_presets_run(client):
    for p in client.get("/api/pwe3d/presets").json():
        r = client.post("/api/pwe3d/bands", json={**p["spec"], "cutoff": 2.0, "n_per_segment": 2})
        assert r.status_code == 200, (p["id"], r.text)
        d = r.json()
        assert np.array(d["freq"]).shape[0] == p["spec"]["n_bands"] and d["x"] == sorted(d["x"])


def test_diamond_preset_shows_a_gap_between_bands_2_and_3(client):
    p = client.get("/api/pwe3d/presets").json()[0]
    d = client.post("/api/pwe3d/bands", json={**p["spec"], "cutoff": 3.0, "n_per_segment": 4}).json()
    assert any(g["band"] == 2 and g["relative"] > 0.1 for g in d["gaps"])


def test_validation_and_field(client):
    assert client.post("/api/pwe3d/bands", json={"radius": 0.6}).status_code == 422     # overlapping spheres
    assert client.post("/api/pwe3d/bands", json={"cutoff": 40}).status_code == 422
    f = client.post("/api/pwe3d/field", json={"cutoff": 2.0, "n_per_segment": 2, "k_index": 1, "band": 2}).json()
    assert np.array(f["intensity"]).shape == (56, 56) and abs(np.max(f["intensity"]) - 1) < 1e-12
    assert client.post("/api/pwe3d/field", json={"k_index": 999}).status_code == 422
