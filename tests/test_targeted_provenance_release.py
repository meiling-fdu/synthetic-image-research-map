"""Release deltas for the three December literature reviews."""
import csv
import io
import json
from pathlib import Path
import subprocess

from scripts.curated_export import PaperIdentityCache, PaperIdentityIndex
from scripts.literature_expansion_stats import counts

ROOT = Path(__file__).resolve().parents[1]
AUDIT = ROOT / 'data/processed/targeted_provenance_2026_12'
BASE = '099844a645338c5e265c00f09fb0ee818def715f'
WILEY = 'curated:268336295435cfbbbd5d'
ICLR = 'curated:513e11dcbcdd129b31ae'
PID_ADA = 'curated:2d474221e1ddbead5974'
PID = 'curated:95953a73a0e2e1f14ccb'


def previous(path):
    return subprocess.check_output(['git', 'show', f'{BASE}:{path}'], cwd=ROOT)


def table(path):
    return list(csv.DictReader(io.StringIO((ROOT / path).read_text())))


def test_manuscript_dispositions_in_both_public_datasets():
    journal, conference, extension = json.loads((AUDIT / 'reviewed_changes.json').read_bytes())
    for name in ('papers', 'map_data'):
        path = f'web/data/public_preview_{name}.json'
        before = json.loads(previous(path))['records']
        after = json.loads((ROOT / path).read_bytes())['records']
        assert len(after) == len(before) + 2
        assert [r for r in before if r.get('paper_id') != WILEY] == [
            r for r in after if r.get('paper_id') not in (WILEY, ICLR, PID_ADA)
        ]
        old_journal = [r for r in before if r.get('paper_id') == WILEY]
        journal_rows = [r for r in after if r.get('paper_id') == WILEY]
        assert len(journal_rows) == len(old_journal) == (1 if name == 'papers' else 3)
        if name == 'map_data':
            assert {(r['id'], r['institution_id']) for r in journal_rows} == {
                (r['id'], r['institution_id']) for r in old_journal}
        for record in journal_rows:
            assert record['tasks'] == ['detection', 'source_attribution']
            assert record['paper_url'] == journal['sources'][0]
            assert record['publication_date'] == '2026-07-17'
            assert (record['volume'], record['issue'], record['article_number']) == ('43', '9', 'e70359')
        record, = [r for r in after if r.get('paper_id') == ICLR]
        for field, expected in conference['fields'].items():
            assert str(record[field]) == str(expected)
        assert record['venue_track_detail'] == 'Poster'
        assert record['publication_status'] == 'published'
        assert record['publication_date'] == '2026-04-20'
        assert record['arxiv_url'] == 'https://arxiv.org/abs/2606.28386'
        assert record['preprint_date'] == '2026-06-22'
        assert record['tasks'] == ['source_attribution']
        assert record['image_scopes'] == ['fully_generated']
        assert record['research_types'] == ['method']
        ada, = [r for r in after if r.get('paper_id') == PID_ADA]
        for field, value in extension['fields'].items():
            assert str(ada[field]) == str(value)
        assert ada['tasks'] == ['detection']
        assert ada['research_types'] == ['method']
        assert ada['image_scopes'] == ['fully_generated']
        assert ada['publication_status'] == 'published'
        assert ada['publication_date'] == '2026-11-27'
        assert not ada.get('arxiv_id') and not ada.get('code_url')
        assert any(r.get('paper_id') == PID for r in before)
        if name == 'papers':
            index = PaperIdentityIndex(after, PaperIdentityCache())
            assert index.matches({'doi': extension['fields']['doi']}) == [ada]
            assert index.matches({'arxiv_id': '2606.28386'}) == [record]


def test_affiliations_and_prior_reviews_survive():
    journal, conference, extension = json.loads((AUDIT / 'reviewed_changes.json').read_bytes())
    path = 'data/curated/author_institution_mappings.csv'
    current = table(path)
    original = list(csv.DictReader(io.StringIO(previous(path).decode())))
    assert [r for r in current if r['paper_id'] not in (ICLR, PID_ADA)] == original
    new, = [r for r in current if r['paper_id'] == ICLR]
    assert new['institution_id'] == 'institution:aea376936c88135b'
    assert new['institution_authors'].split('; ') == conference['authors']
    assert {r['institution']:r['institution_authors'].split('; ') for r in current
            if r['paper_id'] == WILEY} == journal['affiliations_verified']
    for path in ('data/curated/review_decisions.csv', conference['supersedes']['source'],
                 'data/processed/key_paper_coverage_report.csv'):
        assert (ROOT / path).read_bytes() == previous(path)
    zhejiang, = [r for r in current if r['paper_id'] == PID_ADA]
    assert zhejiang['institution_id'] == 'institution:e433baf78e80004b'
    assert zhejiang['institution_authors'].split('; ') == extension['authors']
    assert counts(ROOT) == json.loads((AUDIT / 'final_statistics.json').read_bytes())
