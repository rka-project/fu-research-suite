"""The contract set: the planted manuscript, the contracts, the map, and the key. No model is called."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

sys.dont_write_bytecode = True
REPO = Path(__file__).resolve().parents[2]
CONTRACTS = REPO / "evals/contracts"
PLANT = CONTRACTS / "plant_contracts.py"
sys.path.insert(0, str(CONTRACTS))
sys.path.insert(0, str(REPO / "fu-research-suite/skills/grounded-review-and-polish/scripts"))
import first_reading as fr  # noqa: E402
import plant_contracts as pc  # noqa: E402


def run_plant(*argv):
    return subprocess.run([sys.executable, "-B", str(PLANT), *[str(a) for a in argv]],
                          capture_output=True, text=True, timeout=120)


class Case(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name).resolve()
        self.spec, self.map, self.contract_ids = pc.load_spec()
        self.clean = (CONTRACTS / "manuscript.md").read_text(encoding="utf-8")
        self.planted = pc.plant_text(self.clean, self.spec["defects"])


class ManuscriptTests(Case):
    def test_the_clean_manuscript_is_700_to_1000_words_with_one_paragraph_per_block(self):
        self.assertTrue(700 <= len(self.clean.split()) <= 1000, len(self.clean.split()))
        blocks = self.clean.strip("\n").split("\n\n")
        self.assertTrue(all("\n" not in block for block in blocks))
        self.assertTrue(any(block.startswith("## ") for block in blocks))

    def test_every_find_occurs_exactly_once_in_the_clean_manuscript(self):
        for defect in self.spec["defects"]:
            for step in pc.steps(defect):
                self.assertEqual(self.clean.count(step["find"]), 1, defect["id"])

    def test_five_or_six_defects_each_break_a_contract_of_its_own(self):
        broken = [defect["contract"] for defect in self.spec["defects"]]
        self.assertIn(len(broken), (5, 6))
        self.assertEqual(len(set(broken)), len(broken))

    def test_every_map_opening_starts_exactly_one_paragraph_clean_and_fully_planted(self):
        for name, opening in self.map.items():
            self.assertGreaterEqual(len(opening.split()), 8, name)
            for text in (self.clean, self.planted):
                self.assertEqual(text.count(opening), 1, name)
                self.assertTrue(pc.paragraph_of(text, opening).startswith(opening))

    def test_what_a_defect_removes_stood_before_the_contracts_paragraph_and_no_longer_does(self):
        for defect in self.spec["defects"]:
            opening = self.map[defect["contract"]]
            self.assertLess(self.clean.index(defect["find"]), self.clean.index(opening), defect["id"])
            before = self.planted[:self.planted.index(opening)]
            self.assertNotIn(defect["find"].strip(), before, defect["id"])

    def test_a_moved_sentence_stands_after_the_contracts_paragraph(self):
        moved = next(defect for defect in self.spec["defects"] if defect["type"] == "moved")
        paragraph = pc.paragraph_of(self.planted, self.map[moved["contract"]])
        self.assertGreater(self.planted.index(moved["find"].strip()), self.planted.index(paragraph) + len(paragraph))

    def test_every_key_span_lies_inside_the_mapped_paragraph_of_its_contract(self):
        for defect in self.spec["defects"]:
            paragraph = pc.paragraph_of(self.planted, self.map[defect["contract"]])
            for span in defect["spans"]:
                self.assertIn(span, paragraph, defect["id"])

    def test_no_edit_touches_the_paragraph_of_any_contract(self):
        for name, opening in self.map.items():
            self.assertEqual(pc.paragraph_of(self.clean, opening), pc.paragraph_of(self.planted, opening), name)


class ContractTests(Case):
    def test_six_to_eight_approved_contracts_parse_as_the_record_first_reading_accepts(self):
        contracts = fr.load_contracts(CONTRACTS / "contracts")
        self.assertEqual(sorted(contracts), self.contract_ids)
        self.assertTrue(6 <= len(contracts) <= 8)
        for name, record in contracts.items():
            self.assertEqual((record["status"], record["version"]), ("approved", 1), name)
            self.assertRegex(name, fr.PLAN_ID)
            for field in fr.CONTRACT_FIELDS:
                self.assertTrue(isinstance(record["fields"][field], str) and record["fields"][field].strip(), (name, field))

    def test_every_file_has_the_fields_of_the_authoring_ir_record(self):
        for file in sorted((CONTRACTS / "contracts").glob("*.json")):
            record = json.loads(file.read_text(encoding="utf-8"))
            self.assertEqual(file.stem, record["id"])
            self.assertEqual(sorted(record), ["approved_in", "contract", "id", "section", "status", "version"])
            self.assertTrue(set(record["contract"]) <= {"entry_knowledge", "reader_question", "takeaway", "obligations", "hand_off"})

    def test_the_reader_profile_has_the_fields_of_the_pinned_profile(self):
        pinned = json.loads((REPO / "fu-research-suite/skills/grounded-review-and-polish/vendor/review-academic-writing"
                             "/assets/reader-profile.json").read_text(encoding="utf-8"))
        profile = json.loads((CONTRACTS / "reader-profile.json").read_text(encoding="utf-8"))
        self.assertEqual(sorted(profile), sorted(pinned))


class KeyTests(Case):
    def test_the_key_names_the_broken_contracts_and_the_controls(self):
        key = pc.build_key(self.planted, self.spec["defects"], self.map, self.spec["defects"])
        self.assertEqual([(row["id"], row["contract"]) for row in key["planted"]],
                         [("K01", "bg-p2"), ("K02", "design-p1"), ("K03", "eval-p2"), ("K04", "eval-p3"), ("K05", "limits-p1")])
        self.assertEqual(key["controls"], ["intro-p2", "design-p2", "eval-p1"])
        self.assertEqual(key["contracts"], self.map)

    def test_a_subset_leaves_the_other_contracts_as_controls(self):
        planted = pc.choose(self.spec, "K04,K01")
        key = pc.build_key(pc.plant_text(self.clean, planted), planted, self.map, self.spec["defects"])
        self.assertEqual([row["id"] for row in key["planted"]], ["K01", "K04"])
        self.assertEqual([row["id"] for row in key["not_planted"]], ["K02", "K03", "K05"])
        self.assertEqual(key["not_planted"][0]["asks"], self.spec["defects"][1]["asks"])
        self.assertEqual(len(key["controls"]), len(self.map) - 2)

    def test_a_span_outside_the_paragraph_and_a_find_that_is_not_there_are_refused(self):
        defect = dict(self.spec["defects"][0], spans=["Doorstep does not stop every relay."])
        with self.assertRaisesRegex(pc.PlantError, "K01.*not in the paragraph"):
            pc.build_key(self.planted, [defect], self.map, [defect])
        with self.assertRaisesRegex(pc.PlantError, "K03.*occurs 0 times"):
            pc.plant_text(self.planted, pc.choose(self.spec, "K03"))
        for wanted in ("K99", "K01,K01", ""):
            with self.assertRaises(pc.PlantError):
                pc.choose(self.spec, wanted)


class CommandTests(Case):
    def test_all_writes_the_planted_manuscript_and_its_key_the_same_every_time(self):
        for name in ("one", "two"):
            done = run_plant("--defects", "all", "--out", self.dir / name)
            self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        self.assertEqual(sorted(p.name for p in (self.dir / "one").iterdir()), ["key.json", "manuscript.md"])
        for file in ("manuscript.md", "key.json"):
            self.assertEqual((self.dir / "one" / file).read_bytes(), (self.dir / "two" / file).read_bytes())
        self.assertEqual((self.dir / "one/manuscript.md").read_text(encoding="utf-8"), self.planted)

    def test_none_writes_the_clean_manuscript_and_every_contract_is_a_control(self):
        done = run_plant("--defects", "none", "--out", self.dir / "clean")
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        self.assertEqual((self.dir / "clean/manuscript.md").read_bytes(), (CONTRACTS / "manuscript.md").read_bytes())
        key = json.loads((self.dir / "clean/key.json").read_text(encoding="utf-8"))
        self.assertEqual((key["planted"], sorted(key["controls"])), ([], self.contract_ids))

    def test_a_directory_that_holds_something_is_refused(self):
        (self.dir / "out").mkdir()
        (self.dir / "out/notes.txt").write_text("kept")
        done = run_plant("--defects", "all", "--out", self.dir / "out")
        self.assertEqual(done.returncode, 2)
        self.assertIn("not an empty directory", done.stderr)
        self.assertEqual([p.name for p in (self.dir / "out").iterdir()], ["notes.txt"])


if __name__ == "__main__":
    unittest.main()
