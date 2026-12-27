"""Checks PWA manifest and safe routing for web assets."""
import json
from pathlib import Path
from PIL import Image

BASE = Path(__file__).resolve().parents[1]
WEB = BASE / "web"

def test_manifest():
    m=json.loads((WEB / "manifest.webmanifest").read_text(encoding="utf-8"))
    assert m["id"] == m["start_url"] == m["scope"] == "/"
    assert m["display"] == "standalone"
    assert m["name"] == "LibreGED NG : Web"
    for icon in m["icons"]:
        assert icon["src"].startswith("/assets/")
        path=WEB / icon["src"].lstrip("/")
        with Image.open(path) as im:
            assert im.size == tuple(map(int,icon["sizes"].split("x")))

def test_server_serves_manifest():
    server=(BASE / "server.py").read_text(encoding="utf-8")
    assert ".webmanifest" in server
    assert "application/manifest+json" in server
    assert '<link rel="manifest" href="/manifest.webmanifest">' in (WEB / "index.html").read_text()
