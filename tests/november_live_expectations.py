"""Current live expectations after the December two-paper source-verification review."""
from tests import baseline_expectations as previous


CURRENT_REPOSITORY_BASELINE = {
    **previous.CURRENT_REPOSITORY_BASELINE,
    "public_unique_papers": 705,
    "public_map_source_papers": 628,
    "public_papers_with_map": 628,
    "public_papers_without_map": 77,
    "public_paper_institution_relationships": 1434,
}
CURRENT_CORPUS_COUNTS = {
    "public": 705, "formal": 585, "mapped": 628, "unmapped": 77,
    "relationship_rows": 1434, "unique_paper_institution_pairs": 1434,
}
PUBLICATION_TYPE_TOTALS = {"conference": 449, "journal": 161, "preprint": 94, "book": 1}
TASK_TOTALS = {"detection": 647, "source_attribution": 88, "localization": 49}
PUBLIC_PAPER_INSTITUTION_TYPE_TOTALS = {"university": 616, "research_unit": 139, "company": 129, "other": 27}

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

# The 30 reviewed additions contribute 24 methods, three datasets, four
# benchmarks and five analysis studies. The scoped ICLR addition contributes one method.
RESEARCH_TYPE_TOTALS = {
    "method": 603, "dataset": 149, "benchmark": 106,
    "analysis_study": 95, "survey": 21,
}
CURRENT_TAXONOMY_TOTALS = {**TASK_TOTALS, **RESEARCH_TYPE_TOTALS}
