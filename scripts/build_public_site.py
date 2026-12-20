#!/usr/bin/env python3
"""Stage only the approved static site. Never publish the checkout itself."""

import argparse
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

if __package__:
    from .curated_export import load_curated_mappings, load_curated_papers
    from .export_public_preview import select_public_curated_mappings
else:
    from curated_export import load_curated_mappings, load_curated_papers
    from export_public_preview import select_public_curated_mappings

ROOT = Path(__file__).resolve().parents[1]
# An edited output cannot grant itself grandfathered public marker status.
PRIOR_PUBLICATION = "c3585347f94d2edc5496237744eb86c997559fbd"
MAP = "web/data/public_preview_map_data.json"
PAPERS = "web/data/public_preview_papers.json"
PUBLIC_FILES = (
    "index.html", "CITATION.cff",
    "docs/data_collection.md", "docs/data_schema.md", "docs/public_preview_report.md",
    "web/index.html", "web/methodology.html", "web/style.css", "web/app.js",
    "web/assets/synthetic-image-forensics-mark.png",
    "web/assets/mark-96.webp", "web/assets/mark-216.webp",
    "web/vendor/leaflet-1.9.4/leaflet.css", "web/vendor/leaflet-1.9.4/leaflet.js",
    "web/vendor/leaflet-1.9.4/LICENSE",
    "web/vendor/leaflet-1.9.4/images/layers.png",
    "web/vendor/leaflet-1.9.4/images/layers-2x.png",
    "web/vendor/leaflet-1.9.4/images/marker-icon.png",
    "web/vendor/leaflet-1.9.4/images/marker-icon-2x.png",
    "web/vendor/leaflet-1.9.4/images/marker-shadow.png",
    "web/title_markup.js", "web/paper_details_helpers.js", "web/paper_link_helpers.js",
    "web/paper_search_helpers.js", "web/marker_size_helpers.js", "web/marker_interaction_helpers.js",
    "web/public_metadata.js", "web/institution_type_labels.js", "web/institution_display.js",
    "web/keyword_suggestions.js", MAP, PAPERS,
)


def review_only_ids(root):
    previous = json.loads(subprocess.check_output(
        ["git", "show", f"{PRIOR_PUBLICATION}:{MAP}"], cwd=root
    ))["records"]
    mappings = load_curated_mappings(root / "data/curated/author_institution_mappings.csv")
    papers = load_curated_papers(root / "data/curated/papers.csv")
    selected, _ = select_public_curated_mappings(mappings, papers, previous)
    return {row["mapping_id"] for row in mappings} - {row["mapping_id"] for row in selected}


def validate_public_bytes(relative, raw, forbidden):
    # Check every asset, including nested paper details and metadata. Decode
    # JSON escapes so equivalent encodings cannot bypass the membership check.
    data = raw
    if relative.endswith(".json"):
        payload = json.loads(raw)
        if not isinstance(payload.get("records"), list) or not payload["records"]:
            raise ValueError(f"Missing public records in {relative}")
        data = json.dumps(payload, ensure_ascii=False).encode()
    if any(identifier.encode() in data for identifier in forbidden):
        raise ValueError(f"Review-only mapping in {relative}")


def build_site(destination, root=ROOT):
    destination = Path(destination)
    if destination.exists() or destination.is_symlink():
        raise FileExistsError(destination)
    forbidden = review_only_ids(root)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=destination.parent) as tmp:
        stage = Path(tmp) / "site"
        for relative in PUBLIC_FILES:
            source = root / relative
            if source.resolve() != source or not source.is_file():
                raise ValueError(f"Missing or linked public asset {relative}")
            raw = source.read_bytes()
            validate_public_bytes(relative, raw, forbidden)
            target = stage / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(raw)
        stage.rename(destination)
    print(f"Staged {len(PUBLIC_FILES)} files. Excluded {len(forbidden)} review-only mappings.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    build_site(parser.parse_args().destination)
