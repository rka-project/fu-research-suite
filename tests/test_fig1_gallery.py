"""fig1_search.py --gallery adds the gallery index; without the flag the search is as it was."""
import contextlib
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch


ROOT = Path(os.environ.get("FU_RESEARCH_SUITE_ROOT", Path(__file__).resolve().parents[1] / "fu-research-suite"))
SCRIPT = ROOT / "skills/syssec-paper-guide/scripts/fig1_search.py"
SPEC = importlib.util.spec_from_file_location("fig1_gallery_cli", SCRIPT)
fig1 = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(fig1)

GALLERY = [json.loads(line) for line in
           (ROOT / "resources/figure_gallery_index.jsonl").read_text(encoding="utf-8").split("\n") if line]
ATLAS_COUNT = 324
SHOWN = "tcfg-aaai2023-25090"

# Exit code, SHA-256 of stdout, and ranked ids, captured from the script at 595a97f (before --gallery existed).
BASELINE = [
    (["--query", "attack", "--top", "5", "--json"], 0,
     "2543f1998e9d8ab187443c3a4fdddf1f419bbb45412bf42a8b9d87c042698da6",
     ["icml26-2501", "icml26-4027", "icml26-5613", "icml26-6197", "iclr26-1074"]),
    (["--role", "pipeline", "--query", "prompt injection", "--top", "5", "--json"], 0,
     "caa25a6147d74a4d478f10318e4988b4690475f608a44be9858f82872bdd75cc",
     ["neurips26-4282", "neurips26-2301", "icml26-4672", "icml26-4857", "neurips26-4878"]),
    (["--role", "problem-setup", "--tags", "jailbreak,threat-model", "--json"], 0,
     "0c141673100d58787721c3606340dd98cfeb5b89032b51a6b2dc5c986b125d97",
     ["neurips26-6442", "iclr26-4401", "neurips26-0052", "icml26-3998", "neurips26-8717",
      "iclr26-0597", "iclr26-5203", "neurips26-8026", "iclr26-2640", "iclr26-3504"]),
    (["--all", "--role", "concept", "--top", "8", "--json"], 0,
     "8634d93bef075626248d12fc0069c5f633b5020ba31933708155140fc91e7502",
     ["iclr26-0315", "iclr26-1104", "iclr26-2100", "iclr26-3276", "iclr26-4018",
      "icml26-0586", "icml26-1180", "neurips26-1214"]),
    (["--role", "pipeline", "--query", "zzzzzz", "--allow-role-fallback", "--top", "3", "--json"], 0,
     "b7e4f06b335d3c7b94093aacc37674a73a0adfd8a65df715f2cf163cf70c6eb5",
     ["iclr26-0253", "iclr26-1368", "iclr26-2996"]),
    (["--top", "0", "--json"], 0, "c29406d7817a496610baf05d3b2bb98ce82902911a62eff65f99fa4376d0dd0e", ATLAS_COUNT),
    (["--show", "iclr26-0022", "--json"], 0, "7ae602b8e9950dfa690524ce16a87fcf386e6cb9c3b2cc3ccfe6a16ad8ecec29", None),
    (["--show", "neurips26-2031"], 0, "13d698f09546c42a7f6d5fbbf9d732a0a2223155d67f7bf86e74b9e1b8114363", None),
    (["--list-roles", "--json"], 0, "36df9122537311ad04eea6a8f658e9de5ca2d322a98ffaeb45b3f3626576c5b1", None),
    (["--list-roles"], 0, "7857568af7d02806458077fb501d4339411dc8baeaae1e6ccac9bd3360cd59c9", None),
    (["--query", "watermark", "--top", "4"], 0,
     "6aa414ca02c6a4899b855880fb345c230b043941d2c1a1bfea081cc7c27e43f8", None),
]


def run_cli(*args):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            status = fig1.main(list(args))
        except SystemExit as exc:
            status = exc.code
    return status, out.getvalue(), err.getvalue()


def results(*args):
    status, out, err = run_cli(*args, "--json")
    if status != 0:
        raise AssertionError((args, status, err))
    return json.loads(out)


def is_gallery(record):
    return record["id"].startswith("tcfg-")


class DefaultSearchIsUnchanged(unittest.TestCase):
    def test_output_without_the_flag_matches_the_script_before_the_flag_existed(self):
        for args, status, digest, ranking in BASELINE:
            with self.subTest(args=args):
                actual, out, _ = run_cli(*args)
                self.assertEqual(actual, status)
                if isinstance(ranking, list):
                    self.assertEqual([r["id"] for r in json.loads(out)["results"]], ranking)
                elif ranking is not None:
                    self.assertEqual(len(json.loads(out)["results"]), ranking)
                self.assertEqual(hashlib.sha256(out.encode("utf-8")).hexdigest(), digest)
                self.assertNotIn("tcfg-", out)

    def test_a_broken_gallery_index_is_never_read_without_the_flag(self):
        with tempfile.TemporaryDirectory() as temp:
            broken = Path(temp) / "gallery.jsonl"
            broken.write_text('{"id": 7}\n')
            with patch.object(fig1, "GALLERY_CORPUS", str(broken)):
                self.assertEqual(run_cli("--query", "attack", "--top", "1", "--json")[0], 0)
                self.assertEqual(run_cli("--gallery", "--query", "attack", "--top", "1", "--json")[0], 2)
                self.assertEqual(run_cli("--gallery", "--list-roles")[0], 2)


