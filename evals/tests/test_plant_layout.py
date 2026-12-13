"""The layout set: the planted source, the key, and the builds.

No model is called. The tests that compile need the real pdflatex and are skipped without it.
"""
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

sys.dont_write_bytecode = True
REPO = Path(__file__).resolve().parents[2]
LAYOUT = REPO / "evals/layout"
PLANT = LAYOUT / "plant_layout.py"
sys.path.insert(0, str(LAYOUT))
sys.path.insert(0, str(REPO / "fu-research-suite/skills/grounded-review-and-polish/scripts"))
import page_check  # noqa: E402
import plant_layout as pl  # noqa: E402

HAS_PDFLATEX = shutil.which("pdflatex") is not None


def run_plant(*argv, path=None):
    env = dict(os.environ, PATH=path) if path is not None else None
    return subprocess.run([sys.executable, "-B", str(PLANT), *[str(a) for a in argv]],
                          capture_output=True, text=True, timeout=600, env=env)


class Case(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name).resolve()
        self.spec = pl.load_spec()
        self.clean = (LAYOUT / "paper.tex").read_text(encoding="utf-8")


class DefectsFileTests(Case):
    def test_the_kinds_are_those_of_the_page_check_and_each_but_other_is_planted(self):
        self.assertEqual(list(pl.KINDS), list(page_check.KINDS))
        planted = {defect["kind"] for defect in self.spec["defects"]}
        self.assertEqual(planted, set(pl.KINDS) - {"other"})
        self.assertTrue(8 <= len(self.spec["defects"]) <= 10)

    def test_every_find_occurs_exactly_once_in_the_clean_paper(self):
        for defect in self.spec["defects"]:
            self.assertEqual(self.clean.count(defect["find"]), 1, defect["id"])

    def test_every_key_accepts_its_own_kind_and_other_and_has_lowercase_terms(self):
        for defect in self.spec["defects"]:
            self.assertIn(defect["kind"], defect["accept_kinds"])
            self.assertIn("other", defect["accept_kinds"])
            self.assertEqual(defect["terms"], [term.lower() for term in defect["terms"]])

    def test_no_term_of_a_control_is_a_term_of_a_defect(self):
        planted = {term for defect in self.spec["defects"] for term in defect["terms"]}
        for control in self.spec["controls"]:
            self.assertFalse(planted & set(control["terms"]), control["id"])

    def test_a_defect_without_the_marker_or_with_an_unknown_kind_is_refused(self):
        for change in ({"replace": "no marker here"}, {"kind": "ugly"}, {"accept_kinds": ["other"]}, {"terms": ["Figure 2"]}):
            spec = json.loads(json.dumps(self.spec))
            spec["defects"][0].update(change)
            path = self.dir / "defects.json"
            path.write_text(json.dumps(spec), encoding="utf-8")
            with self.assertRaises(pl.PlantError, msg=str(change)):
                pl.load_spec(path)


class PlantTextTests(Case):
    def text(self, wanted):
        return pl.plant_text(self.clean, self.spec, pl.choose(self.spec, wanted))

    def test_none_is_the_clean_paper_byte_for_byte(self):
        self.assertEqual(self.text("none"), self.clean)
        self.assertNotIn(pl.LABEL, self.clean)

    def test_all_is_deterministic_and_leaves_one_label_per_defect(self):
        planted = self.text("all")
        self.assertEqual(planted, self.text("all"))
        self.assertNotIn(self.spec["marker"], planted)
        for defect in self.spec["defects"]:
            self.assertEqual(planted.count("\\label{plant:%s}" % defect["id"]), 1)

    def test_a_list_plants_only_the_named_defects_in_the_order_of_the_file(self):
        self.assertEqual([d["id"] for d in pl.choose(self.spec, "L05,L02")], ["L02", "L05"])
        planted = self.text("L05,L02")
        self.assertEqual(sorted(re.findall(r"\\label\{plant:(L[0-9]+)\}", planted)), ["L02", "L05"])

    def test_an_unknown_or_repeated_id_is_refused(self):
        for wanted in ("L99", "L01,L01", ""):
            with self.assertRaises(pl.PlantError):
                pl.choose(self.spec, wanted)

    def test_a_find_string_that_does_not_occur_once_names_the_defect(self):
        with self.assertRaisesRegex(pl.PlantError, "L05.*occurs 2 times"):
            pl.plant_text(self.clean + "\\section{Threat Model}\n", self.spec, pl.choose(self.spec, "L05"))


