"""Exact OPS-R1 through OPS-R3 successor to the first allowlisted release."""
from functools import lru_cache
from hashlib import sha256
from pathlib import Path
import subprocess

PUBLISHED = "947a02fa1fe23425dec926cde48e887b75fa7700"
# Postimages from the three approved transactions. The locked Git revision
# authenticates the corresponding preimages, including the old public JSON.
APPROVED = {
    "data/curated/author_institution_mappings.csv": "cad8e33101a12ac934c0a4428fe797cebd02e8de3f895a265d72796f363b07e6",
    "data/curated/institution_audit_log.csv": "aa4e9fa8d01baa378dad32ab742065001c15a540f286ace181c887d61a98a10e",
    "data/curated/institution_location_review.csv": "6f715d8039a884f7ca9d4955802d871eae6b89445298151684b926c060a20cdf",
    "data/curated/institution_locations.csv": "f38c1c937ede67bb141f4aa53212782ad85f3fce7482662f0e94b6c7b264b389",
    "data/curated/institution_review_queue.csv": "f78262765cc8689544eba96c6426253cfa4027953ca4669b875ec35e6f555ca4",
    "data/curated/institutions.csv": "48ffac83459304c3590b4f30ea9b7426979604ea46cb1926cdf6e6b3add34d2b",
    "data/curated/papers.csv": "fafe4ccd11a58e8708d776c087591262d686c94d48370d992fe64122d1466eea",
    "data/curated/review_decisions.csv": "ec973a1d2114be6ca213c064a2450262df4fda0bf3e683adef18ff1e96d35715",
    "data/processed/key_paper_coverage_report.csv": "488c059c0fd3a5453c4b1e1ba77749ee4783d9c4604f804304982e378cf71837",
    "docs/key_paper_coverage_report.md": "517d92d471d2b1961df13360217f30077d6e54a4e08462a4829af8551b08471c",
    "web/data/public_preview_map_data.json": "4aa435149bf32e74ae5949856b169519ca3afa49fc81865c5a290227425ebe70",
    "web/data/public_preview_papers.json": "523331e7514c4d19a6cfc8bbbb1d9d53879d0cce4d9ff923d6e614f4a18c50a6"
}


def git(root, *args):
    return subprocess.check_output(["git", "--no-optional-locks", *args], cwd=root)


@lru_cache(maxsize=None)
def published(root, relative):
    return git(root, "show", f"{PUBLISHED}:{relative}")


def authenticate(root):
    """Check live bytes on every call, including calls from negative controls."""
    root = Path(root).resolve()
    git(root, "merge-base", "--is-ancestor", PUBLISHED, "HEAD")
    mismatched = []
    for name, expected in APPROVED.items():
        path = root / name
        assert path.is_file() and path.resolve() == path, name
        if sha256(path.read_bytes()).hexdigest() != expected:
            mismatched.append(name)
    if mismatched:
        assert (root / "tests/fixtures/seven_paper_candidate_successor.json").is_file(), (
            "Unauthorized current change: " + mismatched[0]
        )
        from tests.seven_paper_candidate_endpoint import verify
        successor = verify(root)
        assert set(mismatched) <= set(successor["files"]), (
            "Unauthorized current change: " + mismatched[0]
        )
        return successor


def check_scope(root):
    authenticate(root)
    changed = git(root, "diff", "--name-only", PUBLISHED, "--",
                  "data", "web", "docs", "scripts", ".github").decode().splitlines()
    # The old OPS endpoint remains exact at its published commit. A new
    # literature successor has its own authenticated changed-file set.
    from tests.seven_paper_candidate_endpoint import verify
    successor = verify(root) if (root / "tests/fixtures/seven_paper_candidate_successor.json").exists() else None
    allowed = set(APPROVED) | (set(successor["files"]) if successor else set())
    assert set(changed) <= allowed and set(APPROVED) <= set(changed), "Unexpected OPS transaction scope"
