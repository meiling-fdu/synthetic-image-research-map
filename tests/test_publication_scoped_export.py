"""B4-08 publication projection: exact causal delta and fail-closed controls."""
import copy
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

from scripts import publication_scoped_export as scoped

ROOT = Path(__file__).resolve().parents[1]


class PublicationScopedExportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.original = [json.loads(scoped.git(ROOT, "show", scoped.BASELINE + ":" + p))
                        for p in scoped.OUTPUTS]
        cls.output, cls.changes = scoped.derive(ROOT)

    def hosted_git(self, extra=(), tracked=()):
        original = scoped.git
        def read(root, *args):
            if args == ("ls-files", "--others", "--exclude-standard", "--", "data"):
                # Same committed checkout/fixtures, but no private info/exclude
                # entries: this is the exact hosted untracked-data query.
                raw = original(root, "ls-files", "--others", "--exclude-per-directory=.gitignore", "--", "data")
                return raw + "".join(p+"\n" for p in extra).encode()
            raw = original(root, *args)
            if args == ("diff", "--name-only", scoped.BASELINE, "--", "data"):
                raw += "".join(p+"\n" for p in tracked).encode()
            return raw
        return read

    def restored_fixture(self):
        from scripts.restore_historical_test_fixtures import legacy_entries
        candidates = [e["path"] for e in legacy_entries(ROOT)
                      if e["path"].startswith("data/processed/neurips_2026_targeted_gap_fill_2026_10/staged/")]
        self.assertEqual(len(candidates), 5)
        return ROOT / candidates[0]

    def test_hosted_restored_fixture_inputs_are_authenticated(self):
        from scripts.restore_historical_test_fixtures import restore
        self.assertEqual(restore(ROOT, check=True)["verified_inputs"], 117)
        with patch.object(scoped, "git", self.hosted_git()):
            output, changes = scoped.derive(ROOT)
        self.assertEqual(output, self.output)
        self.assertEqual(changes, self.changes)

    def test_hosted_fixture_boundary_rejects_arbitrary_data_additions(self):
        for path in ("data/raw/unreviewed.json", "data/processed/unreviewed.csv"):
            with self.subTest(path=path), patch.object(scoped, "git", self.hosted_git(extra=(path,))):
                with self.assertRaisesRegex(scoped.ScopedExportError, "Unexpected data"):
                    scoped.authenticate(ROOT)

    def test_tracked_fixture_changes_are_never_exempted(self):
        path = self.restored_fixture().relative_to(ROOT).as_posix()
        with patch.object(scoped, "git", self.hosted_git(tracked=(path,))):
            with self.assertRaisesRegex(scoped.ScopedExportError, "Unexpected data"):
                scoped.authenticate(ROOT)

    def test_modified_restored_fixture_is_rejected(self):
        path = self.restored_fixture()
        read = Path.read_bytes
        def modified(target):
            raw = read(target)
            return raw+b"changed" if target == path else raw
        with patch.object(scoped, "git", self.hosted_git()), patch.object(Path, "read_bytes", modified):
            with self.assertRaisesRegex(scoped.ScopedExportError, "Unauthenticated restored"):
                scoped.authenticate(ROOT)

    def test_incomplete_fixture_restoration_is_rejected(self):
        path = self.restored_fixture()
        exists = Path.exists
        with patch.object(scoped, "git", self.hosted_git()), patch.object(Path, "exists", lambda p: False if p == path else exists(p)):
            with self.assertRaisesRegex(scoped.ScopedExportError, "Unauthenticated restored"):
                scoped.authenticate(ROOT)

    def test_changed_restoration_metadata_is_rejected(self):
        from scripts.restore_historical_test_fixtures import MANIFEST, PREFLIGHT
        read = Path.read_bytes
        for relative in (MANIFEST, PREFLIGHT):
            with self.subTest(path=relative), patch.object(scoped, "git", self.hosted_git()), patch.object(Path, "read_bytes", lambda p: b"{}" if p == ROOT/relative else read(p)):
                with self.assertRaisesRegex(scoped.ScopedExportError, "Unreviewed historical fixture"):
                    scoped.authenticate(ROOT)

    def test_three_corrections_and_global_ijcv_effect(self):
        expected = {
            "curated:65b4acebdefa6c9c0799": ("venue:journal-on-information-security", "", 2026),
            "curated:614691667df5cf7a50f0": ("venue:international-journal-of-computer-vision", "IJCV", 2025),
            "curated:3e707a16418405139945": ("venue:cvpr", "CVPR", 2026),
            "curated:2d474221e1ddbead5974": ("venue:international-journal-of-computer-vision", "IJCV", 2026),
        }
        changed = {c["id"] for c in self.changes if c["output"] == scoped.OUTPUTS[0]}
        self.assertEqual(changed, set(expected))
        records = {r["paper_id"]:r for r in self.output[0]["records"] if r.get("paper_id") in expected}
        for key, (venue, acronym, year) in expected.items():
            with self.subTest(paper=key):
                self.assertEqual(records[key]["venue_id"], venue)
                self.assertEqual(records[key].get("venue_acronym", ""), acronym)
                self.assertEqual(records[key]["year"], year)
        self.assertEqual(records["curated:3e707a16418405139945"]["venue_track"], "Main")

    def test_all_unrelated_records_fields_and_relationships_unchanged(self):
        for original, output in zip(self.original, self.output):
            self.assertEqual(len(original["records"]),len(output["records"]))
            self.assertEqual({k:v for k,v in original.items() if k != "records"},
                             {k:v for k,v in output.items() if k != "records"})
            for before, after in zip(original["records"],output["records"]):
                self.assertEqual({k:v for k,v in before.items() if k not in scoped.PUBLICATION_FIELDS},
                                 {k:v for k,v in after.items() if k not in scoped.PUBLICATION_FIELDS})
                x,y=copy.deepcopy(before.get("metadata_status",{})),copy.deepcopy(after.get("metadata_status",{}))
                for status in (x,y):status.get("field_overrides",{}).pop("venue",None)
                self.assertEqual(x,y)

    def test_nine_exact_decisions_and_two_open_holds(self):
        scope, _ = scoped.authenticate(ROOT)
        self.assertEqual(len(scope["actions"]),9)
        self.assertEqual({a["review_id"] for a in scope["actions"] if a["formal_row"]["action"]=="unresolved"},
                         {"P224","P369"})

    def test_projection_is_repeatable(self):
        self.assertEqual(scoped.derive(ROOT),(self.output,self.changes))

    def test_serialized_projection_is_stable_across_hash_seeds(self):
        code=("from scripts.publication_scoped_export import derive;from pathlib import Path;"
              "import hashlib,json;print(hashlib.sha256(json.dumps(derive(Path('.'))[0],"
              "ensure_ascii=False,indent=2).encode()).hexdigest())")
        observed=[]
        for seed in ("1","2"):
            observed.append(subprocess.check_output([sys.executable,"-B","-c",code],cwd=ROOT,
                env={**os.environ,"PYTHONDONTWRITEBYTECODE":"1","PYTHONHASHSEED":seed}))
        self.assertEqual(observed[0],observed[1])

    def test_wrong_baseline_rejected(self):
        with self.assertRaisesRegex(scoped.ScopedExportError,"baseline"):
            scoped.authenticate(ROOT,"0"*40)

    def test_missing_or_changed_resolver_evidence_rejected(self):
        scope,_=scoped.authenticate(ROOT)
        path=ROOT/next(iter(scope["resolver_evidence"]))
        original=Path.read_bytes
        def changed(p):
            return b"{}" if p==path else original(p)
        with patch.object(Path,"read_bytes",changed):
            with self.assertRaisesRegex(scoped.ScopedExportError,"resolver evidence bytes"):
                scoped.authenticate(ROOT)

    def test_ignored_extra_resolver_input_rejected(self):
        glob=Path.glob
        def extra(path,pattern):
            values=list(glob(path,pattern))
            if path==ROOT/"data/raw/venue_audit_crossref" and pattern=="*.json":
                values.append(path/"unreviewed.json")
            return iter(values)
        with patch.object(Path,"glob",extra):
            with self.assertRaisesRegex(scoped.ScopedExportError,"evidence inventory"):
                scoped.authenticate(ROOT)

    def test_changed_scope_receipt_rejected(self):
        read=Path.read_bytes
        def changed(path):
            return b"{}" if path == ROOT/scoped.SCOPE_PATH else read(path)
        with patch.object(Path,"read_bytes",changed):
            with self.assertRaisesRegex(scoped.ScopedExportError,"scope receipt"):
                scoped.authenticate(ROOT)

    def test_unauthorized_authoritative_bytes_rejected(self):
        read=Path.read_bytes
        def changed(path):
            raw=read(path)
            return raw+b"\n" if path == ROOT/scoped.SOURCES[0] else raw
        with patch.object(Path,"read_bytes",changed):
            with self.assertRaisesRegex(scoped.ScopedExportError,"Unauthorized candidate"):
                scoped.authenticate(ROOT)

    def test_unrelated_source_delta_rejected(self):
        original=scoped.git
        def changed(root,*args):
            raw=original(root,*args)
            return raw+b"data/curated/paper_taxonomy.csv\n" if args[:2]==("diff","--name-only") else raw
        with patch.object(scoped,"git",changed):
            with self.assertRaisesRegex(scoped.ScopedExportError,"Unexpected data"):
                scoped.authenticate(ROOT)

    def test_candidate_resolver_author_drift_rejected(self):
        project=scoped.project
        calls=[]
        def changed(*args):
            value=project(*args);calls.append(True)
            if len(calls)==2:value[0]["records"][0]["authors"]=[{"name":"unapproved"}]
            return value
        with patch.object(scoped,"project",changed):
            with self.assertRaisesRegex(scoped.ScopedExportError,"Unexpected candidate resolver drift"):
                scoped.derive(ROOT)

    def test_stale_public_destination_rejected_without_writing(self):
        read=Path.read_bytes
        def changed(path):
            if path==ROOT/scoped.OUTPUTS[0]:
                value=copy.deepcopy(self.original[0]);value["records"][0]["title"]="stale"
                return json.dumps(value).encode()
            return read(path)
        with patch.object(scoped,"derive",return_value=(self.output,self.changes)):
            with patch.object(Path,"read_bytes",changed):
                with self.assertRaisesRegex(scoped.ScopedExportError,"Stale or unauthorized"):
                    scoped.run(ROOT)

    def test_reordered_successor_is_a_stale_destination(self):
        read=Path.read_bytes
        def changed(path):
            if path==ROOT/scoped.OUTPUTS[0]:
                value=copy.deepcopy(self.output[0]);value["records"].reverse()
                return json.dumps(value).encode()
            return read(path)
        with patch.object(scoped,"derive",return_value=(self.output,self.changes)):
            with patch.object(Path,"read_bytes",changed):
                with self.assertRaisesRegex(scoped.ScopedExportError,"Stale or unauthorized"):
                    scoped.run(ROOT)

    def test_wrong_marker_canonical_value_is_rejected(self):
        project=scoped.project;calls=[]
        def changed(*args):
            value=project(*args);calls.append(True)
            if len(calls)==2:
                marker=next(r for r in value[1]["records"] if r.get("title","").startswith("Towards Generalizable AI-Generated Image Detection via Image-Adaptive"))
                marker["venue_acronym"]="WRONG"
            return value
        with patch.object(scoped,"project",changed):
            with self.assertRaisesRegex(scoped.ScopedExportError,"Canonical result"):
                scoped.derive(ROOT)

    def test_identical_projection_reordering_is_rejected(self):
        project=scoped.project
        def changed(*args):
            value=project(*args);value[0]["records"].reverse();return value
        with patch.object(scoped,"project",changed):
            with self.assertRaisesRegex(scoped.ScopedExportError,"identity/order"):
                scoped.derive(ROOT)


if __name__ == "__main__":
    unittest.main()
