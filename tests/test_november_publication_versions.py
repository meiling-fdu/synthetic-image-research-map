import json
from pathlib import Path
import shutil
import subprocess

import pytest

from scripts.publication_details import apply_publication_details

ROOT = Path(__file__).resolve().parents[1]


def test_reviewed_acceptance_reaches_the_paper_and_its_marker(tmp_path):
    baseline = {'paper_id': 'curated:sample', 'arxiv_id': '2611.12345', 'publication_type': 'conference'}
    paper, marker = dict(baseline), dict(baseline, institution_id='test')
    facts = {'publication_status': 'accepted', 'year': 2027, 'preprint_date': '2026-11-12'}
    path = tmp_path / 'facts.json'
    path.write_text(json.dumps([{'identity': {'paper_id': baseline['paper_id']},
                                 'fields': facts, 'sources': ['https://wacv.thecvf.com/']}]))
    apply_publication_details([paper], [marker], path)
    for record in (paper, marker):
        assert record['publication_status'] == 'accepted'
        assert record['publication_year'] == 2027
        assert record['arxiv_id'] == baseline['arxiv_id']
    with pytest.raises(ValueError, match='Conflicting'):
        apply_publication_details([paper, dict(paper)], [], path)


def test_browser_filter_counts_year_sort_and_version_links():
    node = shutil.which('node')
    if not node:
        pytest.skip('Node is required for the browser helpers')
    app = (ROOT / 'web/app.js').read_text()
    def function(name):
        start = app.index('function ' + name + '(')
        return app[start:app.index('\n}',start)+2]
    code = '\n'.join(function(n) for n in ['isFormallyPublished', 'compareRecordsForSort', 'getRecordYear', 'compareTextValues'])
    subprocess.run([node, '-e', code + """
const assert = require('node:assert/strict');
const links = require('./web/paper_link_helpers.js');
const details = require('./web/paper_details_helpers.js');
const accepted = {publication_type:'conference', publication_status:'accepted', year:2027,
  paper_url:'https://openreview.net/forum?id=abc', arxiv_url:'https://arxiv.org/abs/2611.12345'};
const earlyAccess = {publication_type:'journal', publication_status:'published',year:2026};
const legacy = {publication_type:'conference', year:2024};
const preprint = {publication_type:'preprint', year:2025};
const corpus = [legacy, preprint, earlyAccess, accepted];
assert.deepEqual(corpus.filter(isFormallyPublished),[legacy,earlyAccess]);
assert.equal(corpus.sort((a,b)=>compareRecordsForSort(a,b,'year-desc'))[0],accepted);
assert.deepEqual(links.paperVersionLinks(accepted).map(x=>x.label),['Accepted','Preprint']);
assert.deepEqual(details.publicationMetadata(accepted,'WACV',2027),
                 {typeLabel:'Accepted · Conference', venue:'WACV',year:'2027'});
"""], cwd=ROOT, check=True)
