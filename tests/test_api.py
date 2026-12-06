"""Integration tests: the two plugins composed by the µKernel and exercised through HTTP."""
import numpy as np
import pytest
from fastapi.testclient import TestClient
from ukernel import create_app


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    d = tmp_path_factory.mktemp("studio")
    cfg = d / "soft.toml"
    cfg.write_text(f"""[soft]\nname = "t"\n[plugins]\nenabled = ["photonics", "pwe"]\n[auth]\nenabled = false\n[storage]\npath = '{d}/db.sqlite3'\n""")
    with TestClient(create_app(str(cfg)), headers={"X-UKernel-Request": "1"}) as c:
        yield c


def test_materials_are_flagged_approximate(client):
    mats = {m["id"]: m for m in client.get("/api/photonics/materials").json()}
    assert {"air", "gan", "aln", "ingan", "sio2", "sin", "si", "sapphire"} <= set(mats)
    assert mats["gan"]["status"] == "approximate" and mats["air"]["status"] == "exact"


def test_bands_endpoint_square_pillars(client):
    r = client.post("/api/pwe/bands", json={"cell": {"lattice": "square", "motif": "pillars", "radius": 0.2, "material": "si", "eps_material": 8.9},
                                             "num": {"harmonics": 6, "n_bands": 6, "n_k": 8}})
    assert r.status_code == 200, r.text
    d = r.json()
    tm = np.array(d["pol"]["TM"]["freq"])
    assert tm.shape == (len(d["path"]["x"]), 6)
    assert np.all(np.diff(tm, axis=1) >= -1e-12)
    assert abs(d["cell"]["fill_factor"] - np.pi * 0.04) < 1e-12
    assert [t["label"] for t in d["path"]["ticks"]] == ["Γ", "X", "M", "Γ"]


def test_overlapping_geometry_is_rejected(client):
    r = client.post("/api/pwe/bands", json={"cell": {"lattice": "square", "radius": 0.6}})
    assert r.status_code == 422


def test_field_and_convergence_and_sweep(client):
    cell = {"lattice": "triangular", "motif": "holes", "radius": 0.4, "material": "gan"}
    f = client.post("/api/pwe/field", json={"cell": cell, "pol": "TE", "k_frac": [0.5, 0.0], "band": 1, "grid": 32}).json()
    assert np.array(f["re"]).shape == (32, 32) and f["quantity"] == "H_z"
    c = client.post("/api/pwe/convergence", json={"cell": cell, "pol": "TM", "point": "K", "harmonics": [2, 4, 6]}).json()
    assert len(c["rows"]) == 3 and c["rows"][-1]["rel_error"][0] == 0
    s = client.post("/api/pwe/sweep", json={"cell": cell, "r_min": 0.2, "r_max": 0.4, "steps": 3}).json()
    assert len(s["rows"]) == 3


def test_brillouin_gaps_distinguishes_path_from_zone(client):
    cell = {"lattice": "square", "motif": "pillars", "radius": 0.2, "material": "si", "eps_material": 8.9}
    d = client.post("/api/pwe/brillouin-gaps", json={"cell": cell, "num": {"harmonics": 5, "n_bands": 5, "n_k": 8}, "n_sub": 4}).json()
    for pol in ("TE", "TM"):
        zone = {g["band"]: g for g in d["pol"][pol]["zone_gaps"]}
        for g in d["pol"][pol]["path_gaps"]:           # a zone gap is always contained in the path gap
            if g["band"] in zone:
                assert zone[g["band"]]["lo"] >= g["lo"] - 1e-9 and zone[g["band"]]["hi"] <= g["hi"] + 1e-9
