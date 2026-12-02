"""The Admin API exposes taxonomy arrays even when its CSV input uses strings."""

import csv
import json
import tempfile
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest.mock import patch

from scripts.paper_taxonomy import PaperTaxonomyError
from scripts.curated_papers import CuratedPaperError
from scripts.serve_admin import paper_summary
from tests import test_paper_metadata_editing as metadata_tests


class AdminMetadataTaxonomyContractTests(unittest.TestCase):
    def test_paper_summary_normalizes_csv_taxonomy(self):
        summary = paper_summary({
            "tasks": "detection;localization",
            "image_scopes": "fully_generated;generative_editing",
            "research_types": "method;analysis_study",
        })
        self.assertEqual(summary["tasks"], ["detection", "localization"])
        self.assertEqual(summary["image_scopes"], ["fully_generated", "generative_editing"])
        self.assertEqual(summary["research_types"], ["method", "analysis_study"])

    def test_summary_accepts_arrays_empty_and_null_and_rejects_unknown(self):
        cases = (
            ({"tasks": ["localization", "detection"], "image_scopes": [],
              "research_types": None},
             (["detection", "localization"], [], [])),
            ({"tasks": "", "image_scopes": None, "research_types": "survey"},
             ([], [], ["survey"])),
        )
        for record, expected in cases:
            with self.subTest(record=record):
                summary = paper_summary(record)
                self.assertEqual(tuple(summary[field] for field in
                    ("tasks", "image_scopes", "research_types")), expected)
        with self.assertRaises(PaperTaxonomyError):
            paper_summary({"tasks": "unreviewed_new_task"})
        with self.assertRaises(PaperTaxonomyError):
            paper_summary({"tasks": ["detection", 4]})

    def test_existing_paper_save_review_and_reload_keep_arrays_and_csv(self):
        helper = metadata_tests.PaperMetadataEditingTests()
        with tempfile.TemporaryDirectory() as directory:
            with helper.metadata_server(directory, [], original_overrides={
                **metadata_tests.chi_venue_fields(), "doi": "10.1145/3770916",
                "curation_status": "needs_review", "review_status": "pending",
            }) as (base, original, path, _links, identifier):
                initial = helper.metadata_request(base, "/api/dashboard")["data"]
                self.assertEqual(initial["papers_needing_curation"]["count"], 1)
                self.assertEqual(initial["action_queues"]["publication_venues"]["count"], 1)
                self.assertEqual(initial["papers"][0]["tasks"], ["source_attribution"])
                self.assertEqual(initial["papers"][0]["image_scopes"], ["fully_generated"])
                self.assertEqual(initial["papers"][0]["research_types"], ["method"])
                edited = {
                    "id": identifier,
                    "title": "A Principled Survey, Reviewed",
                    "tasks": ["detection", "localization"],
                    "image_scopes": ["fully_generated", "generative_editing"],
                    "research_types": ["method", "analysis_study"],
                    "curation_status": "confirmed", "review_status": "reviewed",
                    "venue_review_confirmed": True,
                    "venue_review_note": "Publisher proceedings checked for this fixture.",
                }
                response = helper.metadata_request(base, "/api/paper/metadata/update", edited)
                self.assertTrue(response["saved"])
                expected = {field: edited[field] for field in
                    ("tasks", "image_scopes", "research_types")}
                for key in ("paper", "paper_summary"):
                    self.assertEqual({field: response["data"][key][field]
                        for field in expected}, expected)
                with path.open(newline="", encoding="utf-8") as handle:
                    saved = next(csv.DictReader(handle))
                self.assertEqual(saved["tasks"], "detection;localization")
                self.assertEqual(saved["image_scopes"], "fully_generated;generative_editing")
                self.assertEqual(saved["research_types"], "method;analysis_study")
                self.assertEqual(saved["curation_status"], "confirmed")
                self.assertEqual(saved["title"], edited["title"])
                with (Path(directory) / "review_decisions.csv").open(newline="", encoding="utf-8") as handle:
                    decisions = list(csv.DictReader(handle))
                self.assertEqual(len(decisions), 1)
                self.assertEqual(decisions[0]["review_queue"], "publication_venues")
                self.assertEqual(decisions[0]["action"], "no_action_after_review")
                detail = helper.metadata_request(base, "/api/paper/metadata?id=" + identifier)["data"]
                self.assertEqual({field: detail["effective_record"][field]
                    for field in expected}, expected)
                self.assertEqual({field: detail["curated_record"][field]
                    for field in expected}, expected)
                paper_view = helper.metadata_request(base, "/api/paper?id=" + identifier)["paper"]
                self.assertEqual({field: paper_view[field] for field in expected}, expected)
                self.assertEqual({field: paper_view["curated_record"][field]
                    for field in expected}, expected)
                reloaded = helper.metadata_request(base, "/api/dashboard")["data"]
                self.assertEqual(reloaded["papers_needing_curation"]["count"], 0)
                self.assertEqual(reloaded["action_queues"]["publication_venues"]["count"], 0)
                self.assertEqual({field: reloaded["papers"][0][field]
                    for field in expected}, expected)
                filtered = helper.metadata_request(base, "/api/papers?curation_status=confirmed")
                self.assertEqual(filtered["count"], 1)
                self.assertEqual(filtered["records"][0]["tasks"], edited["tasks"])

    def test_invalid_taxonomy_rejects_save_and_preserves_csv(self):
        helper = metadata_tests.PaperMetadataEditingTests()
        with tempfile.TemporaryDirectory() as directory:
            with helper.metadata_server(directory, []) as (base, _original, path, _links, identifier):
                before = path.read_bytes()
                with self.assertRaises(urllib.error.HTTPError) as caught:
                    helper.metadata_request(base, "/api/paper/metadata/update", {
                        "id": identifier, "tasks": ["detection", "unknown_task"]})
                response = json.loads(caught.exception.read())
                caught.exception.close()
                self.assertFalse(response["saved"])
                self.assertEqual(path.read_bytes(), before)

    def test_metadata_update_requires_array_taxonomy(self):
        helper = metadata_tests.PaperMetadataEditingTests()
        with tempfile.TemporaryDirectory() as directory:
            with helper.metadata_server(directory, []) as (base, _original, path, _links, identifier):
                before = path.read_bytes()
                request = urllib.request.Request(
                    base + "/api/paper/metadata/update",
                    data=json.dumps({"id": identifier, "tasks": "detection"}).encode(),
                    method="POST",
                    headers={"X-Admin-Token": "test-token", "Content-Type": "application/json"},
                )
                with self.assertRaises(urllib.error.HTTPError) as caught:
                    urllib.request.urlopen(request, timeout=3)
                response = json.loads(caught.exception.read())
                caught.exception.close()
                self.assertIn("tasks must be an array", response["errors"])
                self.assertEqual(path.read_bytes(), before)

    def test_backend_save_failure_preserves_csv(self):
        helper = metadata_tests.PaperMetadataEditingTests()
        with tempfile.TemporaryDirectory() as directory:
            with helper.metadata_server(directory, []) as (base, _original, path, _links, identifier):
                before = path.read_bytes()
                with patch("scripts.serve_admin.update_curated_paper", side_effect=CuratedPaperError("fixture write failed")):
                    with self.assertRaises(urllib.error.HTTPError) as caught:
                        helper.metadata_request(base, "/api/paper/metadata/update", {
                            "id": identifier, "title": "Should not persist"})
                response = json.loads(caught.exception.read())
                caught.exception.close()
                self.assertFalse(response.get("saved", False))
                self.assertEqual(path.read_bytes(), before)


if __name__ == "__main__":
    unittest.main()
