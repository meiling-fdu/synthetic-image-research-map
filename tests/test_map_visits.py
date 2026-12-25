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
        assert html.count('id="map-views-value"') == 1
        assert html.count('>Map Views</button>') == 1
        assert html.count('research-map-visits.js') == 1
        assert f'async fetchpriority="low" src="{prefix}assets/research-map-visits.js?v={version}"' in html
    assert name not in site.HELPERS
    for page in ['index.html', 'web/methodology.html']:
        assert 'research-map-visits' not in (site.ROOT / page).read_text()


def test_views_are_separate_from_filters():
    page = (site.ROOT / 'web/index.html').read_text()
    assert page.count('id="map-visits"') == 1
    overview = page.split('<div class="dataset-overview">')[1].split('<div class="map-status-row">')[0]
    filtered, cumulative, _ = overview.split('</dl>')
    assert filtered.count('<dd ') == 4 and 'Map Views' not in filtered
    assert 'aria-label="Filtered data overview"' in filtered
    assert 'id="map-views-value"' in cumulative and '>—</dd>' in cumulative
    assert 'aria-describedby="map-views-note">Map Views</button>' in cumulative
    assert 'once per session' not in page
