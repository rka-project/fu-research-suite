"""Offline Fig1-Atlas joins against a frozen synthetic Git fixture."""
import contextlib
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch


ROOT = Path(os.environ.get("FU_RESEARCH_SUITE_ROOT", Path(__file__).resolve().parents[1] / "fu-research-suite"))
SCRIPT = ROOT / "skills/syssec-paper-guide/scripts/fig1_search.py"
SPEC = importlib.util.spec_from_file_location("fig1_fixture_cli", SCRIPT)
fig1 = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(fig1)


class AtlasFixture(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.paper_id = "icml26-90001"
        self.meta = self.root / "data" / "papers" / self.paper_id / "meta.json"
        self.meta.parent.mkdir(parents=True)
        self.index_row = {"id": self.paper_id, "title": "Archived occupancy fixture",
                          "role": "concept", "layout": "Stacked panels", "tags": ["occupancy"]}
        self.metadata = dict(self.index_row, caption="An illustrative occupancy timeline.",
                             license="CC BY 4.0", qc_flags=["bad_crop"],
                             links={"openreview": "https://example.org/record", "pdf": "https://example.org/file.pdf"})
        self.meta.write_text(json.dumps(self.metadata))
        (self.root / "data/index.jsonl").write_text(json.dumps(self.index_row) + "\n")
        self.git("init", "-q")
        self.git("add", "data")
        self.git("commit", "-qm", "frozen Atlas fixture")
        self.revision = self.git("rev-parse", "HEAD")
        self.pin = patch.object(fig1, "ATLAS_REVISION", self.revision)
        self.pin.start()
        self.addCleanup(self.pin.stop)

    def git(self, *args):
        return subprocess.check_output(["git", "-C", str(self.root), "-c", "user.name=Fixture",
                                        "-c", "user.email=fixture@example.invalid", "-c", "commit.gpgsign=false",
                                        *args], text=True).strip()

    def run_cli(self, *args, status=0):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            try:
                actual = fig1.main(list(args) + ["--json"])
            except SystemExit as exc:
                actual = exc.code
        self.assertEqual(actual, status)
        return json.loads(out.getvalue()) if out.getvalue() else None

    def show(self, *args, **kwargs):
        return self.run_cli("--full-atlas", "--atlas-root", str(self.root), "--show", self.paper_id,
                            *args, **kwargs)

    def test_full_catalog_and_frozen_metadata(self):
        digest = hashlib.sha256(self.meta.read_bytes()).hexdigest()
        self.meta.write_text('{"caption":"dirty/uncommitted"}')
        a = self.show()["atlas"]
        self.assertEqual((a["status"], a["revision"], a["caption"], a["qc_flags"], a["license"],
                          a["source_url"], a["metadata_sha256"]),
                         ("matched", self.revision, self.metadata["caption"], ["bad_crop"], "CC BY 4.0",
                          self.metadata["links"]["openreview"], digest))
        out = self.run_cli("--role", "concept", "--query", "occupancy fixture", "--top", "1", "--all",
                           "--full-atlas", "--atlas-root", str(self.root))
        self.assertEqual((out["results"][0]["id"], out["match_mode"], out["fallback"]),
                         (self.paper_id, "scored", False))

    def test_enrichment_leaves_default_pool_and_ranking_intact(self):
        args = ("--role", "problem-setup", "--query", "time series", "--top", "3")
        legacy = self.run_cli(*args)
        new = self.run_cli(*args, "--atlas-root", str(self.root))
        for result in new["results"]:
            status = result.pop("atlas")
            self.assertEqual(status["status"], "missing")
            self.assertIsNone(status["license"])
            self.assertIsNone(status["qc_flags"])
        self.assertNotIn("search_request", legacy)
        self.assertEqual(new.pop("search_request"), {"role": "problem-setup", "query": "time series",
                         "tags": None, "match_basis": "query_terms", "atlas_revision": self.revision})
        self.assertEqual(new, legacy)
        self.run_cli("--atlas-root", str(self.root), "--show", self.paper_id, status=1)

    def test_missing_license_and_qc_are_unknown_even_for_matched_id(self):
        for key in ("license", "qc_flags"):
            del self.metadata[key]
        self.meta.write_text(json.dumps(self.metadata))
        self.git("add", "data")
        self.git("commit", "-qm", "incomplete upstream metadata")
        with patch.object(fig1, "ATLAS_REVISION", self.git("rev-parse", "HEAD")):
            a = self.show()["atlas"]
        self.assertEqual(a["status"], "matched")
        self.assertIsNone(a["license"])
        self.assertIsNone(a["qc_flags"])

    def test_extra_corpus_cannot_borrow_another_papers_license(self):
        extra = self.root / "extra.jsonl"
        extra.write_text(json.dumps(dict(self.index_row, title="Different paper")) + "\n")
        a = self.run_cli("--corpus", str(extra), "--atlas-root", str(self.root),
                         "--show", self.paper_id)["atlas"]
        self.assertEqual(a["status"], "identity_mismatch")
        self.assertIsNone(a["license"])
        self.assertIsNone(a["metadata_sha256"])

    def test_untrusted_id_does_not_select_a_git_object_path(self):
        extra = self.root / "extra.jsonl"
        odd = "../" + self.paper_id
        extra.write_text(json.dumps(dict(self.index_row, id=odd)) + "\n")
        a = self.run_cli("--corpus", str(extra), "--atlas-root", str(self.root),
                         "--show", odd)["atlas"]
        self.assertEqual(a["status"], "missing")
        self.assertIsNone(a["caption"])

    def test_unmatched_layout_fallback_remains_explicit(self):
        out = self.run_cli("--atlas-root", str(self.root), "--role", "concept", "--query",
                           "qqzzxxvv", "--allow-role-fallback", "--top", "1")
        self.assertTrue(out["fallback"])
        self.assertEqual(out["match_mode"], "role_fallback")
        self.assertEqual(out["search_request"]["match_basis"], "role_fallback")
        self.assertEqual(out["search_request"]["query"], "qqzzxxvv")
        self.assertEqual(len(out["results"]), 1)

    def test_search_request_records_browsing_scored_and_empty_queries(self):
        for args, status, basis in [
            ([], 0, "catalog_browse"), (["--role", "pipeline"], 0, "role_only"),
            (["--tags", "jailbreak, threat-model"], 0, "tags"),
            (["--tags", "jailbreak, threat-model", "--query", "  time series  "], 0, "query_or_tags"),
            (["--role", "pipeline", "--query", "qqzzxxvv"], 1, "no_match")]:
            with self.subTest(args=args):
                data = self.run_cli("--atlas-root", str(self.root), "--top", "1", *args, status=status)
                request = data["search_request"]
                self.assertEqual(request["match_basis"], basis)
                for option in ("query", "role", "tags"):
                    key = "--" + option
                    self.assertEqual(request[option], args[args.index(key) + 1] if key in args else None)

    def test_full_index_requires_a_checkout_and_pinned_commit(self):
        self.run_cli("--full-atlas", status=2)
        with patch.object(fig1, "ATLAS_REVISION", "0" * 40):
            self.run_cli("--full-atlas", "--atlas-root", str(self.root), "--list-roles", status=2)

    def test_local_checkout_errors_do_not_fall_back_to_network(self):
        self.run_cli("--atlas-root", str(self.root / "absent"), status=2)
        command = [sys.executable, str(SCRIPT), "--atlas-root", str(self.root), "--full-atlas", "--json"]
        run = subprocess.run(command, text=True, capture_output=True)
        self.assertEqual(run.returncode, 2)
        self.assertIn("pinned Atlas commit", run.stderr)


if __name__ == "__main__":
    unittest.main()
