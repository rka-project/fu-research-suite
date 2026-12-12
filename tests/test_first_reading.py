"""The first-reading check: the pinned copy of the reader scripts."""
import hashlib
import json
import os
from pathlib import Path
import unittest


ROOT = Path(os.environ.get("FU_RESEARCH_SUITE_ROOT", Path(__file__).resolve().parents[1] / "fu-research-suite"))
REVIEW = ROOT / "skills/grounded-review-and-polish"
VENDOR = REVIEW / "vendor/review-academic-writing"


class VendorPinTests(unittest.TestCase):
    """The copy is the source commit's bytes: an edit, a missing file, or an added file fails here."""

    def test_every_file_matches_its_recorded_sha256_and_no_other_file_exists(self):
        record = json.loads((VENDOR / "VENDOR.json").read_text(encoding="utf-8"))
        self.assertEqual(sorted(record), ["commit", "files", "license", "source"])
        self.assertEqual(record["source"], "https://github.com/infinitywings/review-academic-writing")
        self.assertRegex(record["commit"], r"^[0-9a-f]{40}$")
        self.assertEqual(record["license"], "Apache-2.0")
        present = {p.relative_to(VENDOR).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
                   for p in VENDOR.rglob("*") if p.is_file() and p.name != "VENDOR.json"}
        self.assertEqual(present, record["files"])
        for name in ("scripts/review_packets.py", "scripts/dispatch_reader.py", "scripts/masked_reader.py",
                     "assets/prompts/prefix.txt", "assets/reader-profile.json", "assets/masked-reader-profile.json", "LICENSE"):
            self.assertIn(name, record["files"])


if __name__ == "__main__":
    unittest.main()
