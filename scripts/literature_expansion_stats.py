"""Recompute public, curated and adjudication counts for a literature audit."""
import collections
import json
from pathlib import Path
import re

try:
    from .validate_corpus_quality_audit import csv_rows, decision_rows, load_context, load_queues
except ImportError:
    from validate_corpus_quality_audit import csv_rows, decision_rows, load_context, load_queues


def counts(root):
    context = load_context(root)
    papers = context['papers']
    facilities = csv_rows(root / 'data/curated/institutions.csv')
    decisions = csv_rows(root / 'data/curated/review_decisions.csv')
    actions = {r['review_id']: r for r in decision_rows(load_queues(root)) if r['batch'] == 'B'}
    legacy = {'review:b9f458d69de24b8aae0a': 'R267', 'review:aa32e93a24ade10ed99d': 'R236'}
    closed = set()
    for row in decisions:
        if row['action'] == 'no_action_after_review':
            hit = re.search(r'\bBatch B review ([A-Z]\d{3});', row['review_note'])
            closed.add(hit[1] if hit else legacy.get(row['decision_id']))
    unresolved = {k: v['paper_id'] for k, v in actions.items() if k not in closed}
    active = {k: v for k, v in unresolved.items() if v in papers}
    types = collections.Counter(p['publication_type'] for p in papers.values())
    accepted = sum(p.get('publication_status') == 'accepted' for p in papers.values())
    return {
        'curated_papers': len(csv_rows(root / 'data/curated/papers.csv')),
        'public_papers': len(papers), 'published': len(context['formal']) - accepted,
        'accepted_without_proceedings': accepted, 'preprint': types['preprint'],
        'conference_including_accepted': types['conference'], 'journal': types['journal'], 'book': types['book'],
        'workshop': sum(p.get('venue_track') == 'Workshop' for p in papers.values()),
        'mapped_papers': context['counts']['mapped'], 'map_relationships': sum(context['pairs'].values()),
        'unique_paper_institution_pairs': len(context['pairs']), 'institution_registry_rows': len(facilities),
        'active_institutions': sum(i['institution_status'] == 'active' for i in facilities),
        'mapped_institutions': len({i for _, i in context['pairs']}),
        'author_institution_rows': len(csv_rows(root / 'data/curated/author_institution_mappings.csv')),
        'review_decisions': len(decisions), 'batch_b_historical_unresolved': len(unresolved),
        'batch_b_historical_unresolved_papers': len(set(unresolved.values())),
        'batch_b_active_public_unresolved': len(active), 'batch_b_active_public_unresolved_papers': len(set(active.values())),
    }


if __name__ == '__main__':
    print(json.dumps(counts(Path(__file__).resolve().parents[1]), indent=2))
