# November 2026 literature expansion

The discovery cutoff is November 27. The isolated branch starts at `fb650d87280571f7fcfd1986cb4d58bb20b5294f`.

## Evidence checkpoint

The files under `data/processed/literature_expansion_2026_11/` hold the 42 named candidate decisions, venue-by-venue coverage, discovery candidates, publication inventory, proposed field changes and baseline statistics. `evidence_checkpoint.json` records validated counts. The raw source manifest records successful captures and access failures. The candidate ledgers distinguish verified facts from review holds.

The complete baseline suite passed 2,992 tests in the linked worktree. All 53 setup errors traced to a historical fixture requiring a directory at `.git`. The same 53 case identities passed in the disposable clone. Both original JUnit reports have been cross-checked.

## Recovery

The durable cache is `/Users/meilinger/.codex/visualizations/2026/11/27/01a21ccf-848c-7bc2-ad6d-0e2c866d70c9/`. Restore any missing temporary directories with `rsync -a /Users/meilinger/.codex/visualizations/2026/11/27/01a21ccf-848c-7bc2-ad6d-0e2c866d70c9/sirm-nov27-* /private/tmp/`. Successful evidence bodies can be verified offline against the SHA-256 receipts. Start with the reviewed changes and compare the applied receipt against generated public data. A curated write alone does not establish export or validation success. Keep the original checkout and Batch B history intact.

## First integrated batch

The canonical export contains 700 public papers. There are 580 formally published works, 24 accepted works without verified proceedings, and 96 preprints. The 26 new papers and 48 updated works are listed individually in `applied_changes.json`; `reviewed_changes.json` records sources and supported author affiliations. The registry gained 18 author–institution mapping rows and the map gained 17 paper–institution pairs. All 674 baseline papers and 1,414 baseline marker IDs survived. The DOI and arXiv duplicate counts did not increase. All 171 review decisions survived, including 95 historically unresolved and 93 active-public unresolved Batch B actions.

The export reads optional version facts from `data/curated/publication_details.json`. An accepted paper carries a conference venue and edition year, an acceptance link, and an independent publication status. The browser excludes it from Published only. Official journal Early Access is published. Earlier arXiv versions retain their identifiers and separate dates. The generated key-paper coverage CSV now lives in `data/processed/`; the historical manual CSV is retained.

Both database validators reported zero errors. The two targeted publication-status tests passed with Node enabled. The first trial of B04 author de-duplication failed the affiliation validator. This batch therefore changes its publication metadata and retains its existing affiliation-linked author display. The publisher byline is in the evidence ledger.

To reproduce, run `python3 scripts/restore_historical_test_fixtures.py`, then `python3 scripts/integrate_literature_expansion_2026_11.py`. Copy `data/curated/institution_location_review.csv` to a temporary file and pass that copy to `python3 scripts/export_public_preview.py --preserve-existing --location-review PATH`. Run `python3 scripts/report_public_preview.py`, `python3 scripts/audit_key_paper_coverage.py`, `python3 scripts/validate_curated_database.py`, and `python3 scripts/validate_public_preview.py`. Use a full disposable clone for the complete pytest suite.

Pending at this checkpoint are the full post-integration regression run, remaining discovery holds, and a comparison of the last three reported reconciliation findings against the recovered publisher and organizer responses.

## Organizer evidence batch

The WACV 2027 accepted list and WIFS 2026 program confirm two acceptances. The COLM 2026 proceedings establish formal publication of RewardBench. Source URLs, cached response digests and titles are recorded in `additional_organizer_checks.json`. The regenerated export has 581 published papers, 25 accepted papers and 94 preprints. Both validators passed, and all baseline paper identities and marker IDs were preserved. The cumulative receipt now covers 26 additions and 50 updated works.

The unrestricted disposable-clone regression run for the preceding commit exited after 276 passes, 260 passing subtests and two failures. Its historical B5-04 guard raised an internal pytest error because it requires the predecessor's exact curated paper CSV bytes. The diagnostic log is `sirm-nov27-root/final.log`. The baseline fixture rerun and this integration failure are separate results.
