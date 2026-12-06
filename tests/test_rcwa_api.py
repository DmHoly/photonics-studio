import numpy as np
import pytest
from fastapi.testclient import TestClient
from ukernel import create_app


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    d = tmp_path_factory.mktemp("rc")
    cfg = d / "soft.toml"
    cfg.write_text(f"""[soft]\nname = "t"\n[plugins]\nenabled = ["photonics", "rcwa"]\n[auth]\nenabled = false\n[storage]\npath = '{d}/db.sqlite3'\n""")
    with TestClient(create_app(str(cfg)), headers={"X-UKernel-Request": "1"}) as c:
        yield c


def test_presets_all_solve(client):
    for p in client.get("/api/rcwa/presets").json():
        spec = {**p["spec"], "sweep": {**p["spec"]["sweep"], "n": 5}}
        r = client.post("/api/rcwa/spectrum", json=spec)
        assert r.status_code == 200, (p["id"], r.text)
        d = r.json()
        assert np.allclose(np.array(d["R"]) + np.array(d["T"]), 1, atol=1e-8), p["id"]


def test_fresnel_via_api(client):
    d = client.post("/api/rcwa/spectrum", json={"substrate": "gan", "layers": [], "pol": "TM", "sweep": {"kind": "angle", "min": 0, "max": 80, "n": 9}}).json()
    n = 2.4
    th = np.radians(d["x"])
    cos_t = np.sqrt(1 - np.sin(th) ** 2 / n**2)
    r = (n * np.cos(th) - cos_t) / (n * np.cos(th) + cos_t)          # TM, air -> n
    np.testing.assert_allclose(d["R"], r**2, atol=1e-10)


def test_field_endpoint_and_errors(client):
    spec = {"period": 400, "layers": [{"kind": "grating", "thickness": 200, "material": "air", "bar_material": "gan", "fill": 0.5}], "pol": "TE", "wavelength": 600, "nx": 32}
    f = client.post("/api/rcwa/field", json=spec).json()
    assert np.array(f["abs"]).shape[1] == 32 and f["quantity"] == "E_y" and abs(f["R"] + f["T"] - 1) < 1e-8
    assert client.post("/api/rcwa/spectrum", json={"substrate": "unobtainium"}).status_code == 422
    assert client.post("/api/rcwa/spectrum", json={"sweep": {"kind": "angle", "min": 0, "max": 95, "n": 5}}).status_code == 422
