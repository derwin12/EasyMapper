import json

from fastapi.testclient import TestClient

from seqmapper.main import create_app
from seqmapper.songs import FILE

from test_package_api import make_package


def test_a_songs_changes_are_kept_in_the_show_folder_and_come_back(tmp_path, vendor_xsq, show_dir):
    client = TestClient(create_app())
    pkg = make_package(tmp_path, vendor_xsq, show_dir)

    def open_song():
        sid = client.post("/api/sessions", json={"show_dir": str(show_dir)}).json()["id"]
        client.post(f"/api/sessions/{sid}/sequence", json={"path": str(pkg)})
        return sid, client.post(f"/api/sessions/{sid}/automap").json()

    sid, s = open_song()
    assert s["edits"] == 0
    target = s["targets"][0]["name"]
    source = s["sequence"]["sources"][0]["name"]
    s = client.put(f"/api/sessions/{sid}/mapping", json={"mapping": {**s["mapping"], target: [source]}}).json()
    assert s["edits"] == 1
    kept = json.loads((show_dir / FILE).read_text(encoding="utf-8"))["songs"][pkg.name]["targets"]
    assert kept == {target: [source]}

    sid, s = open_song()                                # opened again: the change comes back
    assert s["edits"] == 1 and s["mapping"][target] == [source]

    s = client.delete(f"/api/sessions/{sid}/edits").json()
    assert s["edits"] == 0 and s["mapping"].get(target) != [source]
    assert "songs" not in json.loads((show_dir / FILE).read_text(encoding="utf-8"))


def test_find_xlights_remembers_the_program_picked(tmp_path, monkeypatch):
    from seqmapper import config
    monkeypatch.delenv("SEQMAPPER_XLIGHTS", raising=False)
    monkeypatch.setattr(config, "_registry_xlights", lambda: [])
    monkeypatch.setattr(config.sys, "platform", "win32")    # a Mac with xLights installed would find it in /Applications
    monkeypatch.setenv("ProgramFiles", str(tmp_path / "none"))
    monkeypatch.setenv("ProgramFiles(x86)", str(tmp_path / "none"))
    client = TestClient(create_app())
    assert client.get("/api/health").json()["xlights"] is None
    assert client.put("/api/xlights", json={"path": str(tmp_path / "notepad.exe")}).status_code == 400
    exe = tmp_path / "Lights" / "xLights.exe"
    exe.parent.mkdir()
    exe.write_bytes(b"")
    assert client.put("/api/xlights", json={"path": str(exe)}).json()["xlights"] == str(exe)
    assert client.get("/api/health").json()["xlights"] == str(exe)      # kept for the next start


def test_a_picked_mac_app_bundle_means_the_program_inside_it(tmp_path, monkeypatch):
    monkeypatch.delenv("SEQMAPPER_XLIGHTS", raising=False)
    app = tmp_path / "xLights.app"
    binary = app / "Contents" / "MacOS" / "xLights"
    binary.parent.mkdir(parents=True)
    binary.write_bytes(b"")
    client = TestClient(create_app())
    assert client.put("/api/xlights", json={"path": str(app)}).json()["xlights"] == str(binary)
    assert client.put("/api/xlights", json={"path": str(tmp_path / "Other.app")}).status_code == 400
