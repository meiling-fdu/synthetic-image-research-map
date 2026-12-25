"""Offline checks for the public performance successor and its staging boundary."""
from base64 import b64encode
from hashlib import sha256
from pathlib import Path

import pytest

from scripts.build_public_site import PUBLIC_FILES
from scripts.version_public_assets import WEB, versioned_html
from tests.seven_paper_candidate_endpoint import verify


def test_frontend_assets_are_current_and_allowlisted():
    visits = "web/assets/research-map-visits.js"
    legacy = [name for name in PUBLIC_FILES if name != visits]
    assert len(legacy) == len(set(legacy)) == 32
    assert sha256("\n".join(legacy).encode()).hexdigest() == (
        "8e9511065ec8616948d3d762abf98395875b1396c89faac664932bd301cc1fec")
    assert PUBLIC_FILES.count(visits) == 1
    for name in ("index.html", "methodology.html"):
        html = (WEB / name).read_text()
        assert versioned_html(html) == html
        assert "cdn.jsdelivr.net" not in html
    home = (WEB / "index.html").read_text()
    for name in ("leaflet.css", "leaflet.js"):
        path = "vendor/leaflet-1.9.4/" + name
        assert path in home and "web/" + path in PUBLIC_FILES
        assert "sha256-" + b64encode(sha256((WEB / path).read_bytes()).digest()).decode() in home
    for width in (96, 216):
        path = f"assets/mark-{width}.webp"
        assert path in home and "web/" + path in PUBLIC_FILES
        raw = (WEB / path).read_bytes()
        assert raw[8:12] == b"WEBP" and len(raw) < 60000
    assert home.index("fetch(url") < home.index('href="style.css')
    assert "https://tile.openstreetmap.org/{z}/{x}/{y}.png" in (WEB / "app.js").read_text()


@pytest.mark.parametrize("name", ["web/app.js", "scripts/build_public_site.py",
                                  "web/index.html", "web/assets/research-map-visits.js",
                                  "web/style.css", "web/methodology.html", "tests/map_visits.cjs",
                                  "tests/test_map_visits.py", "tests/test_frontend_performance.py",
                                  "web/vendor/leaflet-1.9.4/leaflet.css"])
def test_unapproved_performance_edits_rejected(name, monkeypatch):
    read = Path.read_bytes
    target = WEB.parent / name
    monkeypatch.setattr(Path, "read_bytes", lambda path: read(path) + (b" " if path == target else b""))
    with pytest.raises(AssertionError, match="Unauthorized current change"):
        verify(WEB.parent)
