"""Check the ingestion and bibliography lookup paths across publication versions."""
import csv
import io
import json
import subprocess

import pytest

from scripts import integrate_literature_expansion_2026_11 as importer
from scripts.audit_key_paper_coverage import PaperIndex


def test_import_preserves_source_title_and_formats_all_derived_records(tmp_path, monkeypatch):
    source = importer.ROOT
    curated = tmp_path / 'data/curated'
    curated.mkdir(parents=True)
    audit = tmp_path / 'data/processed/test'
    audit.mkdir(parents=True)
    def baseline(path):
        relative = path.relative_to(tmp_path)
        return subprocess.check_output(['git', 'show', f'{importer.BASE}:{relative}'], cwd=source)
    for name in ('papers.csv', 'paper_taxonomy.csv', 'author_institution_mappings.csv'):
        (curated / name).write_bytes(baseline(curated / name))
    review = next(r for r in json.loads((importer.AUDIT / 'reviewed_changes.json').read_bytes())
                  if r.get('candidate_id') == 'A09')
    review['fields']['title'] = 'CLIP and LoRA for forensic image analysis'
    input_bytes = json.dumps([review]).encode()
    (audit / 'reviewed_changes.json').write_bytes(input_bytes)
    monkeypatch.setattr(importer, 'ROOT', tmp_path)
    monkeypatch.setattr(importer, 'CUR', curated)
    monkeypatch.setattr(importer, 'AUDIT', audit)
    monkeypatch.setattr(importer, 'original', baseline)
    importer.apply()
    receipt, = json.loads((audit / 'applied_changes.json').read_bytes())
    fact, = json.loads((curated / 'publication_details.json').read_bytes())
    title = 'CLIP and LoRA for Forensic Image Analysis'
    assert (audit / 'reviewed_changes.json').read_bytes() == input_bytes
    assert fact['fields']['title'] == receipt['after']['title'] == title
    assert fact['fields']['arxiv_id'] == review['arxiv_id']
    for name in ('papers.csv', 'paper_taxonomy.csv', 'author_institution_mappings.csv'):
        rows = list(csv.DictReader(io.StringIO((curated / name).read_text())))
        added = [r for r in rows if r['paper_id'] == receipt['record_id']]
        if name != 'author_institution_mappings.csv' or receipt['mapped_institution_ids']:
            assert added and all(row['title'] == title for row in added)
    importer.apply()
    assert json.loads((audit / 'applied_changes.json').read_bytes()) == [receipt]


def test_previous_doi_and_title_follow_the_reviewed_stable_identity():
    paper = dict(paper_id='p1', title='Journal title', doi='10.1234/journal', arxiv_id='2601.12345')
    index = PaperIndex([paper])
    index.add_reviewed_publication_aliases([{'identity': {'paper_id': 'p1'},
        'previous_identity': {'title': 'Earlier title', 'doi': '10.48550/arxiv.2601.12345'}}])
    assert index.match({'title': 'Earlier title'})[:2] == (0, 'title')
    assert index.match({'doi': '10.48550/arxiv.2601.12345'})[:2] == (0, 'doi')
    assert index.match({'title': 'Earlier title', 'doi': '10.1234/unrelated'})[0] is None


@pytest.mark.parametrize('alias', [{'title': 'Shared title'}, {'doi': '10.1234/old'}])
def test_shared_previous_identity_requires_manual_review(alias):
    papers = [dict(paper_id='p1', title='One', doi='10.1234/1'),
              dict(paper_id='p2', title='Two', doi='10.1234/2')]
    index = PaperIndex(papers)
    index.add_reviewed_publication_aliases([{'identity': {'paper_id': p['paper_id']},
                                             'previous_identity': alias} for p in papers])
    pos, _, reason = index.match(alias)
    assert pos is None and 'ambiguous' in reason


def test_conflicting_anchors_cannot_assign_a_historical_alias():
    index = PaperIndex([{'paper_id': 'p1', 'title': 'One'},
                        {'paper_id': 'p2', 'openalex_url': 'https://openalex.org/W2', 'title': 'Two'}])
    index.add_reviewed_publication_aliases([{
        'identity': {'paper_id': 'p1', 'openalex_url': 'https://openalex.org/W2'},
        'previous_identity': {'title': 'Former name'},
    }])
    assert index.match({'title': 'Former name'})[0] is None
