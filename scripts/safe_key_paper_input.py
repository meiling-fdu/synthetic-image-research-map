"""Read a pinned sparse checklist without materializing its restricted URL field.

The full source contributes to the original audit fingerprint. Exact original
checklist-row equality is verified before the non-semantic paper_url field is
removed from both operands; semantic audit fields and row ordering are retained.
No signed-link value is returned, logged, or written to a fixture.
"""
from __future__ import annotations
import copy
import csv
import io
import json
from pathlib import Path
import re
import subprocess

try:
    from .safe_historical_inputs import git, restricted_current_object, view_for, inventory
except ImportError:
    from safe_historical_inputs import git, restricted_current_object, view_for, inventory

KEY = 'data/manual/key_papers.csv'
IDENTITY_FIELDS = {'arxiv_id','authors','doi','expected_task','notes','openalex_url','paper_url','section','source_doc','title','year'}
CREDENTIAL_MARKER = re.compile(r'(?:X-Amz-(?:Credential|Security-Token|Signature)|AWSAccessKeyId=|(?:^|[?&])Signature=|ASIA[A-Z0-9]{16})', re.I)


def key_object(root):
    root = Path(root).resolve()
    view = view_for(root)
    if view is not None:
        assert KEY not in view.materialized and not (root / KEY).exists()
        return view.source, inventory(view.source, view.commit)[KEY]
    if not (root / '.git').exists():
        raise FileNotFoundError(root / KEY)
    return root, restricted_current_object(root, KEY)


def update_digest(root, digest):
    source, oid = key_object(root)
    with subprocess.Popen(['git','--no-optional-locks','cat-file','blob',oid], cwd=source, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as process:
        assert process.stdout is not None
        for chunk in iter(lambda: process.stdout.read(65536),b''):
            digest.update(chunk)
        if process.wait() != 0:
            raise ValueError('Missing authenticated checklist object')


def projected_inputs(root, decisions):
    source, oid = key_object(root)
    rows = []
    # Parsing occurs only in memory; failures never interpolate source values.
    with subprocess.Popen(['git','--no-optional-locks','cat-file','blob',oid], cwd=source, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as process:
        assert process.stdout is not None
        text = io.TextIOWrapper(process.stdout, encoding='utf-8-sig', newline='')
        reader = csv.DictReader(text)
        if set(reader.fieldnames or []) != IDENTITY_FIELDS:
            raise ValueError('Unreviewed checklist schema')
        for row in reader:
            rows.append(row)
        if process.wait() != 0:
            raise ValueError('Missing authenticated checklist object')
    seen = set()
    for decision in decisions:
        number = int(decision['checklist_row'])
        if number in seen or not 1 <= number <= len(rows):
            raise ValueError('Duplicate or invalid reconciliation checklist row')
        seen.add(number)
        if decision.get('checklist') != rows[number - 1]:
            raise ValueError('Stale authenticated reconciliation checklist row')
    for row in rows:
        row.pop('paper_url', None)
        if any(CREDENTIAL_MARKER.search(value or '') for value in row.values()):
            raise ValueError('Restricted value appears in required semantic checklist fields')
    projected_decisions = copy.deepcopy(decisions)
    for decision in projected_decisions:
        decision['checklist'].pop('paper_url', None)
    return rows, projected_decisions
