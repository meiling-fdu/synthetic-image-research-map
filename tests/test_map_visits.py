"""Offline checks for the two staged document locations and the payload guards."""
from hashlib import sha256
import subprocess

import pytest
from pathlib import Path
from tests import seven_paper_candidate_endpoint as endpoint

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
        assert html.count('>Map visits:</button>') == 1
        assert html.count('research-map-visits.js') == 1
        assert f'async fetchpriority="low" src="{prefix}assets/research-map-visits.js?v={version}"' in html
    assert name not in site.HELPERS
    for page in ['index.html', 'web/methodology.html']:
        assert 'research-map-visits' not in (site.ROOT / page).read_text()


def test_views_are_separate_from_filters():
    page = (site.ROOT / 'web/index.html').read_text()
    assert page.count('id="map-visits"') == 1
    overview = page.split('<div class="dataset-overview">')[1].split('<div class="map-status-row">')[0]
    assert overview.count('<dd ') == 4 and 'map-visits' not in overview
    assert 'aria-label="Filtered data overview"' in overview
    header = page.split('<div class="header-repository-block">')[1].split('</div>')[0]
    assert header.index('GitHub Repository') < header.index('Maintained by Meiling Li')
    assert header.index('id="data-updated"') < header.index('id="map-visits"')
    assert 'Last updated: <time id="data-updated-time"></time>\n        </p>\n        <p id="map-visits"' in header
    assert 'class="header-data-updated map-visits" hidden' in header
    assert 'aria-describedby="map-views-note">Map visits:</button>' in header
    assert 'id="map-views-value" aria-live="polite" aria-atomic="true">—</span>' in header
    assert 'including repeat loads; not unique people or session-deduplicated visits' in header
    assert 'once per session' not in page
    methodology = (site.ROOT / 'web/methodology.html').read_text()
    assert 'Reloading or reopening counts again' in methodology
    assert 'independent of the personal homepage statistics' in methodology

@pytest.mark.parametrize('name', [
    'web/index.html', 'web/style.css', 'web/methodology.html',
    'web/assets/research-map-visits.js', 'tests/map_visits.cjs',
    'tests/test_map_visits.py', 'tests/seven_paper_candidate_endpoint.py',
])
def test_header_successor_rejects_changed_bytes(monkeypatch, name):
    target = site.ROOT / name
    read = Path.read_bytes
    def corrupt(path):
        value = read(path)
        return value + b' ' if path == target else value
    monkeypatch.setattr(Path, 'read_bytes', corrupt)
    with pytest.raises(AssertionError):
        endpoint.verify_visits_successor(site.ROOT)
