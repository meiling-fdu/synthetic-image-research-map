"""Apply the November release to individual live comparisons in earlier review tests.

Each row operand must first equal its complete authenticated release row. The
historical assertion then checks the corresponding predecessor row. Decisions,
negative controls, other rows, and independently computed live totals stay live.
"""
from functools import lru_cache
from hashlib import sha256
import json
import subprocess
from tempfile import TemporaryDirectory
from pathlib import Path

import pytest

from tests import b5_04_historical_fixtures as history
from tests import november_live_expectations as current
from tests.corpus_quality_test_helpers import csv_records, published_bytes, published_context
from tests.november_publication_endpoint import PREDECESSOR, RELEASE, VERSIONED


ROOT = Path(__file__).resolve().parents[1]
SCOPE_PATH = Path(__file__).with_name('november_review_scopes.json')
SCOPE_DIGEST = 'd70fe8875ab8207fdd1d6828800f1a23b93afcb58ac28ec72223b5ca99c849c9'


def load_scopes(raw):
    assert sha256(raw).hexdigest() == SCOPE_DIGEST, 'Unreviewed November assertion scope'
    return json.loads(raw)


SCOPES = load_scopes(SCOPE_PATH.read_bytes())
PAPERS = 'data/curated/papers.csv'
TAXONOMY = 'data/curated/paper_taxonomy.csv'
IMPORT_IDS = frozenset({
    'curated:df9e69d937b77f07a093', 'curated:d00a291c223534af3390',
    'curated:ab5d8660f748ca81dcc8', 'curated:a116171fee8869392bc0',
    'curated:5ad3a29da317a2763b68', 'curated:fa41c2810887fb216f5d',
})
URL_IDS = frozenset({'curated:be2900947b322f9eb905', 'curated:7a5ce57b121b69752867'})
HELD_ID = 'curated:b14247b031eff3671d2b'
AEGIS_ID = 'curated:b4cb4110cc81eb9be1d7'


@lru_cache
def endpoint_table(commit, name):
    if name in ('papers', 'taxonomy'):
        return published_context(commit)[name]
    return {row['paper_id']: row for row in csv_records(published_bytes(commit, name)) if row['paper_id']}


@lru_cache
def reviewed_ids():
    path = 'data/processed/literature_expansion_2026_11/applied_changes.json'
    return {row['record_id'] for row in json.loads(published_bytes(RELEASE, path)) if not row['added']}


def prior_row(name, pid, observed):
    assert pid in reviewed_ids(), 'Unreceipted November record'
    assert observed == endpoint_table(RELEASE, name)[pid], f'Changed November {name} row for {pid}'
    return endpoint_table(PREDECESSOR, name)[pid]


def prior_records(context, pids):
    result = dict(context)
    for key in ('papers', 'taxonomy'):
        table = context[key]
        result[key] = {**table, **{pid: prior_row(key, pid, table[pid]) for pid in pids}}
    return result


def context_reader(original, pids):
    def read(*args, **kwargs):
        return prior_records(original(*args, **kwargs), pids)
    return read


def csv_reader(original, pids):
    def read(path):
        rows = original(path)
        if path not in (PAPERS, TAXONOMY):
            return rows
        return [prior_row(path, r['paper_id'], r) if r['paper_id'] in pids else r for r in rows]
    return read


WEB_ASSETS = frozenset({'web/app.js', 'web/paper_link_helpers.js', 'web/paper_details_helpers.js'})
PUBLIC_FILES = {'web/data/public_preview_papers.json', 'web/data/public_preview_map_data.json'}


def historical_bytes(relative):
    observed = (ROOT / relative).read_bytes()
    assert observed == published_bytes(RELEASE, relative), f'Changed November file: {relative}'
    return published_bytes(PREDECESSOR, relative)


def verify_web():
    git = ['git', '--no-optional-locks', 'diff', '--name-only']
    declared = subprocess.check_output([*git, PREDECESSOR, RELEASE, '--', 'web'], cwd=ROOT, text=True)
    assert set(declared.splitlines()) == WEB_ASSETS | PUBLIC_FILES
    assert not subprocess.check_output([*git, RELEASE, '--', 'web'], cwd=ROOT), 'Changed November website'


def asset_reader(original):
    return lambda path: historical_bytes(path) if path in WEB_ASSETS else original(path)


