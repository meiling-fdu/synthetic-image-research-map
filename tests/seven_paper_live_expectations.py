"""Live December literature deltas over the authenticated c158068 release.

Historical expectation modules retain their predecessor values. The exact
paper, mapping, and public-object additions are checked by the seven-paper
candidate endpoint before historical replay is allowed.
"""

from tests import release_live_expectations as prior


def plus(before, delta):
    return {key: value + delta.get(key, 0) for key, value in before.items()}


CURRENT_REPOSITORY_BASELINE = plus(prior.CURRENT_REPOSITORY_BASELINE, {
    "public_unique_papers": 4,
    "public_map_source_papers": 2,
    "public_papers_with_map": 2,
    "public_papers_without_map": 2,
    "public_paper_institution_relationships": 4,
})
CURRENT_CORPUS_COUNTS = plus(prior.CURRENT_CORPUS_COUNTS, {
    "public": 4,
    "formal": 1,
    "mapped": 2,
    "unmapped": 2,
    "relationship_rows": 4,
    "unique_paper_institution_pairs": 4,
})
PUBLICATION_TYPE_TOTALS = plus(prior.PUBLICATION_TYPE_TOTALS, {
    "conference": 2,
    "preprint": 2,
})
TASK_TOTALS = plus(prior.TASK_TOTALS, {
    "detection": 2,
    "source_attribution": 2,
})
PUBLIC_PAPER_INSTITUTION_TYPE_TOTALS = plus(
    prior.PUBLIC_PAPER_INSTITUTION_TYPE_TOTALS, {"university": 2}
)
BIBLIOGRAPHY_ONLY_PENDING_AFFILIATIONS = (
    prior.BIBLIOGRAPHY_ONLY_PENDING_AFFILIATIONS | {
        "PatchDPS: Patch-Wise Dual-Perturbation Sensitivity for Training-Free AI-Generated Image Detection",
        "Stability-Weighted Direction Regularization Disentangles Generator Shortcuts from Detection Signal",
    }
)
CURATED_PAPERS_AWAITING_COORDINATES = prior.CURATED_PAPERS_AWAITING_COORDINATES

# One published conference paper, one accepted conference paper, and two
# preprints. Accepted is excluded from the formal-publication count.
STATUS_ADDITIONS = {"published": 1, "accepted": 1, "preprint": 2}

# Four publisher bylines supersede ten automatic candidates. Only five
# confirmed geographic relationships survive. BISTU awaits a campus decision.
CURRENT_REPOSITORY_BASELINE = plus(CURRENT_REPOSITORY_BASELINE, {
    "public_map_source_papers": -1, "public_papers_with_map": -1,
    "public_papers_without_map": 1, "public_paper_institution_relationships": -5,
    "total_institution_registry_rows": 6, "active_canonical_institutions": 6,
})
CURRENT_CORPUS_COUNTS = plus(CURRENT_CORPUS_COUNTS, {
    "mapped": -1, "unmapped": 1, "relationship_rows": -5,
    "unique_paper_institution_pairs": -5,
})
PUBLIC_PAPER_INSTITUTION_TYPE_TOTALS = plus(
    PUBLIC_PAPER_INSTITUTION_TYPE_TOTALS, {"research_unit": 1, "company": 2, "other": -4}
)
CURATED_PAPERS_AWAITING_COORDINATES = CURATED_PAPERS_AWAITING_COORDINATES | {
    "Optimized Frequency Collaborative Strategy Drives AI Image Detection"
}
CANONICAL_INSTITUTION_STATUS_TOTALS = plus(prior.CANONICAL_INSTITUTION_STATUS_TOTALS, {"active": 6})
CANONICAL_INSTITUTION_TYPE_TOTALS = plus(
    prior.CANONICAL_INSTITUTION_TYPE_TOTALS, {"research_unit": 3, "company": 3}
)
ACTIVE_CANONICAL_INSTITUTION_TYPE_TOTALS = plus(
    prior.ACTIVE_CANONICAL_INSTITUTION_TYPE_TOTALS, {"research_unit": 3, "company": 3}
)

# The reviewed Amity split adds one active university without new relationships.
CURRENT_REPOSITORY_BASELINE = plus(CURRENT_REPOSITORY_BASELINE, {
    "total_institution_registry_rows": 1, "active_canonical_institutions": 1,
})
CANONICAL_INSTITUTION_STATUS_TOTALS = plus(CANONICAL_INSTITUTION_STATUS_TOTALS, {"active": 1})
CANONICAL_INSTITUTION_TYPE_TOTALS = plus(CANONICAL_INSTITUTION_TYPE_TOTALS, {"university": 1})
ACTIVE_CANONICAL_INSTITUTION_TYPE_TOTALS = plus(
    ACTIVE_CANONICAL_INSTITUTION_TYPE_TOTALS, {"university": 1}
)