class KeyTests(Case):
    def test_pages_are_read_from_the_labels_of_the_aux_file(self):
        aux = ("\\relax \n\\newlabel{fig:path}{{1}{1}}\n\\newlabel{plant:L05}{{3}{2}}\n"
               "\\newlabel{plant:L01}{{4.1}{2}}\n\\newlabel{plant:L07}{{6.4}{5}}\n")
        self.assertEqual(pl.label_pages(aux), {"L05": 2, "L01": 2, "L07": 5})

    def test_the_key_lists_the_pages_without_a_planted_defect(self):
        planted = pl.choose(self.spec, "L01,L05,L07")
        key = pl.build_key(self.spec, planted, {"L05": 2, "L01": 2, "L07": 5}, 6)
        self.assertEqual([(row["id"], row["page"]) for row in key["planted"]], [("L01", 2), ("L05", 2), ("L07", 5)])
        self.assertEqual((key["pages"], key["clean_pages"]), (6, [1, 3, 4, 6]))
        self.assertEqual(sorted(key["planted"][0]), ["accept_kinds", "id", "kind", "page", "terms"])
        self.assertEqual([control["id"] for control in key["controls"]], ["C1", "C2", "C3"])

    def test_a_label_that_was_not_typeset_is_an_error(self):
        with self.assertRaisesRegex(pl.PlantError, "L07"):
            pl.build_key(self.spec, pl.choose(self.spec, "L01,L07"), {"L01": 2}, 5)


class CommandTests(Case):
    def test_without_pdflatex_the_source_is_written_and_the_command_stops(self):
        empty = self.dir / "empty-bin"
        empty.mkdir()
        done = run_plant("--defects", "all", "--out", self.dir / "out", path=str(empty))
        self.assertEqual(done.returncode, 2, done.stdout + done.stderr)
        self.assertIn("pdflatex is not on PATH", done.stderr)
        self.assertEqual([p.name for p in (self.dir / "out").iterdir()], ["paper.tex"])

    def test_a_directory_that_holds_something_is_refused(self):
        (self.dir / "out").mkdir()
        (self.dir / "out/notes.txt").write_text("kept")
        done = run_plant("--defects", "none", "--out", self.dir / "out")
        self.assertEqual(done.returncode, 2)
        self.assertIn("not an empty directory", done.stderr)
        self.assertEqual([p.name for p in (self.dir / "out").iterdir()], ["notes.txt"])


@unittest.skipUnless(HAS_PDFLATEX, "the real pdflatex is not installed")
class BuildTests(Case):
    def build(self, wanted):
        out = self.dir / wanted
        done = run_plant("--defects", wanted, "--out", out)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        return out, json.loads((out / "key.json").read_text(encoding="utf-8"))

    def test_the_clean_build_has_five_or_six_pages_and_no_overfull_box_above_one_point(self):
        out, key = self.build("none")
        self.assertEqual((out / "paper.tex").read_text(encoding="utf-8"), self.clean)
        self.assertIn(key["pages"], (5, 6))
        self.assertEqual((key["planted"], key["clean_pages"]), ([], list(range(1, key["pages"] + 1))))
        log = (out / "paper.log").read_text(encoding="utf-8", errors="replace")
        wide = [float(width) for width in re.findall(r"Overfull \\hbox \(([0-9.]+)pt too wide\)", log)]
        self.assertEqual([width for width in wide if width > 1.0], [])
        self.assertNotIn("undefined", log.lower().replace("undefined control sequence", ""))

    def test_the_planted_build_gives_every_defect_a_page_in_range(self):
        out, key = self.build("all")
        self.assertEqual([row["id"] for row in key["planted"]], [defect["id"] for defect in self.spec["defects"]])
        for row in key["planted"]:
            self.assertTrue(1 <= row["page"] <= key["pages"], row)
        taken = {row["page"] for row in key["planted"]}
        self.assertEqual(key["clean_pages"], [page for page in range(1, key["pages"] + 1) if page not in taken])
        self.assertTrue((out / "paper.pdf").is_file())


if __name__ == "__main__":
    unittest.main()
