"""Offline checks for the two staged document locations and the payload guards."""
from hashlib import sha256
import subprocess

from scripts import build_public_site as site


def test_tracking_guards():
    subprocess.run(['node', 'tests/map_visits.cjs'], cwd=site.ROOT, check=True)


def test_visit_asset(tmp_path):
    dest = tmp_path / 'stage'
    site.build_site(dest)
    name = 'web/assets/research-map-visits.js'
    version = sha256((dest / name).read_bytes()).hexdigest()[:16]
    for page, prefix in [('index.html', 'web/'), ('web/index.html', '')]:
        html = (dest / page).read_text()
        assert html.count('research-map-visits.js') == 1
        assert f'async fetchpriority="low" src="{prefix}assets/research-map-visits.js?v={version}"' in html
    assert name not in site.HELPERS
    for page in ['index.html', 'web/methodology.html']:
        assert 'research-map-visits' not in (site.ROOT / page).read_text()
