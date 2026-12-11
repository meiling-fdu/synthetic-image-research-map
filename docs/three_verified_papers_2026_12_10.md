# Three verified papers: scoped local integration (2026-12-10)

## Scope and disposition

All three works were absent by exact title/DOI/arXiv identity from the local canonical CSVs, exclusions, decisions, version merges, unpublished transaction files and on-disk public preview. P2 existed only as an OpenAlex candidate (`W4386172494`), which is retained as provenance. The conference predecessor of P1 remains a distinct work; its HAL record is not a journal preprint. No related paper was imported.

| Target | Outcome | Canonical ID | Publication status | DOI | arXiv |
| --- | --- | --- | --- | --- | --- |
| Building a Universal Detector of AI-Generated Images Without Training on Them | ADDED | `curated:ec395d1c6feb7d43c033` | published, Wiley IJIS, 2025-09-30 | `10.1155/int/8530953` | unverified for journal version |
| General GAN-generated Image Detection by Data Augmentation in Fingerprint Domain | ADDED | `curated:93715a222560a16a3add` | published, IEEE ICME 2023 | `10.1109/ICME55011.2023.00207` | `2212.13466` (first posted 2022-12-27) |
| DeepfakeGenome: Toward Next-Generation Deepfake Attribution | ADDED | `curated:22ed9c750bcf1ff3c80c` | accepted, NeurIPS 2026; formal proceedings record not verified | unresolved | `2611.06046` (first posted 2026-11-04) |

The canonical paper schema has no publication-status, CCF-ranking, ORCID, license or resource-link column. Reviewed status and optional details remain in each paper's `metadata_source` evidence object. DeepfakeGenome's accepted status is also projected through the existing reviewed `data/curated/publication_details.json` overlay into the paper and all map records, so the Published only filter excludes it. The supplied CCF claims (IJIS C, ICME B, NeurIPS A) were not materialized because this checkout has no pinned ranking registry. No schema field was added.

P1 and P3 have no reliably matched OpenAlex identifier in this transaction; P2 reuses `https://openalex.org/W4386172494`. Existing canonical institution IDs make new ROR lookup unnecessary. ORCIDs for P2 and P3 and an official P1/P2 implementation remain unverified. No author identity was merged by name.

