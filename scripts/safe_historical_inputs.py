"""Explicit historical fixture views: physical safe inputs, object-only omissions.

This adapter is restricted to three reviewed immutable test snapshots. It never
falls back for a missing required file, and never materializes omitted objects.
The full tree/index identities remain independent of the sparse readback set.
"""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
from pathlib import Path, PurePosixPath
import subprocess
from typing import Callable

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = 'tests/fixtures/safe_historical_views.json'
MANIFEST_SHA256 = '738fed0280ea2294fc3566fd41e2734d0715906d33dbe824e3e72331e7c47a1b'
_VIEWS: dict[Path, 'SafeView'] = {}
_VERIFIED_DIGESTS: dict[tuple[Path, str], str] = {}
_ARCHIVE_OMISSIONS = {}
LEGACY_640 = 'tests/fixtures/legacy_640_safe_sources.json'
LEGACY_640_SHA256 = '655d8306ea7270a6f7a8da2eafd5d331fac92d47679ebc6969f048bddbeda127'


def git(root, *args):
    return subprocess.check_output(['git', '--no-optional-locks', *args], cwd=root)


def relative_path(value):
    p = PurePosixPath(value)
    assert not p.is_absolute() and p.parts and '..' not in p.parts and str(p) == value, 'Invalid historical path'
    return value


def authority():
    raw = (ROOT / MANIFEST).read_bytes()
    assert hashlib.sha256(raw).hexdigest() == MANIFEST_SHA256, 'Changed safe historical authority'
    value = json.loads(raw)
    assert value['schema'] == 'safe-historical-views-v1'
    assert len(value['views']) == 3
    return value


def inventory(source, commit):
    selected = authority()['views'][commit]
    raw = git(source, 'ls-tree', '-r', '--full-tree', '-z', commit)
    assert hashlib.sha256(raw).hexdigest() == selected['tree_inventory_sha256'], 'Changed historical tree inventory'
    assert git(source, 'rev-parse', commit + '^{tree}').decode().strip() == selected['tree']
    result = {}
    for entry in raw.rstrip(b'\0').split(b'\0'):
        metadata, path = entry.decode().split('\t', 1)
        mode, kind, oid = metadata.split()
        relative_path(path)
        assert mode == '100644' and kind == 'blob' and path not in result
        result[path] = oid
    assert all(result.get(p) == oid for p, oid in selected['materialized'].items()), 'Changed safe input identity'
    assert not set(selected['materialized']) & set(authority()['restricted_paths'])
    return result


