"""Live deltas from the three scope exclusions and reviewed venue transitions."""
from tests import november_live_expectations as prior

BIBLIOGRAPHY_ONLY_PENDING_AFFILIATIONS = prior.BIBLIOGRAPHY_ONLY_PENDING_AFFILIATIONS
CURATED_PAPERS_AWAITING_COORDINATES = prior.CURATED_PAPERS_AWAITING_COORDINATES
CURRENT_REPOSITORY_BASELINE = prior.plus(prior.CURRENT_REPOSITORY_BASELINE, {
    "public_unique_papers": -3, "public_map_source_papers": -3,
    "public_papers_with_map": -3, "public_paper_institution_relationships": -5,
})
CURRENT_CORPUS_COUNTS = prior.plus(prior.CURRENT_CORPUS_COUNTS, {
    "public": -3, "formal": -2, "mapped": -3,
    "relationship_rows": -5, "unique_paper_institution_pairs": -5,
})
# Three journal exclusions, two MWSF proceedings and one formal preprint successor.
PUBLICATION_TYPE_TOTALS = prior.plus(prior.PUBLICATION_TYPE_TOTALS, {
    "conference": 3, "journal": -5, "preprint": -1,
})
TASK_TOTALS = prior.plus(prior.TASK_TOTALS, {"detection": -3, "localization": -1})
# Three scope exclusions plus four papers whose only university links
# were private. test_public_site verifies the independent prior records.
PUBLIC_PAPER_INSTITUTION_TYPE_TOTALS = prior.plus(
    prior.PUBLIC_PAPER_INSTITUTION_TYPE_TOTALS, {"university": -3 - 4, "research_unit": -1}
)


# OPS-R1 restores Fourier at its existing institution. CLIP-BCP gains the only
# additional institution, mapped paper and relationship. R2 and R3 are private.
from tests import baseline_expectations as registry

CLIP_BCP = ("CLIP-BCP: Generalizable AI-Generated Image Detection via CLIP Mid-Layer "
            "Representations and Bright Channel Prior")
assert CLIP_BCP in BIBLIOGRAPHY_ONLY_PENDING_AFFILIATIONS
BIBLIOGRAPHY_ONLY_PENDING_AFFILIATIONS = BIBLIOGRAPHY_ONLY_PENDING_AFFILIATIONS - {CLIP_BCP}
CURRENT_REPOSITORY_BASELINE = prior.plus(CURRENT_REPOSITORY_BASELINE, {
    "public_map_source_papers": 1, "public_papers_with_map": 1, "public_papers_without_map": -1,
    "public_paper_institution_relationships": 1, "total_institution_registry_rows": 1,
    "active_canonical_institutions": 1,
})
CURRENT_CORPUS_COUNTS = prior.plus(CURRENT_CORPUS_COUNTS, {
    "mapped": 1, "unmapped": -1, "relationship_rows": 1, "unique_paper_institution_pairs": 1,
})
PUBLIC_PAPER_INSTITUTION_TYPE_TOTALS = prior.plus(
    PUBLIC_PAPER_INSTITUTION_TYPE_TOTALS, {"university": 1}
)
CANONICAL_INSTITUTION_STATUS_TOTALS = prior.plus(
    registry.CANONICAL_INSTITUTION_STATUS_TOTALS, {"active": 1}
)
CANONICAL_INSTITUTION_TYPE_TOTALS = prior.plus(
    registry.CANONICAL_INSTITUTION_TYPE_TOTALS, {"university": 1}
)
ACTIVE_CANONICAL_INSTITUTION_TYPE_TOTALS = prior.plus(
    registry.ACTIVE_CANONICAL_INSTITUTION_TYPE_TOTALS, {"university": 1}
)