P1 is a journal article in *International Journal of Intelligent Systems* (IJIS), volume 2025, issue 1, article 8530953, 23 pages, open access, special issue “Active Defense and Forensics Against Deepfake.” Its authors are **Ji Li** (ORCID `0009-0005-6211-5182`) and **Kai Wang** (ORCID `0000-0003-0053-3352`), in that order. Wiley lists Beijing Chen as guest editor. The earlier Ji Li/Kai Wang ICMV 2024 conference paper, *Detecting Computer-Generated Images by Using Only Real Images*, has proceedings DOI `10.1117/12.3055092` (2025) and [HAL record](https://hal.science/hal-04751823). The journal's implementation and preprint remain unverified. [Wiley article](https://onlinelibrary.wiley.com/doi/10.1155/int/8530953).

P2 is an IEEE conference paper, pages 1187–1192, Xplore document `10219617`, ICME held 2023-07-10 to 2023-07-14 in Brisbane; it was added to Xplore 2023-08-25. The arXiv version is the same contribution. Official code remains unverified. [IEEE record](https://ieeexplore.ieee.org/document/10219617/), [arXiv](https://arxiv.org/abs/2212.13466), [proceedings contents with author affiliations](https://www.proceedings.com/content/070/070326webtoc.pdf).

P3's official [NeurIPS listing](https://neurips.cc/Downloads/2026) establishes acceptance. The [arXiv paper](https://arxiv.org/abs/2611.06046) and [project page](https://huggingface.co/spaces/DeepfakeGenome/DFG_Page) establish authors and contribution. No official proceedings DOI, volume, pages, track or publisher identifier was verified. The [official codebase](https://huggingface.co/DeepfakeGenome/DeepfakeGenome_Codebase) documents training and evaluation; the [dataset repository](https://huggingface.co/datasets/DeepfakeGenome/DeepfakeGenome) provides newly generated samples, metadata and protocol files, and requires external datasets to reconstruct the complete benchmark. The dataset's DeepfakeGenome Academic Research License restricts use to non-commercial academic research; the code license remains unverified. Approximately 2 million images/frames cover 100 forgery algorithms: 92 integrated and eight new (BAGEL, GPT-4o, HART, HunyuanImage-2.1, HunyuanImage-3.0, Infinity, Nano Banana, Qwen-Image). Reported forgery categories are 48 entire-face synthesis, 18 face swapping, 18 face reenactment and 16 face editing. Reported architecture categories are 41 GAN, 35 diffusion, 13 closed-source, six CNN, three computer graphics and two visual autoregressive. The 100 sources are not all entire-image generators.

## Author-affiliation accounting

Canonical institutions are reused; no identity merge or new organization hierarchy was created. Mapping rows retain one raw affiliation string per organization and ordered author indices. P1's complete shared raw string is `GIPSA-Lab, CNRS, Grenoble INP, Univ. Grenoble Alpes, Grenoble, France`. The CNRS organization is confirmed, but its only canonical location is Paris; that paper-specific mapping is `needs_review` and excluded from the proposed public map to avoid placing a Grenoble affiliation in Paris. P3's Tencent Youtu Lab uses the existing canonical ID and confirmed historical Shanghai location in the preview; no Tencent corporate-headquarters geocoding was performed.

| Paper | Author order | Author | Raw affiliation organization | Canonical institution ID |
| --- | ---: | --- | --- | --- |
| P1 | 1 | Ji Li | GIPSA-Lab; CNRS; Grenoble INP; Univ. Grenoble Alpes | `institution:ab37cf6fbc2c38dd`; `institution:29645bb566fcd576`; `institution:475fa3f7d32d5d27`; `institution:ef7c68d6edbab550` |
| P1 | 2 | Kai Wang | GIPSA-Lab; CNRS; Grenoble INP; Univ. Grenoble Alpes | `institution:ab37cf6fbc2c38dd`; `institution:29645bb566fcd576`; `institution:475fa3f7d32d5d27`; `institution:ef7c68d6edbab550` |
| P2 | 1 | Huaming Wang | Jinan University, China | `institution:8632718a2c1444c6` |
| P2 | 2 | Jianwei Fei | Nanjing University of Information Science and Technology, China | `institution:0af8b0b3be8e7963` |
| P2 | 3 | Yunshu Dai | Nanjing University of Information Science and Technology, China | `institution:0af8b0b3be8e7963` |
| P2 | 4 | Lingyun Leng | Jinan University, China | `institution:8632718a2c1444c6` |
| P2 | 5 | Zhihua Xia | Jinan University, China | `institution:8632718a2c1444c6` |
| P3 | 1 | Shunli Wang | Tencent Youtu Lab | `institution:3e78e883c14f8bb8` |
| P3 | 2 | Xinyu Zhou | Shanghai Jiao Tong University | `institution:fccd5d0ac9cc52f9` |
| P3 | 3 | Yandan Zhao | Tencent Youtu Lab | `institution:3e78e883c14f8bb8` |
| P3 | 4 | Wenbin Liang | Shanghai Jiao Tong University; East China Normal University | `institution:fccd5d0ac9cc52f9`; `institution:a8d8c5fe60be3e65` |
| P3 | 5 | Taiping Yao | Tencent Youtu Lab | `institution:3e78e883c14f8bb8` |
| P3 | 6 | Ke-Yue Zhang | Tencent Youtu Lab | `institution:3e78e883c14f8bb8` |
| P3 | 7 | Zhiyuan Yan | Peking University | `institution:46e4866d3b2954ab` |
| P3 | 8 | Shouhong Ding | Tencent Youtu Lab | `institution:3e78e883c14f8bb8` |
| P3 | 9 | Lizhuang Ma | Shanghai Jiao Tong University | `institution:fccd5d0ac9cc52f9` |

P3 has nine ordered authors, four named organizations and ten raw author-affiliation pairs. The same nine authors and ten indices survived the temporary public preview export. Shunli Wang and Xinyu Zhou contributed equally; Shouhong Ding and Lizhuang Ma are corresponding authors.

## Taxonomy decisions

| Paper | Tasks | Image scopes | Research types | Primary evidence |
| --- | --- | --- | --- | --- |
| P1 | `detection` | `fully_generated` | `method` | Wiley method sections: real images plus color-transfer and elastic-transformation proxy fakes train a binary detector with CLIP adaptation and Donut loss. It is supervised, and no generator source classification is evaluated. |
| P2 | `detection` | `fully_generated` | `method` | IEEE abstract and arXiv sections 3–4: autoencoder GAN fingerprint extraction, gradient-reversal content suppression, fingerprint scaling/mixup and cross-GAN binary detection. Fingerprints are features, not evaluated source attribution. |
| P3 | `detection;source_attribution` | `fully_generated;generative_editing;deepfake` | `dataset;benchmark;analysis_study` | Protocol 1 evaluates binary detection; protocols 2–4 evaluate attribution and retrieval. Its entire-face synthesis and Face Editing subsets support the separate scopes. It integrates 92 datasets/algorithms and adds eight sources, defines four standardized protocols, and reports over 2,000 evaluations and ten findings. Its limitations state that it does not introduce a novel attribution framework. No spatial localization result was established. |

## Counts, guards and publication boundary

The transaction was replayed in an isolated worktree based on verified remote `main` at `a206dcf82773f54904c80de18ce161db78cfdcd0`. The unrelated dirty operational checkout was not changed or committed by this finalization attempt. The latest remote baseline has different totals from the earlier local checkout; the deltas below are from this remote baseline. “Formal published” follows the public Published only predicate: conference, journal or book, excluding an explicit `accepted` status.

| Measure | Remote baseline | Isolated candidate | Delta |
| --- | ---: | ---: | ---: |
| Canonical papers | 567 | 570 | +3 |
| Canonical confirmed | 537 | 540 | +3 |
| Canonical reviewed | 534 | 537 | +3 |
| Public papers | 706 | 709 | +3 |
| Formal published proxy | 586 | 588 | +2 |
| Explicit accepted | 26 | 27 | +1 |
| Mapped public papers | 629 | 632 | +3 |
| Eligible map relationships | 1,435 | 1,444 | +9 |

The candidate has each target paper exactly once in canonical and public paper lists; DeepfakeGenome has nine ordered authors, ten raw author-affiliation pairs, accepted status on its paper and four markers, and no formal proceedings DOI or formal paper URL. Its arXiv link remains available as the preprint version. P1's CNRS affiliation remains `needs_review` in canonical mappings, with no public Paris marker. Every baseline public paper identity and paper–institution map relationship remains present. The scoped export regenerates target records from canonical data and preserves every pre-existing public paper and map record field exactly; no pre-existing identity or relationship is removed. A second transaction preflight plans zero additions.

The clean baseline and candidate both yield zero public-preview errors and the same 97 warning signatures (after normalizing record positions): zero new warnings, zero removed warnings, and no target-paper warning. The strict command exits 1 in both cases because it treats historical warnings as failures. The repository's established publication path uses non-strict `scripts/validate_public_preview.py` (`.github/workflows/offline-regression.yml`, `docs/admin_workflow.md`); `docs/release_notes_current.md` explicitly records that strict mode intentionally remains nonzero on historical warnings. After regenerating the key-paper coverage artifact, the normal public validator passes. Canonical validation reports zero errors and zero duplicate candidates; its consistency warnings include Ji Li/Kai Wang because the accepted shared Grenoble affiliation names several organizations, with CNRS held for review. `scripts/audit_duplicate_papers.py` reports zero duplicate identities. Exclusion validation reports zero errors and two pre-existing restored-record warnings. The key-paper audit passes with unchanged checklist coverage and updated public totals.

## Historical successor and test contracts

Successor `three-paper-current-successor-v1` binds the current candidate to baseline commit `a206dcf82773f54904c80de18ce161db78cfdcd0` and tree `d38b3e4cac7ad4d2ccdebc0135d028c951b956c9`, while retaining the original B5-04 checkpoint, its scope manifest, the B4-08 predecessor descriptor, FR3 archival authority, and 171-decision historical ledger unchanged. The pinned [successor manifest](../tests/fixtures/three_paper_candidate_successor.json) records baseline and candidate SHA-256 for all affected canonical/public files and the decision ledger. [Verifier](../tests/three_paper_candidate_endpoint.py) checks the exact append-only canonical rows, one accepted publication fact, three new public IDs, nine new map relationships, all old public record fields, DeepfakeGenome's nine authors and ten pairs, accepted status, and held CNRS relationship. The existing [B4-08 adapter](../tests/b4_08_candidate_endpoint.py) calls this verifier only for changed current operands before serving the authenticated historical predecessor. Negative tests reject changed historical decisions, altered canonical rows, public removals, extra identities, changed unrelated public fields, and an unreviewed manifest. No historical expected hash was replaced.

The two stale count contracts are current-corpus assertions rather than immutable historical checkpoint assertions. [Current expectations](../tests/november_live_expectations.py) now retain the literal 706-paper predecessor values and derive the current totals from the verified +3 papers/+2 formal/+1 accepted/+9 relationships. The [publication-version test](../tests/test_november_publication_versions.py) still checks the old targeted-provenance statistics against the actual a206 public snapshot, then requires the exact +2 published/+1 accepted successor delta. Its journal-date assertion now checks the predecessor formal count plus two. Historical fixture counts in the older B5 tests remain untouched.

DeepfakeGenome has an official NeurIPS acceptance listing and an arXiv manuscript, but no verified formal proceedings URL, DOI, volume or pages. The status-aware test accepts that combination and still excludes the paper from Published only. Published versions retain their source-backed formal URLs. A preprint overlay now requires an explicit `acceptance_source` that is a non-arXiv URL included in its reviewed source list before it can gain accepted status; both `publication_type=preprint` and an existing `publication_status=preprint` are covered. DeepfakeGenome's fact names the official NeurIPS listing. Human review establishes what that URL proves; code validates that the reviewed receipt is explicit and distinct from the manuscript.

Independent diff review found that ordinary full regeneration would downgrade an unrelated paper's affiliation status and remove 19 old marker ambiguity flags. The [scoped public exporter](../scripts/three_paper_scoped_export.py) now takes the three target records from the canonical regeneration while retaining all 706 predecessor paper objects and 1,435 predecessor map objects exactly. Reviewer checks confirm zero changed old public objects; the original decision ledger and historical checkpoint files remain byte-identical. Review also identified the initial arXiv-only preprint test gap, which was fixed with explicit acceptance-source validation and positive/negative tests.

Reproduce the public projection from the isolated checkout by running the ordinary canonical exporter, the scoped projection, the coverage report, and the normal validator in order:

```sh
python3 scripts/export_public_preview.py --preserve-existing
python3 scripts/three_paper_scoped_export.py --apply
python3 scripts/audit_key_paper_coverage.py
python3 scripts/validate_public_preview.py
```

The scoped projection is idempotent; its read-only invocation reports three target papers, nine target relationships, and zero discarded unrelated field changes once applied. The B4-08 scoped-export tests run against an authenticated, sparse a206 predecessor view; the earlier targeted-provenance tests run against their exact bb5c release view. Both keep restricted historical checklists absent before and after fixture restoration. The FR3 Tier-2 inventory replays include only the exact reviewed P2 title-normalization test successor, pinned to both predecessor and current whole-file hashes, with a negative mutation test. Original historical test sources and receipts remain unchanged.

The recovered first complete CI run found stale historical test operands and the P2 source-title assertion. After those focused corrections, the complete suite had two FR3 Tier-2 inventory failures caused solely by the intentionally changed title test. The final exact CI command passed: **3,174 tests, 399 subtests, 8 established FR3 archival deselections, and 2 pre-existing pytest return-value warnings, in 2,259.42 seconds (37m39s)**. This is under the hosted 40-minute limit; no runtime cache, guard weakening or timeout change was made. The final independent read-only review found no remaining publication blocker. Normal public and canonical validators pass with zero errors; strict public validation has the same 97 historical warning signatures as baseline and zero new warnings. The staged-scope audit, normal fast-forward push, hosted CI, Pages deployment and live export checks are the remaining publication gates. The unrelated dirty operational checkout remains untouched.
