# B4-08 FR3 archival receipt successor

The maintainer authorized this bounded successor on December 4, 2026. It changes archival verification for exactly three restricted Tier-1 baseline CSVs; it does not authorize their content validation or extraction. The authorization digest, original commit/tree, paths, modes, blob identities, original source/test hashes and receipt hashes are pinned in [the authority](../tests/fixtures/fr3_receipt_successor.json).

The original verifier, generators, eight historical tests and frozen receipts are unchanged. Earlier blocked results remain historical evidence. Under the explicit FR3 release policy, those eight original nodes are reported `SUPERSEDED_ARCHIVAL_REQUIREMENT — NOT_EXECUTED_UNDER_FR3`, with eight named successor nodes. They are never reported as passing physical-read checks.

Current successor verification distinguishes:

- `PHYSICAL_BYTES_VERIFIED`: actual reads and SHA-256 comparisons for 1,011 safe historical artifacts, plus three separately reconstructed source-byte checks.
- `HISTORICAL_OBJECT_IDENTITY_VERIFIED`: exact commit, tree, path, mode and existing blob for three restricted archival CSVs, tied to the immutable receipt hashes.
- `CONTENT_VALIDATION_BLOCKED`: restricted CSV contents are neither supplied nor validated. None of the eight superseded requirements depends on their substantive contents.

Historical report reproduction uses authenticated original rendering inputs. Its original physical-verification claims are not reissued as current results. Scientific row/action assertions, physical tamper detection for safe files, corpus reconstruction and exact authorized-change guards remain mandatory. One exact, already reviewed FR2 source successor is separately hash-bound for the older Tier-2 source guards.

Run the complete official release suite with an explicit persisted report:

```sh
PYTHONPATH=. python -m pytest -q tests -p tests.fr3_receipt_policy \
  --historical-receipt-successor=fr3 \
  --historical-receipt-report=ci-results/fr3-policy.json \
  --junitxml=ci-results/pytest.xml
```

The policy prints all eight mappings and stores the current proof, verification methods and successor outcomes. A missing report option, missing named successor, failed/skipped/unexecuted mandatory successor or failed current proof prevents acceptance. Without this explicit policy, the original checks retain their original behavior. The release workflow uploads both JUnit and the separate FR3 receipt.

This successor does not resolve historical physical-worktree loss, sensitive-copy disposal limitations, deferred full-export drift, Batch C evidence debts or the blocked NeurIPS migration.

`7+1 MIGRATION STILL BLOCKED BY OFFICIAL METADATA`
