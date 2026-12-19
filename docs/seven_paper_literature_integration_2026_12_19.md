# Seven-paper literature integration (2026-12-19)

## Baseline and outcome

Independent `git fetch origin main` and `git ls-remote origin refs/heads/main` both identified `c158068ae618a69aaf1f52de23ea17613faec80c`. The clean Desktop checkout was left on `codex/desktop-daily`; the candidate is in `/private/tmp/synthetic-image-seven-paper-integration` on `codex/seven-paper-literature-integration`.

Four primary-source verified records were integrated. P01, P02, and P05 remain held pending the specific evidence below. The intentionally deferred *A Two-Stage Cross-Modal Architecture for Deepfake Static Image Detection* was not investigated or entered into any registry. No paper outside P01–P07 was added.

| Target | Outcome | Stable paper ID | Identifiers | Status and location |
| --- | --- | --- | --- | --- |
| P01 DDFSD | HELD_INSUFFICIENT_EVIDENCE | — | proposed DOI `10.1109/TCSVT.2026.3757890` | IEEE primary publication record and paper-specific affiliations not independently retrieved |
| P02 GFM | HELD_INSUFFICIENT_EVIDENCE | — | OpenReview `H3UPd6NZ4I` | official NeurIPS listing confirmed; independent synthetic-image evaluation and scope remain unresolved |
| P03 PatchDPS | ADDED | `curated:6e0e6183190d2de7fb57` | DOI `10.1007/978-981-92-8233-3_20` | published ICONIP 2026 proceedings, citation year 2027; bibliography only |
| P04 StaR | ADDED | `curated:c716a861cf2c9782a440` | OpenReview `2VpqRkpXM9` | accepted NeurIPS 2026, formal proceedings unverified; bibliography only |
| P05 LPFENet | HELD_INSUFFICIENT_EVIDENCE | — | proposed DOI `10.1007/978-981-92-8140-4_29` | Springer Part X book confirmed; complete chapter authors and chapter-specific metadata unresolved |
| P06 HTVOE | ADDED | `curated:aca41ddb71b6e72e7693` | arXiv `2612.05358v1` | preprint; two university relationships |
| P07 HieraSIA-Bench | ADDED | `curated:30e9161b076c6588fae2` | arXiv `2612.16110v1` | preprint; two university relationships |

### Evidence and decisions

