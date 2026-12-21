"""Both Pages entry points must resolve the same allowlisted release."""
import hashlib
import json
import re
from urllib.parse import urljoin, urlsplit

import pytest

from scripts import build_public_site as site
from scripts.public_runtime import integrity


def test_project_relative_entry_points(tmp_path):
    stage = tmp_path / "site"
    site.build_site(stage)
    project = "https://meiling-fdu.github.io/synthetic-image-research-map/"
    helpers = (stage / "web/helpers.js").read_bytes()
    assert helpers == b"\n;\n".join((site.ROOT / name).read_bytes() for name in site.HELPERS)
    version = hashlib.sha256(helpers).hexdigest()[:16]
    targets = []
    for directory in ("", "web/"):
        page = (stage / directory / "index.html").read_text()
        assert "location.replace" not in page and "<base " not in page
        assert f'rel="canonical" href="{project}web/"' in page
        assert page.count('<script defer fetchpriority="high"') == page.count("<script defer ") == 2
        assert page.index(f'helpers.js?v={version}') < page.index("app.js?v=")
        assert f'integrity="{integrity(helpers)}"' in page
        assert "preload" not in page
        descriptor = json.loads(re.search(r"const publicRuntime = (.+);", page)[1])
        urls = [descriptor["url"]]
        for attr, value in re.findall(r'(href|srcset|src)="([^"]+)"', page):
            if value.startswith(("#", "https:")):
                continue
            if attr == "srcset":
                urls.extend(item.strip().split()[0] for item in value.split(","))
            else:
                urls.append(value)
        resolved = [urljoin(project + directory, u) for u in urls]
        for url in resolved:
            assert url.startswith(project)
            path = stage / urlsplit(url[len(project):]).path
            assert path.is_file()
            if "?v=" in url:
                assert url.endswith("?v=" + hashlib.sha256(path.read_bytes()).hexdigest()[:16])
        assert integrity((stage / resolved[0][len(project):]).read_bytes()) == descriptor["integrity"]
        assert descriptor["legacy"] == [integrity((stage / p).read_bytes()) for p in (site.MAP, site.PAPERS)]
        assert urljoin(project + directory, descriptor.get("base", "") + "data/") == project + "web/data/"
        targets.append(resolved)
    assert targets[0] == targets[1]


def test_reject_changed_helper_order_or_fingerprint():
    page = (site.ROOT / "web/index.html").read_bytes()
    for changed in (page.replace(b"title_markup.js", b"admin.js"),
                    page.replace(b"keyword_suggestions.js?v=", b"keyword_suggestions.js?v=0")):
        with pytest.raises(ValueError, match="helper order"):
            site.application_files(site.ROOT, changed)
