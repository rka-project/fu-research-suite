import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(os.environ.get("FU_RESEARCH_SUITE_ROOT", Path(__file__).resolve().parents[1] / "fu-research-suite"))
CLI = ROOT / "skills/grounded-review-and-polish/scripts/preview_revision.py"


def sha(data):
    return hashlib.sha256(data).hexdigest()


class ExistingRevision(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.work = Path(temp.name)
        self.packet = self.work / "packet"
        self.packet.mkdir()
        self.base = b"Coauthor's protected line.\r\nThe receipt proves completion.\r\nKeep this qualifier."
        self.original = self.packet / "draft.tex"
        self.original.write_bytes(self.base)
        self.source = self.packet / "notes.txt"
        self.source.write_bytes(b"Slide 6: delivered; completion unknown.")
        self.edit = {"old": "proves completion", "new": "confirms delivery", "source_ids": ["S1"]}
        self.target = {"path": "draft.tex", "base_sha256": sha(self.base), "edits": [self.edit]}
        self.plan = {"version": 1, "sources": {"S1": {"path": "notes.txt", "sha256": sha(self.source.read_bytes()),
                                                     "locator": "slide 6"}}, "targets": [self.target]}
        self.candidate = self.work / "candidate"

    def preview(self, candidate=True):
        plan = self.work / "revision.json"
        plan.write_text(json.dumps(self.plan))
        cmd = [sys.executable, str(CLI), str(plan), "--root", str(self.packet)]
        if candidate:
            cmd.extend(["--candidate-dir", str(self.candidate)])
        return subprocess.run(cmd, capture_output=True)

    def test_existing_draft_keeps_unedited_bytes_and_native_line_endings(self):
        result = self.preview()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(b"+The receipt confirms delivery.", result.stdout)
        self.assertEqual(self.original.read_bytes(), self.base)
        self.assertEqual((self.candidate / "draft.tex").read_bytes(), self.base.replace(b"proves completion",b"confirms delivery"))

    def test_diff_only_creates_no_manuscript(self):
        self.assertEqual(self.preview(False).returncode, 0)
        self.assertFalse(self.candidate.exists())
        self.assertEqual(self.original.read_bytes(), self.base)

    def test_collaborator_edit_invalidates_a_frozen_plan(self):
        self.original.write_bytes(self.base + b" New coauthor edit.")
        self.assertEqual(self.preview().returncode, 1)
        self.assertFalse(self.candidate.exists())
        self.assertTrue(self.original.read_bytes().endswith(b" New coauthor edit."))

    def test_changed_evidence_invalidates_the_patch(self):
        self.source.write_text("Slide 6 replaced.")
        self.assertEqual(self.preview().returncode, 1)
        self.assertFalse(self.candidate.exists())

    def test_duplicate_and_overlapping_anchors_refused(self):
        self.original.write_text("aaaaa")
        self.target['base_sha256'] = sha(self.original.read_bytes())
        self.edit["old"] = "aaa"
        self.assertEqual(self.preview().returncode, 1)
        self.original.write_bytes(self.base)
        self.target['base_sha256'] = sha(self.base)
        self.edit["old"] = "proves completion"
        self.target['edits'].append(dict(self.edit, old="completion"))
        self.assertEqual(self.preview().returncode, 1)
        self.assertFalse(self.candidate.exists())

    def test_invalid_second_file_produces_no_partial_candidate(self):
        self.plan['targets'].append(dict(self.target, path="absent.tex"))
        self.assertEqual(self.preview().returncode, 2)
        self.assertFalse(self.candidate.exists())

    def test_unknown_source_and_outside_link_refused(self):
        self.edit["source_ids"] = ["S2"]
        self.assertEqual(self.preview().returncode, 2)
        self.edit["source_ids"] = ["S1"]
        external = self.work / "outside.tex"
        external.write_bytes(self.base)
        (self.packet / "link.tex").symlink_to(external)
        self.target["path"] = "link.tex"
        self.assertEqual(self.preview().returncode, 2)

    def test_alias_targets_cannot_replace_each_others_candidates(self):
        alias = self.packet / "also.tex"
        os.link(self.original, alias)
        names = [alias.name]
        case_alias = self.packet / "DRAFT.TEX"
        if case_alias.exists() and os.path.samefile(case_alias, self.original):
            names.append(case_alias.name)
        for name in names:
            with self.subTest(name=name):
                self.plan["targets"] = [self.target, dict(self.target, path=name)]
                result = self.preview()
                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertIn(b"Duplicate target", result.stderr)
                self.assertFalse(self.candidate.exists())
                self.assertEqual(self.original.read_bytes(), self.base)

    def test_unicode_separator_is_content_and_diff_applies_exactly(self):
        for ending in (b"", b"\n", b"\r\n"):
            with self.subTest(ending=ending):
                content = "Before\u2028the receipt proves completion.".encode("utf-8") + ending
                self.original.write_bytes(content)
                self.target["base_sha256"] = sha(content)
                response = self.preview(candidate=False)
                self.assertEqual(response.returncode, 0, response.stderr)
                self.assertIn(b"@@ -1 +1 @@", response.stdout)
                markers = response.stdout.count(b"\\ No newline at end of file")
                self.assertEqual(markers, 0 if ending else 2)
                apply = subprocess.run(["git", "apply", "-"], input=response.stdout,
                                       cwd=self.packet, capture_output=True)
                self.assertEqual(apply.returncode, 0, apply.stderr)
                self.assertEqual(self.original.read_bytes(),
                                 content.replace(b"proves completion", b"confirms delivery"))

    def test_mid_write_failure_removes_only_new_candidates(self):
        second = self.packet / "sections" / "rationale.tex"
        second.parent.mkdir()
        second.write_bytes(self.base)
        self.plan["targets"].append(dict(self.target, path="sections/rationale.tex",
                                         edits=[dict(self.edit, new="\ud800")]))
        response = self.preview()
        self.assertEqual(response.returncode, 2)
        self.assertFalse(self.candidate.exists())
        self.assertEqual(self.original.read_bytes(), self.base)
        self.assertEqual(second.read_bytes(), self.base)

    def test_candidate_directory_is_never_reused(self):
        self.candidate.mkdir()
        marker = self.candidate / "notes"
        marker.write_text("existing")
        self.assertEqual(self.preview().returncode, 2)
        self.assertEqual(marker.read_text(), "existing")
        self.assertFalse((self.candidate/"draft.tex").exists())

    def test_apply_writes_atomically_and_rejects_stale_or_combined(self):
        plan_file = self.work / "revision.json"
        plan_file.write_text(json.dumps(self.plan))
        both = subprocess.run([sys.executable, str(CLI), str(plan_file), "--root", str(self.packet),
                               "--candidate-dir", str(self.candidate), "--apply"], capture_output=True)
        self.assertEqual(both.returncode, 2)
        self.assertEqual(self.original.read_bytes(), self.base)

        applied = subprocess.run([sys.executable, str(CLI), str(plan_file), "--root", str(self.packet), "--apply"],
                                 capture_output=True)
        self.assertEqual(applied.returncode, 0, applied.stderr)
        self.assertEqual(self.original.read_bytes(), self.base.replace(b"proves completion", b"confirms delivery"))

        # Running --apply again sees the new SHA-256 and fails with conflict (exit 1), touching nothing.
        stale = subprocess.run([sys.executable, str(CLI), str(plan_file), "--root", str(self.packet), "--apply"],
                               capture_output=True)
        self.assertEqual(stale.returncode, 1)


if __name__ == "__main__":
    unittest.main()
