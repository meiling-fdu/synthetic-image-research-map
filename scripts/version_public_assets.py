"""Refresh content fingerprints in static pages. Run after editing referenced assets."""

import hashlib
from pathlib import Path
import re

WEB = Path(__file__).resolve().parents[1] / "web"
REFERENCE = re.compile(r'((?:href|src)="|srcset="|, )([\w./-]+\.(?:css|js|webp))(?:\?v=[\w-]+)?(?=[" ])')


def versioned_html(html):
    def version(match):
        prefix, path = match.groups()
        if path.startswith("vendor/"):  # Versioned directory and pinned SRI.
            return match.group()
        digest = hashlib.sha256((WEB / path).read_bytes()).hexdigest()
        return f"{prefix}{path}?v={digest[:16]}"

    return REFERENCE.sub(version, html)


if __name__ == "__main__":
    for name in ("index.html", "methodology.html"):
        page = WEB / name
        page.write_text(versioned_html(page.read_text(encoding="utf-8")), encoding="utf-8")
