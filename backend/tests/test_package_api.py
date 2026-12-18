import zipfile

import pytest
from fastapi.testclient import TestClient

from seqmapper.main import create_app
from seqmapper.package import open_package
from seqmapper.render import stage_show


def make_package(tmp_path, vendor_xsq, show_dir):
    pkg = tmp_path / "vendor.xsqz"
    with zipfile.ZipFile(pkg, "w") as zf:
        zf.write(show_dir / "xlights_rgbeffects.xml", "Vendor Show/xlights_rgbeffects.xml")
        zf.write(vendor_xsq, "Vendor Show/Sequences/Song/Song.xsq")
        zf.writestr("Vendor Show/Sequences/Song/Song.mp3", b"not really audio")
    return pkg


def test_package_root_is_vendor_show(tmp_path, vendor_xsq, show_dir):
    pkg = open_package(make_package(tmp_path, vendor_xsq, show_dir), tmp_path / "x")
    assert pkg.extracted and pkg.root.name == "Vendor Show"
    assert pkg.xsq.name == "Song.xsq"


def test_stage_puts_user_layout_in_package_root(tmp_path, vendor_xsq, show_dir):
    pkg = open_package(make_package(tmp_path, vendor_xsq, show_dir), tmp_path / "x")
    stage = stage_show(show_dir, pkg, tmp_path / "stage")
    assert stage.show_dir == pkg.root
    assert (pkg.root / "vendor_xlights_rgbeffects.xml").is_file()
    assert (pkg.root / "xlights_networks.xml").is_file()


def test_zip_slip_rejected(tmp_path):
    bad = tmp_path / "bad.zip"
    with zipfile.ZipFile(bad, "w") as zf:
        zf.writestr("../evil.xsq", "<x/>")
    with pytest.raises(ValueError):
        open_package(bad, tmp_path / "x")


def test_api_flow_without_render(show_dir, vendor_xsq, tmp_path):
    client = TestClient(create_app())
    s = client.post("/api/sessions", json={"show_dir": str(show_dir)}).json()
    sid = s["id"]
    s = client.post(f"/api/sessions/{sid}/sequence", json={"path": str(vendor_xsq)}).json()
    assert {x["name"] for x in s["sequence"]["sources"]} == {"Arches", "MegaTree", "MegaTree/Star", "Matrix"}
    s = client.post(f"/api/sessions/{sid}/automap").json()
    assert s["mapping"]["Mega Tree"] == ["MegaTree"]
    r = client.put(f"/api/sessions/{sid}/mapping", json={"mapping": {"Not A Model": "Arches"}})
    assert r.status_code == 400
    s = client.put(f"/api/sessions/{sid}/mapping", json={"mapping": {"Matrix Left": "Matrix"}}).json()
    assert s["mapping"] == {"Matrix Left": ["Matrix"]}
    assert client.get(f"/api/sessions/{sid}/xmap").status_code == 200
    s = client.put(f"/api/sessions/{sid}/mapping", json={"mapping": {"Mega Tree/Star Ring": "MegaTree/Star"}}).json()
    assert s["mapping"] == {"Mega Tree/Star Ring": ["MegaTree/Star"]}
    r = client.put(f"/api/sessions/{sid}/mapping", json={"mapping": {"Mega Tree/Nope": "MegaTree/Star"}})
    assert r.status_code == 400


def test_a_failed_request_names_the_sequence_and_layout(show_dir, vendor_xsq, monkeypatch, capsys):
    from seqmapper.session import Session

    def broken(self, hints=None):
        raise ZeroDivisionError("division by zero")
    monkeypatch.setattr(Session, "run_automap", broken)
    client = TestClient(create_app(), raise_server_exceptions=False)
    sid = client.post("/api/sessions", json={"show_dir": str(show_dir)}).json()["id"]
    client.post(f"/api/sessions/{sid}/sequence", json={"path": str(vendor_xsq)})
    res = client.post(f"/api/sessions/{sid}/automap")
    assert res.status_code == 500
    detail, log = res.json()["detail"], capsys.readouterr().out
    for text in ("ZeroDivisionError", vendor_xsq.name, str(show_dir), "EasyMapper"):
        assert text in detail and text in log                   # on the page and in the log


def test_mac_sessions_live_in_the_show_folder_and_old_ones_are_cleared(tmp_path):
    import os
    import time
    from seqmapper.session import IN_SHOW, sessions_dir
    root = sessions_dir(tmp_path, mac=True)
    assert root == tmp_path / IN_SHOW / "sessions"      # xLights, sandboxed on a Mac, can read the show folder
    old, new = root / "old", root / "new"
    old.mkdir(), new.mkdir()
    os.utime(old, (time.time() - 2 * 86400,) * 2)
    sessions_dir(tmp_path, mac=True)
    assert not old.exists() and new.exists()
    assert sessions_dir(tmp_path, mac=False) != root
