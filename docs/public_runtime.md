# Public map runtime

## Build and publication

Run the usual public preview export and review its two JSON files as before. After
editing frontend assets, run `python3 scripts/version_public_assets.py`. Stage
into a new directory with `python3 scripts/build_public_site.py /tmp/map-site`.
This is the same build step used by Pages. Serve that directory with a static
HTTP server to exercise production loading. Serving the checkout directly still
uses the two public downloads, so local export previews need no additional step.

The builder checks all allowlisted files against the existing review-only mapping
set. The only runtime inputs are the exact staged bytes of
`web/data/public_preview_map_data.json` and `web/data/public_preview_papers.json`.
Their generation timestamps and shared search context must agree. The builder
checks reconstruction against every original record and checks the generated
JSON for excluded IDs, including unreferenced entries and escaped values.
It generates two files. The compact data lives at
`web/runtime/public-<sha256>.json`. The ten approved classic scripts are joined
in dependency order in `web/helpers.js`, with a content fingerprint and SHA-256
integrity check. Both deferred scripts have high fetch priority. The application
script retains its own cache key. Standalone
helper URLs remain available for older pages and checkout previews.

The builder renders both `index.html` and `web/index.html` from the same
`web/index.html` template. Both start the same integrity-checked fetch and carry
the UTC date label for this export. The root uses project-relative paths,
retains fragment navigation and skips the checkout redirect. The canonical URL
remains `web/`. Use the trailing slash on project links to avoid a hosting
redirect. No generated runtime files belong in Git. Never publish a checkout or a runtime
directory glob.

## Schema 1

The source order of papers, relationships, authors and affiliations is significant.
Table indices are zero-based within this release only. Existing public paper and
institution identifiers, citation fields and deep links retain their meanings.

* `context` contains the map header, including the original shared institution
  indexes, aliases, hierarchy and redirects. `paperMetadata` holds the paper header.
* `papers` rows contain venue, taxonomy, site and search indices, the positions of
  marker authors and a residual object. A relationship prepends the paper index.
  The first available exact paper ID, DOI, OpenAlex URL or arXiv ID must resolve
  uniquely and other supplied IDs must agree. An unresolved row uses -1 and
  retains its independent fields. Titles never establish links.
* `common` is parallel to papers. It holds only fields present and identical for
  the paper and every linked relationship. Other fields stay on the source row
  or in exact-value tables, including marker-specific overrides.
* `venues`, `taxonomy` and `sites` store exact field sets. `search` pairs an
  author graph index with title, authors text, year and abstract fields. The
  browser shares the normalized prefix and appends row-specific search terms.
* `graphs` retains ordered authors and institutional evidence. `derived` lists
  only graphs whose two reverse index views can be reproduced exactly from
  the one-based author affiliation indices. The browser canonicalizes each
  shared graph once and creates these views on access. Irregular graphs keep
  their original views. All details are available locally, including on direct
  navigation and after fast changes in selection.

## Consistency and recovery

The head starts a single integrity-checked fetch with normal HTTP cache semantics.
The version lives in the URL, without a manifest round trip. A missing, corrupt,
interrupted or incompatible runtime triggers parallel revalidation of both
public downloads against the same HTML generation's hashes. If either fails, the
page offers a reload retaining the URL. No partial pair is displayed. A complete
older cached release can remain visible until its HTML expires. Pages controls
cache lifetimes.

To roll back, revert the optimization commit on a review branch, run the existing
validators and CI, then stage the entire previous release together using the
previous builder. Verify both public downloads, root and preview routes before
publication. Keep subsequent approved research changes intact. No data migration
or browser storage cleanup is necessary.

## Reproducing the comparisons

Stage the Phase 3 commit `02b1475863ad7a7a267acd5bfbe4460ef698127c` separately.
With Playwright available to Node and Chrome installed, run the following from
the candidate checkout, using the two staging directories as arguments.

```sh
node tests/public_performance_browser.cjs /tmp/map-baseline /tmp/map-site
for run in 1 2 3 4 5 6 7 8; do
  sites="map-baseline map-site"
  if [ $((run % 2)) = 0 ]; then sites="map-site map-baseline"; fi
  for site in $sites; do
    node tests/public_performance_benchmark.cjs "/tmp/$site" 1 >> "/tmp/$site.jsonl"
  done
done
```

Run the benchmarks sequentially without concurrent CPU-heavy tests. The browser
test uses exact comparisons and seeded queries. The benchmark reports JSON lines
for cold and repeat visits, with deterministic local tiles, gzip and timing
instrumentation. Readiness requires the settled list with a rendered paper.
The session includes searches, filtering, sorting, reset, three detail views and
CSV generation. UTF-8 decoding is measured separately after both visits.