@pytest.hookimpl(wrapper=True)
def pytest_runtest_call(item):
    bindings = SCOPES.get(item.nodeid, ())
    if not bindings:
        return (yield)
    module = item.module
    test_path = item.nodeid.split('::')[0]
    assert Path(module.__file__).resolve() == ROOT / test_path
    assert (ROOT / test_path).read_bytes() == published_bytes(PREDECESSOR, test_path)
    with TemporaryDirectory() as storage, pytest.MonkeyPatch.context() as scope:
        for binding in bindings:
            if binding == 'live_counts':
                scope.setattr(module, 'CURRENT_CORPUS_COUNTS', current.CURRENT_CORPUS_COUNTS)
            elif binding == 'live_taxonomy':
                scope.setattr(module, 'CURRENT_TAXONOMY_TOTALS', current.CURRENT_TAXONOMY_TOTALS)
            elif binding == 'import_context':
                scope.setattr(module, 'load_context', context_reader(module.load_context, IMPORT_IDS))
            elif binding == 'import_csv':
                scope.setattr(module, 'rows', csv_reader(module.rows, IMPORT_IDS))
            elif binding == 'url_context':
                scope.setattr(module, 'live_context', context_reader(module.live_context, URL_IDS))
            elif binding == 'url_source':
                scope.setattr(module, 'rows', csv_reader(module.rows, URL_IDS))
            elif binding == 'held_source':
                scope.setattr(module, 'read_rows', csv_reader(module.read_rows, {HELD_ID}))
            elif binding == 'web_inventory':
                verify_web()
                view = history.snapshot_for(item.config)
                # Git may refresh stat data in the index while computing a worktree diff.
                index = Path(storage) / 'index'
                index.write_bytes((view.root / '.git/index').read_bytes())
                scope.setenv('GIT_INDEX_FILE', str(index))
                scope.setattr(module, 'ROOT', view.root)
                scope.setattr(module, 'context', lambda: published_context(PREDECESSOR))
            elif binding == 'web_assets':
                scope.setattr(module, 'current', asset_reader(module.current))
            elif binding == 'journal_aliases':
                relative = 'data/curated/venue_aliases.csv'
                prior = Path(storage) / relative
                prior.parent.mkdir(parents=True)
                prior.write_bytes(historical_bytes(relative))
                scope.setattr(module, 'ROOT', history.SelectedPaths(ROOT, Path(storage), (relative,)))
            elif binding == 'mapping_report':
                # The protected report contains the 674 papers at the B5 transaction.
                historical_bytes('web/data/public_preview_papers.json')
                scope.setattr(module, 'live_context', lambda: published_context(PREDECESSOR))
            elif binding in ('b504_sources', 'b504_projection'):
                name = 'verify_authoritative' if binding == 'b504_sources' else 'verify_public_projection'
                verify = getattr(module, name)
                def read(relative):
                    return historical_bytes(relative) if relative in VERSIONED else module.current(relative)
                scope.setattr(module, name, lambda: verify(read))
            elif binding == 'b505_operand':
                relative = item.callspec.params['path']
                assert relative in (*VERSIONED, 'data/curated/venue_aliases.csv')
                original = module.current
                scope.setattr(module, 'current', lambda path: historical_bytes(path) if path == relative else original(path))
            elif binding == 'b505_projection':
                for path in PUBLIC_FILES:
                    historical_bytes(path)
                original = module.current
                scope.setattr(module, 'current', lambda path: historical_bytes(path) if path == module.MAP else original(path))
                scope.setattr(module, 'load_context', lambda root: published_context(PREDECESSOR))
            elif binding == 'institution_type_totals':
                scope.setattr(module, 'PUBLIC_PAPER_INSTITUTION_TYPE_TOTALS', current.PUBLIC_PAPER_INSTITUTION_TYPE_TOTALS)
            elif binding == 'live_dimensions':
                scope.setattr(module, 'TASK_TOTALS', current.TASK_TOTALS)
                scope.setattr(module, 'RESEARCH_TYPE_TOTALS', current.RESEARCH_TYPE_TOTALS)
            elif binding == 'c4_bibliography':
                scope.setattr(module, 'csv_rows', csv_reader(module.csv_rows, {module.R176, module.R190}))
            elif binding == 'c4_paper_markers':
                records = module.records
                def read_records(path, **options):
                    observed = records(path, **options)
                    if options:
                        return observed
                    assert module.R099 in reviewed_ids() and path in PUBLIC_FILES
                    prior = json.loads(historical_bytes(path))['records']
                    key = 'id' if 'map_data' in path else 'paper_id'
                    prior_by_id = {r[key]: r for r in prior if r.get('paper_id') == module.R099}
                    return [prior_by_id[r[key]] if r.get('paper_id') == module.R099 else r for r in observed]
                scope.setattr(module, 'records', read_records)
            elif binding == 'aegis':
                before, live, decisions = item.funcargs['state']
                scope.setitem(item.funcargs, 'state', (before, prior_records(live, {AEGIS_ID}), decisions))
            else:
                raise AssertionError(f'Unknown November release binding: {binding}')
        return (yield)
