"""Replay completed literature checks at their immutable published endpoint.

The live successor is independently checked by the B1D transaction regressions.
This local-only temporary clone shares object storage read-only; scientific
check/apply functions receive its root explicitly and never write this checkout.
"""
import atexit
from functools import lru_cache
from pathlib import Path
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
PUBLISHED_ENDPOINT = "8e60ee5729ab0b29703078b91cf83fb245048f6c"


@lru_cache
def published_literature_endpoint():
    root = Path(tempfile.mkdtemp(prefix="literature51-published-"))
    atexit.register(shutil.rmtree, root, ignore_errors=True)
    from scripts.safe_historical_inputs import materialize, git, view_for
    # tempfile's parent exists; the sealed builder creates only its child.
    root = root / 'snapshot'
    materialize(ROOT, root, PUBLISHED_ENDPOINT)
    metadata = root / '.git'
    (metadata / 'objects/info').mkdir(parents=True)
    (metadata / 'refs').mkdir()
    common = git(ROOT, 'rev-parse', '--path-format=absolute', '--git-common-dir').decode().strip()
    (metadata / 'objects/info/alternates').write_text(str(Path(common) / 'objects') + '\n')
    (metadata / 'HEAD').write_text(PUBLISHED_ENDPOINT + '\n')
    (metadata / 'config').write_text('[core]\nrepositoryformatversion = 0\nbare = false\nlogallrefupdates = false\n')
    subprocess.run(['git', '--no-optional-locks', 'read-tree', PUBLISHED_ENDPOINT], cwd=root, check=True)
    assert git(root, 'rev-parse', 'HEAD').decode().strip() == PUBLISHED_ENDPOINT
    assert view_for(root).verify()
    atexit.register(view_for(root).verify)
    from scripts.literature51_reproducibility import materialize_export_inputs
    materialize_export_inputs(root)  # Committed, checksum-verified inputs only.
    return root