def object_digest(source, oid):
    """Hash a bound Git blob stream; content is neither logged nor written."""
    digest = hashlib.sha256()
    with subprocess.Popen(['git', '--no-optional-locks', 'cat-file', 'blob', oid], cwd=source, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as process:
        assert process.stdout is not None
        for chunk in iter(lambda: process.stdout.read(65536), b''):
            digest.update(chunk)
        assert process.wait() == 0, 'Missing historical object'
    return digest.hexdigest()


def verify_object_digests(source, objects):
    """Rehash omitted objects on each view verification without extracting files."""
    result = {}
    with subprocess.Popen(['git', '--no-optional-locks', 'cat-file', '--batch'], cwd=source, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as process:
        assert process.stdin is not None and process.stdout is not None
        for oid in sorted(set(objects)):
            process.stdin.write((oid + '\n').encode())
            process.stdin.flush()
            header = process.stdout.readline().decode().split()
            assert len(header) == 3 and header[:2] == [oid, 'blob'], 'Missing historical object'
            size = int(header[2])
            digest = hashlib.sha256()
            identity = hashlib.sha1(f'blob {size}\0'.encode())
            remaining = size
            while remaining:
                chunk = process.stdout.read(min(65536, remaining))
                assert chunk, 'Incomplete historical object'
                remaining -= len(chunk)
                digest.update(chunk)
                identity.update(chunk)
            assert process.stdout.read(1) == b'\n'
            assert identity.hexdigest() == oid, 'Corrupt historical object identity'
            result[oid] = digest.hexdigest()
        process.stdin.close()
        assert process.wait() == 0
    return result


@dataclass(frozen=True)
class ObjectIdentity:
    """Opaque equality operand, never a replacement for physical file readback."""
    sha256: str


@dataclass(frozen=True)
class SafeView:
    source: Path
    root: Path
    commit: str
    tree: dict
    materialized: dict

    def verify(self, reader=None):
        tree = inventory(self.source, self.commit)
        assert tree == self.tree and self.materialized == authority()['views'][self.commit]['materialized'], 'Changed sparse historical inventory'
        assert git(self.root, 'rev-parse', 'HEAD').decode().strip() == self.commit
        assert set(git(self.root, 'ls-files', '-z').decode().rstrip('\0').split('\0')) == set(tree)
        expected_index = b''.join(
            f'100644 {tree[path]} 0\t{path}\0'.encode() for path in sorted(tree)
        )
        assert git(self.root, 'ls-files', '--stage', '-z') == expected_index, 'Changed historical index objects'
        for path, oid in self.materialized.items():
            target = self.root / path
            assert target.is_file() and not target.is_symlink(), 'Missing required historical input: ' + path
            raw = reader(path) if reader else target.read_bytes()
            assert hashlib.sha1(f'blob {len(raw)}\0'.encode() + raw).hexdigest() == oid, 'Changed required historical input: ' + path
        omitted = set(tree) - set(self.materialized)
        for path in omitted:
            assert not (self.root / path).exists() and not (self.root / path).is_symlink(), 'Unexpected omitted historical input: ' + path
        digests = verify_object_digests(self.source, [tree[path] for path in omitted])
        for oid, digest in digests.items():
            _VERIFIED_DIGESTS[self.root, oid] = digest
        return True


def materialize(source, destination, commit):
    """Construct only the sealed non-sensitive allowlist, never a Git archive."""
    source, destination = Path(source).resolve(), Path(destination).resolve()
    assert not destination.is_relative_to(source) and not source.is_relative_to(destination)
    assert destination not in _VIEWS, 'Historical destination already registered'
    tree = inventory(source, commit)
    destination.mkdir()
    view = SafeView(source, destination, commit, tree, dict(authority()['views'][commit]['materialized']))
    for path, oid in view.materialized.items():
        assert tree[path] == oid
        target = destination / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(git(source, 'cat-file', 'blob', oid))
    _VIEWS[destination] = view
    return view


def view_for(root):
    return _VIEWS.get(Path(root).resolve())


def restricted_current_object(root, path):
    """Only intentionally sparse, unchanged restricted source paths qualify."""
    root = Path(root).resolve()
    value = authority()
    oid = value['restricted_current_objects'].get(path)
    assert oid is not None, 'Missing required input is not an authorized object-only source'
    assert not (root / path).exists() and not (root / path).is_symlink()
    status = git(root, 'ls-files', '-v', '--', path).decode().splitlines()
    assert status == ['S ' + path], 'Object-only source must be intentionally sparse'
    staged = git(root, 'ls-files', '--stage', '--', path).decode().strip()
    assert staged == '100644 ' + oid + ' 0\t' + path, 'Changed object-only source index'
    head = git(root, 'rev-parse', 'HEAD:' + path).decode().strip()
    assert head == oid, 'Changed object-only source identity'
    assert subprocess.run(['git', '--no-optional-locks', 'merge-base', '--is-ancestor', value['sparse_current_baseline'], 'HEAD'], cwd=root, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0
    return oid


def file_digest(root, path, reader: Callable | None = None):
    """Keep actual byte checks, except explicitly omitted historical operands."""
    relative_path(path)
    root = Path(root).resolve()
    if root in _ARCHIVE_OMISSIONS and path in _ARCHIVE_OMISSIONS[root][1]:
        source, entries = _ARCHIVE_OMISSIONS[root]
        assert not (root / path).exists() and not (root / path).is_symlink()
        actual = object_digest(source, entries[path]['object_id'])
        assert actual == entries[path]['sha256'], 'Changed protected archive object'
        return actual
    view = view_for(root)
    if view is not None and path in view.tree and path not in view.materialized:
        assert not (view.root / path).exists() and not (view.root / path).is_symlink(), 'Unexpected omitted historical input'
        oid = view.tree[path]
        return _VERIFIED_DIGESTS.get((view.root, oid)) or object_digest(view.source, oid)
    # A frozen baseline can be a nested directory of the same sparse checkout.
    # Its three omitted CSV copies have their own pinned HEAD/index identities.
    try:
        qualified = (root / path).relative_to(ROOT).as_posix()
    except ValueError:
        qualified = None
    if not (root / path).exists() and qualified in authority()['restricted_current_objects']:
        return object_digest(ROOT, restricted_current_object(ROOT, qualified))
    if not (root / path).exists() and (root / '.git').exists() and path in authority()['restricted_current_objects']:
        return object_digest(root, restricted_current_object(root, path))
    raw = reader(path) if reader else (root / path).read_bytes()
    return hashlib.sha256(raw).hexdigest()


def register_640_omissions(source, root, baseline):
    """Register only three hash operands absent from a disposable 640 view."""
    source, root = Path(source).resolve(), Path(root).resolve()
    raw = (ROOT / LEGACY_640).read_bytes()
    assert hashlib.sha256(raw).hexdigest() == LEGACY_640_SHA256, 'Changed 640 omission authorization'
    value = json.loads(raw)
    assert value['revision'] == 'ecfde6b1fc459a748e34114634fbf21cb9286f65'
    assert set(value['omitted']) == {'data/manual/' + p for p in
        ('key_papers.csv', 'key_papers_enriched.csv', 'key_paper_supplement_candidates.csv')}
    source_raw = (source / value['baseline_path']).read_bytes()
    assert hashlib.sha256(source_raw).hexdigest() == value['baseline_sha256']
    assert json.loads(source_raw) == baseline and baseline['head'] == value['revision']
    assert not root.is_relative_to(source) and not source.is_relative_to(root)
    assert root not in _ARCHIVE_OMISSIONS
    for path, entry in value['omitted'].items():
        assert not (root / path).exists() and not (root / path).is_symlink()
        assert baseline['protected_105'][path] == entry['sha256']
        assert git(source, 'rev-parse', value['revision'] + ':' + path).decode().strip() == entry['object_id']
        assert object_digest(source, entry['object_id']) == entry['sha256']
    _ARCHIVE_OMISSIONS[root] = source, value['omitted']
    return frozenset(value['omitted'])


def unregister_640_omissions(root):
    _ARCHIVE_OMISSIONS.pop(Path(root).resolve(), None)


def opaque_operand(root, path, revision=None):
    """Object equality for an omitted path in an exact registered test view."""
    view = view_for(root)
    assert view is not None, 'Object-only reads require a registered historical view'
    relative_path(path)
    assert path in view.tree and path not in view.materialized
    assert not (view.root / path).exists() and not (view.root / path).is_symlink()
    if revision is None:
        return ObjectIdentity(file_digest(root, path))
    oid = git(view.source, 'rev-parse', revision + ':' + path).decode().strip()
    return ObjectIdentity(object_digest(view.source, oid))
