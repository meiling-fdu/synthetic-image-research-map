# Public Preview Quality Report

Source: `web/data/public_preview_map_data.json`

This report describes map records, not a manually curated bibliography. One paper may produce multiple records when collaborators have multiple institutions.
Unique mapped papers are matched to `web/data/public_preview_papers.json` using the key-paper audit's conservative DOI → arXiv → OpenAlex → exact-title matcher.

## Dataset Metadata

| Field | Value |
| --- | --- |
| dataset_type | mixed_candidate_and_curated_public_preview |
| generated_from | OpenAlex candidate metadata and maintainer-confirmed curated mappings |
| public_preview_generated_at | 2026-11-29T11:39:08Z |
| venue_type_order | ["conference", "journal", "preprint", "book"] |
| warning | Contains automatically generated candidate records plus explicitly identified maintainer-confirmed curated markers. |

## Overview

| Metric | Count |
| --- | ---: |
| Map records | 1432 |
| Unique mapped papers | 626 |
| Unique institutions | 563 |
| Countries | 47 |
| arXiv/preprint records | 791 |
| Records with DOI | 1139 |
| Records with venue | 1428 |
| Records missing venue | 4 |
| Records missing paper URL | 0 |
| Records missing institution | 0 |
| Records missing coordinates | 0 |
| Records with `needs_review=true` | 0 |

## Records by Task

| Task | Records |
| --- | ---: |
| detection | 577 |
| source_attribution | 80 |
| localization | 38 |

## Records by Year

| Year | Records |
| --- | ---: |
| 2027 | 4 |
| 2026 | 248 |
| 2025 | 175 |
| 2024 | 100 |
| 2023 | 42 |
| 2022 | 15 |
| 2021 | 19 |
| 2020 | 12 |
| 2019 | 9 |
| 2018 | 2 |

## Top Venues

| Venue | Records |
| --- | ---: |
| IEEE/CVF Conference on Computer Vision and Pattern Recognition (CVPR) | 52 |
| International Conference on Machine Learning (ICML) | 28 |
| Advances in Neural Information Processing Systems (NeurIPS) | 27 |
| AAAI Conference on Artificial Intelligence (AAAI) | 24 |
| European Conference on Computer Vision (ECCV) | 19 |
| ACM International Conference on Multimedia (ACM MM) | 18 |
| International Conference on Learning Representations (ICLR) | 17 |
| IEEE/CVF International Conference on Computer Vision (ICCV) | 16 |
| IEEE/CVF Conference on Computer Vision and Pattern Recognition (CVPR) · Workshop | 14 |
| IEEE International Conference on Acoustics, Speech and Signal Processing (ICASSP) | 13 |

## Top Countries

| Country | Records |
| --- | ---: |
| China | 751 |
| United States | 190 |
| Italy | 91 |
| India | 56 |
| Germany | 43 |
| South Korea | 39 |
| Singapore | 33 |
| United Kingdom | 30 |
| France | 28 |
| Australia | 25 |

## Top Institutions

| Institution | Records |
| --- | ---: |
| Shanghai Jiao Tong University | 30 |
| Institute of Automation, Chinese Academy of Sciences | 23 |
| University of Chinese Academy of Sciences | 23 |
| Shenzhen University | 22 |
| Zhejiang University | 22 |
| Beijing Jiaotong University | 21 |
| University of Naples Federico II | 21 |
| Tsinghua University | 20 |
| University of Science and Technology of China | 20 |
| Fudan University | 18 |

## Records by Resolution Confidence

| Confidence | Records |
| --- | ---: |
| high | 1346 |
| medium | 86 |

## Potential quality issues

### Records missing venue

Count: **4**

- AI-Generated Image Detection: Challenges and Recent Advances (2026) - University of Naples Federico II; `curated-map:dde274193da1c0814177`
- AI-Generated Image Detection: Challenges and Recent Advances (2026) - Swiss federal Institute of Technology in Lausanne; `curated-map:5c81d0cf1e05f580d116`
- AI-Generated Image Detection: Challenges and Recent Advances (2026) - Centre for Research and Technology Hellas (CERTH); `curated-map:974352335e3aeee1efcb`
- AI-Generated Image Detection: Challenges and Recent Advances (2026) - Télécom Paris; `curated-map:8c8ae50d70107c3bb13d`

### Records missing URL

Count: **0**

None.

### Records missing institution

Count: **0**

None.

### Records missing coordinates

Count: **0**

None.

### Records with missing or unknown tasks

Count: **1**

- TWIGMA: A Dataset of AI-Generated Images with Metadata from Twitter (2023) - Stanford University; `openalex-candidate-dae59ecf24556992`

### Records with low or unresolved confidence

Count: **0**

None.