class GallerySearch(unittest.TestCase):
    def test_role_query_returns_scored_gallery_records(self):
        data = results("--gallery", "--role", "pipeline", "--query", "diffusion", "--top", "0")
        self.assertEqual((data["match_mode"], data["fallback"]), ("scored", False))
        found = [r for r in data["results"] if is_gallery(r)]
        expected = {r["id"] for r in GALLERY if r.get("role") == "pipeline" and "diffusion" in r["title"].lower()}
        self.assertTrue(expected)
        self.assertTrue(expected <= {r["id"] for r in found})
        for record in data["results"]:
            self.assertIn("pipeline", (record.get("role"), record.get("role2")))
        for record in found:
            self.assertEqual((record["annotation"], record["license"], record["source"]["collection"]),
                             ("none", "unknown", "topconf-paper-figure-gallery"))
            self.assertFalse({"claim", "layout", "panel_description"} & set(record))

    def test_teaser_and_taxonomy_records_never_answer_a_role_query(self):
        for role in fig1.ROLES:
            with self.subTest(role=role):
                status, out, _ = run_cli("--gallery", "--all", "--role", role, "--top", "0", "--json")
                self.assertEqual(status, 0)
                patterns = {r.get("gallery_pattern") for r in json.loads(out)["results"]}
                self.assertFalse(patterns & {"teaser", "taxonomy"})
        unfiltered = results("--gallery", "--all", "--query", "teaser", "--top", "0")["results"]
        self.assertIn("teaser", {r.get("gallery_pattern") for r in unfiltered})

    def test_the_flag_adds_exactly_the_index_and_keeps_atlas_records_in_their_order(self):
        default = [r["id"] for r in results("--all", "--top", "0")["results"]]
        combined = [r["id"] for r in results("--gallery", "--all", "--top", "0")["results"]]
        self.assertEqual(len(default), ATLAS_COUNT)
        self.assertEqual([rid for rid in combined if not rid.startswith("tcfg-")], default)
        self.assertEqual(sorted(rid for rid in combined if rid.startswith("tcfg-")), [r["id"] for r in GALLERY])

    def test_security_flagged_records_still_rank_first_across_both_corpora(self):
        flags = [r["security"] for r in results("--gallery", "--query", "diffusion", "--top", "0")["results"]]
        self.assertIn(True, flags)
        self.assertIn(False, flags)
        self.assertEqual(flags, sorted(flags, reverse=True))

    def test_show_finds_a_gallery_record_only_with_the_flag(self):
        record = next(r for r in GALLERY if r["id"] == SHOWN)
        status, out, err = run_cli("--show", SHOWN, "--json")
        self.assertEqual((status, out), (1, ""))
        self.assertIn("--gallery", err)
        status, out, _ = run_cli("--gallery", "--show", SHOWN, "--json")
        self.assertEqual((status, json.loads(out)), (0, record))
        status, text, _ = run_cli("--gallery", "--show", SHOWN)
        self.assertEqual(status, 0)
        shown = " ".join(text.split())
        for expected in (record["title"], "gallery_pattern: conceptual", "annotation: none", "license: unknown",
                         "security_basis: title-keyword", record["source"]["commit"],
                         record["links"]["gallery_image"], record["links"]["paper"],
                         "authors: Jinwoo Bae, Sungho Moon, Sunghoon Im"):
            self.assertIn(expected, shown)

    def test_list_roles_counts_gallery_records_only_with_the_flag(self):
        default = {row["role"]: row for row in json.loads(run_cli("--list-roles", "--json")[1])}
        combined = {row["role"]: row for row in json.loads(run_cli("--gallery", "--list-roles", "--json")[1])}
        self.assertEqual(sum(row["count"] for row in combined.values()) - sum(row["count"] for row in default.values()),
                         sum(1 for r in GALLERY if "role" in r))
        for role in fig1.ROLES:
            mapped = [r for r in GALLERY if r.get("role") == role]
            self.assertEqual(combined[role]["count"] - default[role]["count"], len(mapped), role)
            self.assertEqual(combined[role]["security_count"] - default[role]["security_count"],
                             sum(r["security"] for r in mapped), role)

    def test_brief_output_marks_gallery_records_as_having_no_layout_note(self):
        status, text, _ = run_cli("--gallery", "--all", "--role", "pipeline", "--query", "diffusion", "--top", "0")
        self.assertEqual(status, 0)
        headers = [line for line in text.split("\n") if "score=" in line]
        marked = [line for line in headers if line.endswith("[no layout note]")]
        self.assertTrue(marked)
        self.assertTrue(len(marked) < len(headers))
        for line in headers:
            self.assertEqual("tcfg-" in line, line.endswith("[no layout note]"), line)


if __name__ == "__main__":
    unittest.main()
