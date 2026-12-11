"""Project reviewed version facts onto the bibliography and its map records."""
import json
from pathlib import Path

try:
    from .curated_export import PaperIdentityCache, PaperIdentityIndex
    from .paper_links import canonical_url, is_arxiv_doi, normalize_doi, safe_http_url
    from .venues import display_venue
except ImportError:
    from curated_export import PaperIdentityCache, PaperIdentityIndex
    from paper_links import canonical_url, is_arxiv_doi, normalize_doi, safe_http_url
    from venues import display_venue


VERSION_FIELDS = {
    'title', 'year', 'publication_type', 'doi', 'arxiv_id', 'paper_url',
    'venue_id', 'venue', 'venue_name', 'venue_acronym', 'venue_type', 'venue_track',
    'volume', 'issue', 'article_number', 'publisher_url', 'openreview_url', 'code_url',
    'publication_status', 'publication_date', 'preprint_date', 'venue_track_detail',
}


def is_formally_published(record):
    """Match the public Published only filter, including legacy records."""
    return (record.get('publication_status') != 'accepted'
            and str(record.get('publication_type') or '').strip().lower() in {'conference', 'journal', 'book'})


def apply_publication_details(papers, markers, path):
    """Match by strong identities. A marker inherits the version of its paper."""
    if not Path(path).exists():
        return
    details = json.loads(Path(path).read_text(encoding='utf-8'))
    cache = PaperIdentityCache()
    paper_index = PaperIdentityIndex(papers, cache)
    marker_index = PaperIdentityIndex(markers, cache)
    seen = set()
    for entry in details:
        identity = entry['identity']
        if not any(identity.get(k) for k in ('paper_id', 'doi', 'arxiv_id', 'openalex_url')):
            raise ValueError('Publication facts require a stable paper identity')
        matches = paper_index.matches(identity)
        if not matches:
            continue  # An independent fixture or a subsequently excluded paper.
        if len(matches) != 1 or id(matches[0]) in seen:
            raise ValueError(f'Conflicting publication identities for {identity}')
        paper = matches[0]
        seen.add(id(paper))
        fields = entry['fields']
        if set(fields) - VERSION_FIELDS or fields.get('publication_status') not in {'accepted', 'published', 'preprint'}:
            raise ValueError(f'Invalid publication fields for {identity}')
        if not entry['sources']:
            raise ValueError(f'Missing publication source for {identity}')
        if (fields['publication_status'] == 'accepted'
            and (paper.get('publication_type') == 'preprint'
                 or paper.get('publication_status') == 'preprint')):
            # A manuscript alone cannot establish conference acceptance. The
            # reviewed overlay must name the distinct acceptance receipt.
            acceptance_source = entry.get('acceptance_source', '')
            if (not safe_http_url(acceptance_source)
                or acceptance_source not in entry['sources']
                or canonical_url(acceptance_source).startswith(('arxiv:', 'openalex:'))):
                raise ValueError(f'Accepted preprint requires reviewed acceptance source for {identity}')
        current_doi = normalize_doi(paper.get('doi'))
        if fields['publication_status'] != 'published' and (
            paper.get('publication_status') == 'published'
            or (current_doi and not is_arxiv_doi(current_doi) and current_doi not in entry.get('known_dois', ()))
        ):
            raise ValueError(f'New publication evidence requires review for {identity}')
        if 'doi' in fields and current_doi not in entry['known_dois']:
            raise ValueError(f'Unreviewed change of publication DOI for {identity}')
        # Each marker key is looked up before a DOI or title could change.
        for record in [paper, *marker_index.matches(paper)]:
            record.update(fields)
            if 'year' in fields:
                record['publication_year'] = fields['year']
            if 'venue_id' in fields:
                record['venue_label'] = display_venue(record)
            if 'doi' in fields and 'doi_url' in record:
                record['doi_url'] = 'https://doi.org/' + fields['doi'] if fields['doi'] else ''
