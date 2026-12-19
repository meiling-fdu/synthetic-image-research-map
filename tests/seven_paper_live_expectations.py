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