**P01.** Secondary [Scilit](https://www.scilit.com/publications/08c4841ed3177ef2b252fbdfb28a028d) and [EurekaMag](https://eurekamag.com/research/113/148/113148074.php) entries agree on the title, DOI, journal, 2026 year, and ordered authors Xuejian Huang, Hao Zeng, Wenying Wen, Yushu Zhang. Their evidence supports likely `detection` / `fully_generated` / `method`, but the requested official IEEE identity, publication date, and author-specific affiliations were unavailable. No speculative marker or formal exclusion was created.

**P02.** The locally captured official [NeurIPS 2026 listing](https://neurips.cc/Downloads/2026) and [OpenReview record](https://openreview.net/forum?id=H3UPd6NZ4I) identify Yingxin Lai, Xinyuan Wang, Yufei Liu, Jialin Guo, Kailin Lyu, Zhiming Luo, Shaozi Li, in order. The official abstract describes a mid-layer diagnostic and Gated Forensic Memory for image forgery authenticity prediction, explanation, and spatial alignment. Its broad manipulation scope does not establish independent synthetic-image detection, generative editing, or localization under this map's narrow rules. The manuscript benchmark and author-affiliation evidence must be reviewed before inclusion. The official listing alone establishes conference acceptance, not a verified formal proceedings record.

**P03.** The [Springer ICONIP proceedings contents](https://link.springer.com/book/10.1007/978-981-92-8233-3?page=2) establish the exact title, ordered authors Thinh-Phat Vo, Dang-Khoa Mai, Minh-Triet Tran, Trong-Le Do, Part VI, CCIS 3198, pages 285–299, and 2027 proceedings citation year. The conference event took place in 2026. The [chapter DOI](https://link.springer.com/chapter/10.1007/978-981-92-8233-3_20) identifies the work. The [author institution announcement](https://www.fit.hcmus.edu.vn/vn/Default.aspx?id=17578&tabid=1102) independently describes the training-free method and identifies the University of Science, VNU-HCM association. The method concerns real-versus-generated image detection using patch perturbation sensitivity; patch processing alone is not forensic localization. Taxonomy: `detection`, `fully_generated`, `method`. Author-specific institutional assignments and the exact chapter online publication day remain unresolved; the record is searchable without a marker. No chapter online publication day was materialized because it remains unverified.

**P04.** The [official NeurIPS listing](https://neurips.cc/Downloads/2026), [OpenReview manuscript](https://openreview.net/forum?id=2VpqRkpXM9), and [ETRI article record](https://ksp.etri.re.kr/ksp/article/read?id=74146) identify Jang-Ho Choi, Seongho Kim, Jaehyun Choi, Dahye Kim, Sungwon Yi, Eunho Yang. The paper's binary real-versus-generated classifier and stability-weighted regularizer support `detection`, `fully_generated`, `method`. Generator labels and LDA directions are internal analytical tools; they do not establish source attribution. The analysis supports method design but was not assigned a separate `analysis_study` label. Official acceptance is confirmed; a formal proceedings identifier remains unverified. The accepted overlay preserves exclusion from Published only. Author-specific affiliations are unresolved, so the paper is bibliography only.

**P05.** The [Springer Part X proceedings](https://link.springer.com/book/10.1007/978-981-92-8140-4) confirm the conference volume and 2027 citation year. The proposed chapter DOI and the author prefix Chenggong Cui, Fengping An, Jianrong Wang appear in [secondary indexing](https://scholar4ai.com/proceedings/iconip/2026). The complete chapter author list, affiliations, pages, abstract, and DOI-title match were not authenticated at chapter level. The target was held individually without inventing missing names or details.

**P06.** The [arXiv manuscript](https://arxiv.org/abs/2612.05358) identifies Shuai Tang, Leyao Zhu, Peisong He, Haoliang Li, Hao Ren, Yinjie Lei. Its paper-specific byline associates authors 1–3 and 5–6 with Sichuan University (`institution:4c1e9439f241e5ec`), and author 4 with City University of Hong Kong (`institution:ec71dc4340659fd9`). Public mapping IDs are `mapping:270803487bd9854f718a` and `mapping:6bbe649b3c525f6cac72`. The method evaluates architecture- and model-level open-set attribution on generated images. Taxonomy: `source_attribution`, `fully_generated`, `method`; no independent detection result was established. Its arXiv author comment reports AAAI-27 acceptance, but independent official acceptance evidence was not found. It remains a preprint, and the note is preserved in `metadata_source`.

**P07.** The [arXiv manuscript](https://arxiv.org/abs/2612.16110) identifies Meiling Li, Pietro Bongini, Kai Zeng, Zhenxing Qian, Xinpeng Zhang, Benedetta Tondi, Mauro Barni. Authors 1, 4, 5 have Fudan University (`institution:baa1df7c4adddbda`); authors 2, 3, 6, 7 have University of Siena (`institution:65dbfd1e022f02e2`). Public mapping IDs are `mapping:5a44f4b6b41966701be3` and `mapping:a9977adbe66e5136cfed`. The manuscript links the [public dataset](https://huggingface.co/datasets/Meilinger00/HieraSIA-Bench) and reports 1.828 million synthetic images, 183 generator instances, 54 families, and three paradigms. Taxonomy: `source_attribution`, `fully_generated`, `dataset;benchmark;analysis_study`. Baseline algorithms do not add `method`; real-image controls do not establish detection. The record is a preprint.

### Corpus accounting

Counts were recomputed directly from `c158068` Git objects and the candidate files. “Private review-only” means curated `needs_review` mapping IDs absent from public map records. Preprints exclude accepted overlays.

| Measure | Before | Candidate | Delta |
| --- | ---: | ---: | ---: |
| Public unique papers | 706 | 710 | +4 |
| Published only | 586 | 587 | +1 |
| Accepted | 27 | 28 | +1 |
| Preprints | 93 | 95 | +2 |
| Canonical curated papers | 718 | 722 | +4 |
| Mapped papers | 630 | 632 | +2 |
| Unmapped papers | 76 | 78 | +2 |
| Unique mapped institutions | 562 | 562 | 0 |
| Public relationships | 1,440 | 1,444 | +4 |
| Public curated mapping IDs | 1,192 | 1,196 | +4 |
| Canonical institutions | 749 | 749 | 0 |
| Review decisions | 205 | 205 | 0 |
| New target-specific review queue items | 0 | 0 | 0 |
| Private review-only mapping IDs | 25 | 25 | 0 |
| Scope exclusion rows | 110 | 110 | 0 |
| Duplicate target identities | 0 | 0 | 0 |

Public task counts: detection 648→650, source attribution 89→91, localization 48→48. Scope counts: fully generated 631→635; other scopes unchanged. Research types: method 603→606, dataset 150→151, benchmark 107→108, analysis study 96→97, survey 21→21.

### Preservation and validation

All 706 prior public paper objects and all 1,440 prior relationship objects are byte-for-byte semantically unchanged; four paper objects and four map relationships were appended. The three previously integrated December papers, prior scope exclusions, Fourier Spectrum and CLIP-BCP OPS corrections, institution IDs and coordinates, 205 review decisions, and 25 private review-only mapping IDs remain present or private as applicable. The ordinary exporter regenerated unrelated fields; `scripts/seven_paper_scoped_export.py` retained the authenticated `c158068` objects and projected only the new identities. `docs/key_paper_coverage_report.md` and `docs/public_preview_report.md` were regenerated from the candidate; the quality report now reads 1,444 map records and 632 mapped papers.

The named historical boundaries were checked individually:

| Boundary | Candidate result |
| --- | --- |
| `c358534` three-paper release and three later exclusions | Existing public paper objects unchanged; 110 exclusion rows unchanged |
| Prior bibliography, taxonomy, reviews, and audit logs | Existing curated rows retained byte for byte; 205 decisions and institution audit files unchanged |
| Canonical institutions, aliases, locations, hierarchy, protected relationships | Authoritative institution files unchanged; 562 mapped institutions retained |
| Fourier Spectrum and CLIP-BCP OPS corrections | Live records retained; frozen OPS digests unchanged and predecessor tests replayed against `c158068` |
| B4-08, B5-02, B5-04/B5-05, FR3, and three-paper fixtures | Frozen manifests and receipts unchanged; literature successor authenticates candidate separately |
| Public and private publication boundary | 22-file allowlist unchanged; 25 review-only mapping IDs excluded from public assets |

`python3 scripts/validate_curated_database.py` completed with zero errors and no duplicate candidates; its 483 warnings are legacy and expected bibliography-only warnings. `python3 scripts/validate_public_preview.py` passed. Historical fixture restore and check completed. Focused post-successor regression passed: 65 tests and 13 subtests. The complete offline regression with the existing FR3 receipt policy passed: **3,237 tests, 399 subtests, zero failures, eight authorized archival deselections, and two pre-existing `PytestReturnNotNoneWarning` warnings in 3,043.46 seconds (50m 43s)**. The receipt maps exactly the eight superseded originals to their FR3 successors. No corpus, frontend, or script file hash changed during the run. A final independent diff review authenticated all 26 changed files, preserved every one of the 706 preceding public paper objects and 1,440 preceding map objects, and found exactly four new objects in each export. `git diff --check` passed.

A fresh staged site contains the unchanged 22-file allowlist and excludes the same 25 private mapping IDs. Both staged JSON exports match the candidate byte for byte. Local HTTP requests returned 200 for the default page, `?dataset=preview`, and both exports; sampled curated, Admin, and test paths returned 404. Browser checks found the four added cards once each, correct author ordering, statuses, filtering and institution navigation, no unexpected console errors, and the existing Fourier Spectrum, CLIP-BCP, and earlier December records available. The Desktop workspace and its Admin configuration were not changed. No deployment was triggered.

### Changed-file purpose

- `data/curated/papers.csv`, `paper_taxonomy.csv`, `author_institution_mappings.csv`, `publication_details.json`, `venue_aliases.csv`: four paper records, taxonomy evidence, four author-specific mapped affiliations, one accepted status receipt, and the ICONIP venue.
- `web/data/public_preview_papers.json`, `public_preview_map_data.json`: synchronized public corpus exports.
- `docs/key_paper_coverage_report.md`, `public_preview_report.md`: current coverage and quality statistics.
- `scripts/integrate_december_2026_attribution_papers.py`, `integrate_december_2026_bibliography_papers.py`, `seven_paper_scoped_export.py`: reproducible scoped integration and projection.
- `tests/seven_paper_candidate_endpoint.py`, `tests/fixtures/seven_paper_candidate_successor.json`, `tests/ops_successor.py`, `tests/release_candidate_successor.py`, `tests/three_paper_historical_test_context.py`, `tests/conftest.py`: new authenticated successor and historical replay routing; frozen OPS digests remain unchanged.
- `tests/seven_paper_live_expectations.py`, `tests/test_repository_baseline.py`, `tests/test_frontend_published_only_filter.py`, `tests/test_november_publication_versions.py`, `tests/test_paper_metadata_consistency_audit.py`, `tests/november_review_bindings.py`: independently checked candidate count deltas for live tests; historical operands remain pinned.
- `tests/test_seven_paper_candidate_endpoint.py`: positive and negative successor authentication controls.
- `docs/seven_paper_literature_integration_2026_12_19.md`: this evidence, accounting, and validation checkpoint.

Exact changed-file scope (the purposes are grouped immediately above):

```text
data/curated/author_institution_mappings.csv
data/curated/paper_taxonomy.csv
data/curated/papers.csv
data/curated/publication_details.json
data/curated/venue_aliases.csv
docs/key_paper_coverage_report.md
docs/public_preview_report.md
docs/seven_paper_literature_integration_2026_12_19.md
scripts/integrate_december_2026_attribution_papers.py
scripts/integrate_december_2026_bibliography_papers.py
scripts/seven_paper_scoped_export.py
tests/conftest.py
tests/fixtures/seven_paper_candidate_successor.json
tests/november_review_bindings.py
tests/ops_successor.py
tests/release_candidate_successor.py
tests/seven_paper_candidate_endpoint.py
tests/seven_paper_live_expectations.py
tests/test_frontend_published_only_filter.py
tests/test_november_publication_versions.py
tests/test_paper_metadata_consistency_audit.py
tests/test_repository_baseline.py
tests/test_seven_paper_candidate_endpoint.py
tests/three_paper_historical_test_context.py
web/data/public_preview_map_data.json
web/data/public_preview_papers.json
```

The verified four-paper candidate is **PARTIALLY READY WITH DOCUMENTED HOLDS**: P01, P02, and P05 require the specific source and scope evidence recorded above before inclusion. No push, merge, or deployment was triggered.
