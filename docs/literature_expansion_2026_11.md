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

## Cross-venue batch

The ICIP Scientific Image Forensics Workshop program establishes acceptance of the seven-author western blot evaluation. A related five-author GAN-Blot preprint has a different byline. The TOMM frequency-masking article has its own DOI and preprint, additional pruning experiments and a different byline from the ICASSP paper. Their two distinct publications are listed in the authors’ implementation repository. The additions bring the public bibliography to 702, with 582 published, 26 accepted and 94 preprints. The map contains 626 papers and 1,432 relationships. The curated registry contains 563 papers.

The reconciliation ledger labels the 326 original review targets and 51 further distinct targets. All 51 retained formal publication. Two ECCV program aliases have stable record IDs in the discovery ledger. The ECCV 2022 *Detecting Generated Images by Real Images* and the 2023 arXiv paper *Detecting Generated Images by Real Images Only* retain separate IDs. The 2022 chapter DOI belongs to the six-author ECCV version.

The curated and public validators returned zero errors. The November-version and arXiv-merge tests passed all 11 cases. The merge tests now match the WildFake name as a word, preserving the original duplicate and map assertions while allowing the distinct WildFakeToolBench paper. The export regression checks the reviewed statuses, dates, tracks and arXiv links on papers and markers, the excluded curated identity, and the publication totals.

## DFF proceedings batch

A dated publisher-title lookup recovered 12 chapters carrying the DFF proceedings DOI prefix. AdaptPrompt matches A16. Two workshop papers were added. Gallina and colleagues independently evaluate image classification and pixel localization. Pérez-Novoa and colleagues evaluate JPEG restoration for detecting synthetic images. The latter paper’s publisher deposit lacks an abstract. Its authors’ experimental protocol and the publisher’s ordered affiliations support the classification. The nine other workshop records have individual evidence holds. The full publisher response and supporting source captures have SHA-256 receipts in `dff_sources.json`.

Both validators passed and all 11 targeted regression cases passed. The default export has 704 papers, including 584 formally published works, 26 acceptances and 94 preprints. The two workshop papers added two author–institution registry rows and one map relationship. The University of Padua relationship has verified authors and awaits coordinates. Historical decisions and all original marker IDs were preserved.

## Historical endpoint validation

The B5-04 manifest binds the live endpoint independently from the disposable replay snapshot. The B5-05 wrapper versions only the review ledger. Its negative control explicitly injects a fault into live `data/curated/papers.csv`. Replaying old bytes without authenticating the live paper table would defeat that control.

The November test adapter uses the same two-endpoint mechanism. It authenticates the exact seven changed operands against Git commit `420cb057131e0675036601d93f3634f66fb364e7`, requires that release to be in the checkout’s ancestry, and supplies their authenticated `fb650d8` predecessors to the original B5-04 assertion. Every other operand follows its original read path. The published manifest and historical test modules retain their original bytes. The new negative controls exercise unexpected edits, returning the predecessor as a live value, and an injected reader that conceals a changed file.

The baseline probe passed in an ordinary clone. The original live paper CSV checksum is `6ac7c17fbdb0a21d4f61c789e5c3973d2ea1c773fa38fb0df9d366bbd6ebee13`. The DFF release differs from that operand. After the versioned guard passed, the historical report replay exposed a separate layout difference. Read-only reconstruction now recognizes the predecessor’s manual CSV location. Current report generation explicitly writes the derived CSV under `data/processed/`. The exact failing case, original B5-05 routing controls, new tamper controls, publication semantics and coverage tests passed together in the disposable clone (41 cases).

## Canonical titles and coverage replay

The ingestion transaction now applies the repository title formatter to the reviewed fields before writing curated rows, taxonomy, mappings and publication facts. Ten titles changed capitalization. Their source titles, stable identity comparison and all three restored checklist matches are in `format_and_coverage_validation.json`. The evidence ledger retains the original publisher wording. Earlier titles and DOIs are indexed only from publication reviews tied to a unique current identity. All 299 checklist rows retained their baseline status and matched paper ID. The five new importer and alias tests passed and both validators reported zero errors.

## Certified release and recovery

The complete suite passed at `62eef32049aaaacaa458f12059613d5efbb5f38e` after the historical frontend helper was restored to its original SHA-256. The final run passed 3,080 tests and 391 subtests. All 117 hydrated fixture inputs passed verification. The [release audit](literature_expansion_2026_11_audit.md) and [machine-readable checkpoint](../data/processed/literature_expansion_2026_11/integration_checkpoint.json) contain the final dispositions and validation receipts.

The complete log and JUnit are `sirm-nov27-root/certified-suite.log` and `sirm-nov27-root/certified-suite.xml` in the durable cache above. The 29 targeted helper checks are in `protected-helper.xml`. The protected-file inventory and per-case regression receipt are committed under `data/processed/literature_expansion_2026_11/`. To verify the certified release, check out the full candidate SHA in a disposable clone, hydrate the fixtures, and use the commands in the release audit. Literature screening and publication reconciliation are complete for this cutoff.
