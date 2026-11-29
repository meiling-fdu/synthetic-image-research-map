# November 2026 literature expansion

The discovery cutoff is November 27. The isolated branch starts at `fb650d87280571f7fcfd1986cb4d58bb20b5294f`.

## Evidence checkpoint

The files under `data/processed/literature_expansion_2026_11/` hold the 42 named candidate decisions, venue-by-venue coverage, discovery candidates, publication inventory, proposed field changes and baseline statistics. `evidence_checkpoint.json` records validated counts. The raw source manifest records successful captures and access failures. The candidate ledgers distinguish verified facts from review holds.

The complete baseline suite passed 2,992 tests in the linked worktree. All 53 setup errors traced to a historical fixture requiring a directory at `.git`. The same 53 case identities passed in the disposable clone. Both original JUnit reports have been cross-checked.

## Recovery

The durable cache is `/Users/meilinger/.codex/visualizations/2026/11/27/01a21ccf-848c-7bc2-ad6d-0e2c866d70c9/`. Restore any missing temporary directories with `rsync -a /Users/meilinger/.codex/visualizations/2026/11/27/01a21ccf-848c-7bc2-ad6d-0e2c866d70c9/sirm-nov27-* /private/tmp/`. Successful evidence bodies can be verified offline against the SHA-256 receipts. Start with the reviewed changes and compare the applied receipt against generated public data. A curated write alone does not establish export or validation success. Keep the original checkout and Batch B history intact.
