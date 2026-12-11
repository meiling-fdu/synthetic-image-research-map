"""Live corpus expectations from the authenticated two-paper predecessor plus P1–P3."""
from tests import baseline_expectations as previous

# The a206dcf predecessor remains a separately checkable 706-paper snapshot.
PREDECESSOR_REPOSITORY_BASELINE = {
    **previous.CURRENT_REPOSITORY_BASELINE,
    "public_unique_papers": 706,
    "public_map_source_papers": 629,
    "public_papers_with_map": 629,
    "public_papers_without_map": 77,
    "public_paper_institution_relationships": 1435,
}
PREDECESSOR_CORPUS_COUNTS = {
    "public": 706, "formal": 586, "mapped": 629, "unmapped": 77,
    "relationship_rows": 1435, "unique_paper_institution_pairs": 1435,
}
PREDECESSOR_PUBLICATION_TYPE_TOTALS = {"conference": 449, "journal": 162, "preprint": 94, "book": 1}
PREDECESSOR_TASK_TOTALS = {"detection": 648, "source_attribution": 88, "localization": 49}
PREDECESSOR_PUBLIC_INSTITUTION_TYPES = {"university": 617, "research_unit": 139, "company": 129, "other": 27}
PREDECESSOR_RESEARCH_TYPES = {"method": 604, "dataset": 149, "benchmark": 106,
                              "analysis_study": 95, "survey": 21}

# The exact IDs, append-only canonical rows, and public identity/relationship
# deltas are authenticated by tests.three_paper_candidate_endpoint.verify.
def plus(before, delta):
    return {key: value + delta.get(key, 0) for key, value in before.items()}


CURRENT_REPOSITORY_BASELINE = plus(PREDECESSOR_REPOSITORY_BASELINE, {
    "public_unique_papers": 3, "public_map_source_papers": 3,
    "public_papers_with_map": 3, "public_paper_institution_relationships": 9,
})
CURRENT_CORPUS_COUNTS = plus(PREDECESSOR_CORPUS_COUNTS, {
    "public": 3, "formal": 2, "mapped": 3,
    "relationship_rows": 9, "unique_paper_institution_pairs": 9,
})
PUBLICATION_TYPE_TOTALS = plus(PREDECESSOR_PUBLICATION_TYPE_TOTALS, {"conference": 2, "journal": 1})
TASK_TOTALS = plus(PREDECESSOR_TASK_TOTALS, {"detection": 3, "source_attribution": 1})
PUBLIC_PAPER_INSTITUTION_TYPE_TOTALS = plus(PREDECESSOR_PUBLIC_INSTITUTION_TYPES, {
    "university": 3, "research_unit": 1, "company": 1,
})

BIBLIOGRAPHY_ONLY_PENDING_AFFILIATIONS = previous.BIBLIOGRAPHY_ONLY_PENDING_AFFILIATIONS | {
    'CLIP-BCP: Generalizable AI-Generated Image Detection via CLIP Mid-Layer Representations and Bright Channel Prior',
    'Can Pixels Alone Reveal Image Origin? Minimax Limits and Learnable Interfaces for Passive Provenance',
    'Controllable Western Blot Image Synthesis for Scientific-Image Forensic Robustness Evaluation',
    'DEDCA: Test-Time Adaptation for Generalized AI-Generated Image Detection',
    'Deviating from Real and Aligning with Fake: An Asymmetric Evidence Comparison for RAG-Based AI-Generated Image Detection',
    'HARA: A Hierarchical Artifact-Aware Residual Adapter Framework for AI-Generated Image Detection',
    'HybridDet: Redistribution-Robust Visual Content Provenance for Information Credibility',
    'Less Is More: Fewer Tokens and Blocks Make AIGI Detection Faster and More Generalizable',
    'MLLM-Edit: Benchmarking Image Forgery Detection and Localization Under MLLM-Based Editing',
    'ManipShield: A Unified Framework for Image Manipulation Detection, Localization and Explanation',
    'SAGE: Semantic-Anchor-Guided Embedding for Generalized AI-Generated Image Detection',
    'SIGMA: Semantic-Difference Instruction-Grounding Mask Annotator for Text-Driven Image Manipulation Localization',
    'Smoothing the Semantic Landscape: Generalizable AI-Generated Image Detection via Text-Induced Flatness',
    'The Road Reaches Every Place, the Short Cut Only One: Self-Adversarial Shortcut Mitigation for AI-Generated Image Detection',
    'Too Aligned to Be Real: Detecting AI-Generated Images via Cross-Modal Alignment Shift',
    'Unified Forensic Preference Learning for Generalizable Synthetic Image Detection',
}

CURATED_PAPERS_AWAITING_COORDINATES = previous.CURATED_PAPERS_AWAITING_COORDINATES | {
    'From Detection to Localization: A Unified Forensics Framework for Fully Synthetic and Tampered Images',
}

# P1/P2 add methods; P3 adds a dataset, benchmark and analysis study.
RESEARCH_TYPE_TOTALS = plus(PREDECESSOR_RESEARCH_TYPES, {
    "method": 2, "dataset": 1, "benchmark": 1, "analysis_study": 1,
})
CURRENT_TAXONOMY_TOTALS = {**TASK_TOTALS, **RESEARCH_TYPE_TOTALS}