# Register three existing public IDs. Two redundant credits leave the map.
CURRENT_REPOSITORY_BASELINE = plus(CURRENT_REPOSITORY_BASELINE, {
    "total_institution_registry_rows": 3, "active_canonical_institutions": 3,
    "public_paper_institution_relationships": -2, "institution_aliases": 4,
})
CURRENT_CORPUS_COUNTS = plus(CURRENT_CORPUS_COUNTS, {
    "relationship_rows": -2, "unique_paper_institution_pairs": -2,
})
CANONICAL_INSTITUTION_STATUS_TOTALS = plus(CANONICAL_INSTITUTION_STATUS_TOTALS, {"active": 3})
REGISTERED_TYPES = {"university": 1, "research_unit": 2}
CANONICAL_INSTITUTION_TYPE_TOTALS = plus(CANONICAL_INSTITUTION_TYPE_TOTALS, REGISTERED_TYPES)
ACTIVE_CANONICAL_INSTITUTION_TYPE_TOTALS = plus(
    ACTIVE_CANONICAL_INSTITUTION_TYPE_TOTALS, REGISTERED_TYPES
)
PUBLIC_PAPER_INSTITUTION_TYPE_TOTALS = plus(
    PUBLIC_PAPER_INSTITUTION_TYPE_TOTALS, {"research_unit": 1, "other": -2}
)

# Three published detection papers, 7 + 3 + 2 verified institutions.
CURRENT_REPOSITORY_BASELINE = plus(CURRENT_REPOSITORY_BASELINE, {
    "public_unique_papers": 3, "public_map_source_papers": 3,
    "public_papers_with_map": 3, "public_paper_institution_relationships": 12,
    "total_institution_registry_rows": 2, "active_canonical_institutions": 2,
})
CURRENT_CORPUS_COUNTS = plus(CURRENT_CORPUS_COUNTS, {
    "public": 3, "formal": 3, "mapped": 3, "relationship_rows": 12,
    "unique_paper_institution_pairs": 12,
})
PUBLICATION_TYPE_TOTALS = plus(PUBLICATION_TYPE_TOTALS, {"conference": 3})
TASK_TOTALS = plus(TASK_TOTALS, {"detection": 3})
STATUS_ADDITIONS = plus(STATUS_ADDITIONS, {"published": 3})
PUBLIC_PAPER_INSTITUTION_TYPE_TOTALS = plus(
    PUBLIC_PAPER_INSTITUTION_TYPE_TOTALS, {"university": 3, "company": 2, "research_unit": 1}
)
CANONICAL_INSTITUTION_STATUS_TOTALS = plus(CANONICAL_INSTITUTION_STATUS_TOTALS, {"active": 2})
for_new_institutions = {"university": 1, "research_unit": 1}
CANONICAL_INSTITUTION_TYPE_TOTALS = plus(CANONICAL_INSTITUTION_TYPE_TOTALS, for_new_institutions)
ACTIVE_CANONICAL_INSTITUTION_TYPE_TOTALS = plus(
    ACTIVE_CANONICAL_INSTITUTION_TYPE_TOTALS, for_new_institutions
)

# Two reviewed automatic credits now have registry entries. Both previously
# contributed to the "other" filter. No paper or marker was added.
CURRENT_REPOSITORY_BASELINE = plus(CURRENT_REPOSITORY_BASELINE, {
    "total_institution_registry_rows": 2, "active_canonical_institutions": 2,
    "institution_aliases": 5,
})
CANONICAL_INSTITUTION_STATUS_TOTALS = plus(CANONICAL_INSTITUTION_STATUS_TOTALS, {"active": 2})
CANONICAL_INSTITUTION_TYPE_TOTALS = plus(CANONICAL_INSTITUTION_TYPE_TOTALS, {"university": 2})
ACTIVE_CANONICAL_INSTITUTION_TYPE_TOTALS = plus(
    ACTIVE_CANONICAL_INSTITUTION_TYPE_TOTALS, {"university": 2}
)
PUBLIC_PAPER_INSTITUTION_TYPE_TOTALS = plus(
    PUBLIC_PAPER_INSTITUTION_TYPE_TOTALS, {"university": 2, "other": -2}
)
