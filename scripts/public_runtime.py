"""Lossless, deterministic projection of the two approved public files for Pages."""

import base64
import hashlib
import json
from collections import defaultdict
from datetime import datetime

SCHEMA = 1
SLOT = b"/* public-runtime */ null"
VENUE = """venue venue_name venue_type venue_id venue_acronym venue_track venue_aliases
venue_label publication_type publisher raw_venue""".split()
SEARCH = "title paper_title authors_text publication_year year abstract".split()
FIELDS = {"search", "schema", "context", "paperMetadata", "common", "venues", "taxonomy",
          "sites", "graphs", "derived", "papers", "relationships"}
TAXONOMY = "tasks research_types image_scopes taxonomy_review taxonomy_status".split()
SITE = """institution institution_id canonical_institution_name canonical_name abbreviation
institution_type city country country_code raw_country raw_country_code region region_code
latitude longitude location_id location_display""".split()
GRAPH = """authors affiliations author_institution_affiliations author_affiliation_indices
author_institution_indices author_affiliation_counts""".split()


def encode(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode()


def integrity(data):
    return "sha256-" + base64.b64encode(hashlib.sha256(data).digest()).decode()


def take(row, keys):
    return {key: row.pop(key) for key in keys if key in row}


def paper_links(papers, relationships):
    """A unique exact key is necessary. Any conflicting identifier vetoes it."""
    fields = ("paper_id", "doi", "openalex_url", "arxiv_id")

    def keys(row):
        return [(field, row[field]) for field in fields
                if isinstance(row.get(field), str) and row[field].strip()]

    groups = defaultdict(list)
    for index, paper in enumerate(papers):
        for key in keys(paper):
            groups[key].append(index)
    for row in relationships:
        # Some markers have no curated ID while their paper has one. Look up
        # the first available source identifier against all paper keys.
        evidence = keys(row)
        candidates = groups.get(evidence[0], []) if evidence else []
        if len(candidates) == 1:
            index = candidates[0]
            paper = papers[index]
            if all(not paper.get(field) or paper[field] == value for field, value in evidence):
                yield index
                continue
        yield -1


class Table:
    """Intern exact JSON values, including key presence, types and array order."""

    def __init__(self):
        self.values = []
        self.index = {}

    def add(self, value):
        key = encode(value)
        if key not in self.index:
            self.index[key] = len(self.values)
            self.values.append(value)
        return self.index[key]


def author_indexes(graph):
    """Only encode a derivation when both legacy views match it exactly."""
    affiliations = graph["affiliations"]
    by_author, mapped = [], []
    for author in graph["authors"]:
        indices = author["affiliation_indices"]
        if not all(type(i) is int and 0 < i <= len(affiliations) for i in indices):
            raise ValueError("Non-positional affiliation")
        ids = [affiliations[i - 1]["institution_id"] for i in indices]
        by_author.append(dict(author=author["name"], indices=indices, institution_ids=ids,
                              source=author["affiliation_source"], fallback=author["affiliation_fallback"]))
        if indices:
            mapped.append(dict(author=author["name"], institution_indices=indices, institution_ids=ids))
    return dict(author_affiliation_indices=by_author, author_institution_indices=mapped)


def projection(maps, papers):
    venues, taxonomy, sites, graphs = (Table() for _ in range(4))
    search = Table()
    related = [[] for _ in papers["records"]]
    links = list(paper_links(papers["records"], maps["records"]))
    for index, row in zip(links, maps["records"]):
        if index >= 0:
            related[index].append(row)

    def pack(source, shared):
        row = {k: v for k, v in source.items() if k not in shared}
        graph = take(row, GRAPH)
        # Marker-specific flags vary even for otherwise identical author lists.
        flags = []
        authors = graph.get("authors")
        if isinstance(authors, list) and authors and all(
            isinstance(a, dict) and type(a.get("is_current_marker_author")) is bool
            for a in authors
        ):
            flags = [i for i, a in enumerate(authors) if a["is_current_marker_author"]]
            graph["authors"] = [dict(a, is_current_marker_author=False) for a in authors]
        # Each search prefix is keyed by exact title/year/abstract and the
        # ordered author graph. Distinct map overrides stay searchable.
        prefix = search.add([graphs.add(graph), take(row, SEARCH)])
        return [venues.add(take(row, VENUE)), taxonomy.add(take(row, TAXONOMY)),
                sites.add(take(row, SITE)), prefix, flags, row]

    excluded = set(VENUE + TAXONOMY + SITE + GRAPH + SEARCH + ["current_institution"])
    common = []
    for paper, rows in zip(papers["records"], related):
        # Only hoist fields equal on *every* row. Never inherit missing values.
        common.append({k: v for k, v in paper.items()
                       if rows and k not in excluded
                       and all(k in r and encode(r[k]) == encode(v) for r in rows)})
    paper_rows = [pack(p, common[i]) for i, p in enumerate(papers["records"])]
    relationships = [[index, *pack(r, common[index] if index >= 0 else {})]
                     for index, r in zip(links, maps["records"])]
    derived = []
    for i, graph in enumerate(graphs.values):
        try:
            views = author_indexes(graph)
        except (KeyError, TypeError, ValueError):
            continue  # Older or irregular records retain their complete views.
        if all(encode(graph.get(k)) == encode(v) for k, v in views.items()):
            derived.append(i)
            take(graph, views)
    return {
        "schema": SCHEMA, "derived": derived, "search": search.values,
        "context": {k: v for k, v in maps.items() if k != "records"},
        "paperMetadata": papers["metadata"],
        "common": common, "venues": venues.values, "taxonomy": taxonomy.values,
        "sites": sites.values, "graphs": graphs.values,
        "papers": paper_rows, "relationships": relationships,
    }


def validate_projection(bundle, maps, papers):
    """Reject an incomplete, ambiguous or altered release, including indexed fields."""
    if set(bundle) != FIELDS or type(bundle["schema"]) is not int or bundle["schema"] != SCHEMA:
        raise ValueError("Runtime schema mismatch")
    if bundle["paperMetadata"] != papers["metadata"] or len(bundle["common"]) != len(papers["records"]):
        raise ValueError("Runtime schema or metadata mismatch")
    if bundle["context"] != {k: v for k, v in maps.items() if k != "records"}:
        raise ValueError("Runtime context mismatch")

    def lookup(table, i):
        if type(i) is not int or not 0 <= i < len(bundle[table]):
            raise ValueError("Invalid runtime reference to " + table)
        return bundle[table][i]

    derived = set(bundle["derived"])
    for i in derived:
        lookup("graphs", i)

    def unpack(index, venue, taxonomy, site, prefix, flags, fields):
        graph, text = lookup("search", prefix)
        if type(index) is not int or index < -1:
            raise ValueError("Invalid runtime paper index")
        shared = {} if index == -1 else lookup("common", index)
        row = {**shared, **lookup("venues", venue), **lookup("taxonomy", taxonomy),
               **lookup("sites", site), **lookup("graphs", graph), **text, **fields}
        if graph in derived:
            row.update(author_indexes(row))
        if flags:
            row["authors"] = list(row["authors"])
            for i in flags:
                if type(i) is not int or not 0 <= i < len(row["authors"]):
                    raise ValueError("Invalid runtime author position")
                row["authors"][i] = dict(row["authors"][i], is_current_marker_author=True)
        return row

    for i, (src, row) in enumerate(zip(papers["records"], bundle["papers"], strict=True)):
        if unpack(i, *row) != src:
            raise ValueError("Runtime paper mismatch")
    links = paper_links(papers["records"], maps["records"])
    for index, src, row in zip(links, maps["records"], bundle["relationships"], strict=True):
        if unpack(*row) != src:
            raise ValueError("Runtime relationship mismatch")
        if row[0] != index:
            raise ValueError("Runtime paper reference mismatch")


def runtime_files(html, map_bytes, paper_bytes):
    maps, papers = json.loads(map_bytes), json.loads(paper_bytes)
    stamp = maps["metadata"].get("public_preview_generated_at")
    if not stamp or stamp != papers["metadata"].get("public_preview_generated_at"):
        raise ValueError("Inconsistent public export generations")
    for field in papers.keys() - {"metadata", "records"}:
        if field not in maps or maps[field] != papers[field]:
            raise ValueError("Inconsistent public search context: " + field)
    bundle = projection(maps, papers)
    raw = encode(bundle)
    validate_projection(json.loads(raw), maps, papers)
    name = "runtime/public-" + hashlib.sha256(raw).hexdigest() + ".json"
    descriptor = {"url": name, "integrity": integrity(raw),
                  "legacy": [integrity(map_bytes), integrity(paper_bytes)]}
    # Same UTC en-GB label as public_metadata.js, independent of the build locale.
    date = datetime.strptime(stamp, "%Y-%m-%dT%H:%M:%SZ")
    months = "January February March April May June July August September October November December"
    descriptor["date"] = {"timestamp": stamp,
                          "label": f"{date.day} {months.split()[date.month - 1]} {date.year}"}
    if html.count(SLOT) != 1:
        raise ValueError("Expected one public runtime slot")
    return "web/" + name, raw, html.replace(SLOT, encode(descriptor))
