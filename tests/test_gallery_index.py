"""The shipped gallery exemplar index and the converter that builds it."""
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


ROOT = Path(os.environ.get("FU_RESEARCH_SUITE_ROOT", Path(__file__).resolve().parents[1] / "fu-research-suite"))
SCRIPTS = ROOT / "skills/syssec-paper-guide/scripts"
CONVERTER = SCRIPTS / "build_gallery_index.py"
INDEX = ROOT / "resources/figure_gallery_index.jsonl"
ATLAS_SUBSET = ROOT / "resources/fig1_security_subset.jsonl"

# The gallery snapshot the shipped index was built from, and the bytes that build gave.
COMMIT = "bf42ab854620603a6c92f43aee032efe0f346994"
INDEX_SHA256 = "81d6ae2d2f89ba60cc4f3aa5e6554d28ac003cc85933b351f5301f756fd87606"
IMAGE_PREFIX = "https://github.com/qwdwqfwq/topconf-paper-figure-gallery/blob/" + COMMIT + "/"

REQUIRED_KEYS = {"annotation", "aspect_ratio", "authors", "gallery_pattern", "height", "id", "license",
                 "links", "security", "security_basis", "source", "tags", "title", "venue", "width", "year"}
OPTIONAL_KEYS = {"award", "role", "tier"}


def load_script(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


gallery = load_script("gallery_index_cli", CONVERTER)
fig1 = load_script("fig1_for_gallery_index", SCRIPTS / "fig1_search.py")


def strings(value, path=()):
    if isinstance(value, str):
        yield path, value
    elif isinstance(value, list):
        for item in value:
            yield from strings(item, path)
    elif isinstance(value, dict):
        for key, item in value.items():
            yield from strings(item, path + (key,))


def keys(value):
    if isinstance(value, dict):
        for key, item in value.items():
            yield key
            yield from keys(item)
    elif isinstance(value, list):
        for item in value:
            yield from keys(item)


class ShippedIndex(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = INDEX.read_bytes()
        cls.records = [json.loads(line) for line in cls.raw.decode("utf-8").split("\n") if line]

    def test_file_is_the_pinned_build_of_the_pinned_snapshot(self):
        self.assertEqual(hashlib.sha256(self.raw).hexdigest(), INDEX_SHA256)
        self.assertEqual(len(self.records), 3449)
        self.assertTrue(self.raw.endswith(b"}\n"))
        for rec in self.records:
            self.assertEqual(rec["source"], {"collection": "topconf-paper-figure-gallery", "commit": COMMIT})

    def test_ids_are_unique_prefixed_and_cannot_pass_as_atlas_ids(self):
        ids = [rec["id"] for rec in self.records]
        self.assertEqual(len(set(ids)), len(ids))
        self.assertEqual(ids, sorted(ids))
        atlas = {json.loads(line)["id"] for line in ATLAS_SUBSET.read_text(encoding="utf-8").split("\n") if line}
        for rid in ids:
            self.assertTrue(rid.startswith("tcfg-"), rid)
            self.assertIsNone(fig1.ATLAS_ID.fullmatch(rid), rid)
        self.assertFalse(atlas & set(ids))

    def test_search_script_loads_every_record_strictly(self):
        loaded = fig1.load_jsonl(str(INDEX), set(), strict=True)
        self.assertEqual(len(loaded), 3449)

    def test_fields_have_the_documented_types_and_values(self):
        for rec in self.records:
            with self.subTest(id=rec.get("id")):
                self.assertTrue(REQUIRED_KEYS <= set(rec) <= REQUIRED_KEYS | OPTIONAL_KEYS, sorted(rec))
                self.assertTrue(isinstance(rec["title"], str) and rec["title"].strip())
                self.assertIs(type(rec["year"]), int)
                self.assertTrue(rec["venue"].endswith(" %d" % rec["year"]))
                for key in ("authors", "tags"):
                    self.assertTrue(isinstance(rec[key], list) and all(isinstance(v, str) for v in rec[key]))
                self.assertIs(type(rec["security"]), bool)
                self.assertEqual(rec["security_basis"], "title-keyword")
                self.assertIs(type(rec["width"]), int)
                self.assertIs(type(rec["height"]), int)
                self.assertEqual(rec["aspect_ratio"], round(rec["width"] / rec["height"], 2))
                self.assertIn(rec.get("tier"), (None, "oral", "spotlight"))
                self.assertIn(rec.get("award"), (None, "best", "honorable"))
                self.assertIn(rec.get("role"), [None] + fig1.ROLES)
                self.assertEqual(rec["tags"][0], rec["gallery_pattern"])
                self.assertTrue(rec["links"] and set(rec["links"]) <= {"paper", "pdf", "gallery_image"})
                self.assertTrue(all(url.startswith("https://") for url in rec["links"].values()))

    def test_license_is_unknown_and_no_annotation_is_claimed(self):
        for rec in self.records:
            self.assertEqual((rec["license"], rec["annotation"]), ("unknown", "none"), rec["id"])

    def test_teaser_and_taxonomy_records_carry_no_role(self):
        by_pattern = {}
        for rec in self.records:
            by_pattern.setdefault(rec["gallery_pattern"], set()).add(rec.get("role"))
        self.assertEqual(by_pattern["teaser"], {None})
        self.assertEqual(by_pattern["taxonomy"], {None})
        self.assertEqual(by_pattern["pipeline"], {"pipeline"})

    def test_no_image_is_shipped_or_named_outside_the_gallery_link(self):
        for rec in self.records:
            self.assertNotIn("image", set(keys(rec)), rec["id"])
            self.assertNotIn("score", rec, rec["id"])
            for path, text in strings(rec):
                if path == ("links", "gallery_image"):
                    self.assertTrue(text.startswith(IMAGE_PREFIX), text)
                else:
                    self.assertFalse(text.lower().endswith((".jpg", ".jpeg", ".png")), (rec["id"], path, text))


FIXTURE = [
    {"id": "zeta2031-7", "venue": "neurips", "year": 2031, "title": "Quokka Routing for Sparse Tides",
     "authors": ["Ada Quill", "Bo Reed"], "pattern": "pipeline", "image": "images/neurips/final/zeta2031-7.jpg",
     "paper": "https://example.org/p/7", "pdf_source": "https://example.org/p/7.pdf", "score": 71.5,
     "w": 2000, "h": 1000, "tier": "oral", "award": "best"},
    {"id": "alpha2030-2", "venue": "acl", "year": 2030, "title": "Détecting Backdoor Wombats",
     "authors": "['Cy Vale', 'Di Wren']", "pattern": "teaser", "image": "images/acl/final/alpha2030-2.jpg",
     "paper": "https://example.org/p/2", "pdf_source": "", "score": None, "w": 600, "h": 1000},
    {"id": "mid2029-5", "venue": "wombatconf", "year": 2029, "title": "A Taxonomy of Tide Pools",
     "authors": "Eli Park and Fay Oro", "pattern": "taxonomy", "image": "images/misc/mid2029-5.jpg",
     "paper": "https://example.org/p/5", "pdf_source": "https://example.org/p/5.pdf",
     "w": 1500, "h": 1000, "tier": "spotlight"},
]
EXPECTED = "".join(line.replace("@C@", COMMIT) + "\n" for line in [
    '{"annotation":"none","aspect_ratio":0.6,"authors":["Cy Vale","Di Wren"],"gallery_pattern":"teaser",'
    '"height":1000,"id":"tcfg-alpha2030-2","license":"unknown","links":{"gallery_image":'
    '"https://github.com/qwdwqfwq/topconf-paper-figure-gallery/blob/@C@/images/acl/final/alpha2030-2.jpg",'
    '"paper":"https://example.org/p/2"},"security":true,"security_basis":"title-keyword",'
    '"source":{"collection":"topconf-paper-figure-gallery","commit":"@C@"},"tags":["teaser","tall"],'
    '"title":"Détecting Backdoor Wombats","venue":"ACL 2030","width":600,"year":2030}',
    '{"annotation":"none","aspect_ratio":1.5,"authors":["Eli Park and Fay Oro"],"gallery_pattern":"taxonomy",'
    '"height":1000,"id":"tcfg-mid2029-5","license":"unknown","links":{"gallery_image":'
    '"https://github.com/qwdwqfwq/topconf-paper-figure-gallery/blob/@C@/images/misc/mid2029-5.jpg",'
    '"paper":"https://example.org/p/5","pdf":"https://example.org/p/5.pdf"},"security":false,'
    '"security_basis":"title-keyword","source":{"collection":"topconf-paper-figure-gallery","commit":"@C@"},'
    '"tags":["taxonomy","spotlight"],"tier":"spotlight","title":"A Taxonomy of Tide Pools",'
    '"venue":"wombatconf 2029","width":1500,"year":2029}',
    '{"annotation":"none","aspect_ratio":2.0,"authors":["Ada Quill","Bo Reed"],"award":"best",'
    '"gallery_pattern":"pipeline","height":1000,"id":"tcfg-zeta2031-7","license":"unknown","links":{"gallery_image":'
    '"https://github.com/qwdwqfwq/topconf-paper-figure-gallery/blob/@C@/images/neurips/final/zeta2031-7.jpg",'
    '"paper":"https://example.org/p/7","pdf":"https://example.org/p/7.pdf"},"role":"pipeline","security":false,'
    '"security_basis":"title-keyword","source":{"collection":"topconf-paper-figure-gallery","commit":"@C@"},'
    '"tags":["pipeline","wide","best","oral"],"tier":"oral","title":"Quokka Routing for Sparse Tides",'
    '"venue":"NeurIPS 2031","width":2000,"year":2031}',
]).encode("utf-8")


def row(**changes):
    base = {"id": "inv2030-1", "venue": "icml", "year": 2030, "title": "Invented Tide Tables", "authors": ["Ada Quill"],
            "pattern": "conceptual", "image": "images/icml/final/inv2030-1.jpg", "paper": "https://example.org/p/1",
            "pdf_source": "https://example.org/p/1.pdf", "w": 1200, "h": 1000}
    base.update(changes)
    return {key: value for key, value in base.items() if value is not ...}


class Converter(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.dir = Path(temp.name)
        self.out = self.dir / "index.jsonl"

    def convert(self, rows, commit=COMMIT, status=0):
        source = self.dir / "figures.json"
        source.write_text(rows if isinstance(rows, str) else json.dumps(rows), encoding="utf-8")
        stdout = io.StringIO()
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(io.StringIO()):
            try:
                actual = gallery.main(["--figures-json", str(source), "--source-commit", commit,
                                       "--out", str(self.out)])
            except SystemExit as exc:
                actual = exc.code
        self.assertEqual(actual, status)
        if status:
            return None
        self.assertIn("wrote %d records" % len(rows), stdout.getvalue())
        return [json.loads(line) for line in self.out.read_text(encoding="utf-8").split("\n") if line]

    def one(self, **changes):
        return self.convert([row(**changes)])[0]

    def test_invented_fixture_gives_the_expected_bytes_on_every_run(self):
        source = self.dir / "fixture.json"
        source.write_text(json.dumps(FIXTURE), encoding="utf-8")
        for attempt in ("first", "second"):
            run = subprocess.run([sys.executable, "-I", "-B", str(CONVERTER), "--figures-json", str(source),
                                  "--source-commit", COMMIT, "--out", str(self.out)],
                                 capture_output=True, text=True)
            self.assertEqual((run.returncode, run.stdout.strip()), (0, "wrote 3 records to %s" % self.out), run.stderr)
            self.assertEqual(self.out.read_bytes(), EXPECTED, attempt)

    def test_role_follows_the_pattern_only_where_the_two_line_up(self):
        expected = {"pipeline": "pipeline", "architecture": "overview-framework", "framework": "overview-framework",
                    "conceptual": "concept", "comparison": "prior-vs-ours", "results": "analysis-finding",
                    "teaser": None, "taxonomy": None, "collage": None}
        rows = [row(id="inv2030-%d" % i, pattern=pattern) for i, pattern in enumerate(expected)]
        records = self.convert(rows)
        self.assertEqual({rec["gallery_pattern"]: rec.get("role") for rec in records}, expected)
        for rec in records:
            self.assertEqual("role" in rec, expected[rec["gallery_pattern"]] is not None)
            self.assertIn(rec.get("role"), [None] + fig1.ROLES)

    def test_security_flag_is_a_title_keyword_rule(self):
        flagged = ["Adversarial Wombats", "An Attack on Tide Tables", "Backdoors in Quokka Models",
                   "Jailbreaking a Lighthouse", "Privacy of Tide Logs", "Differentially Private Quokkas",
                   "Poisoning the Reef", "Robustness of Wombat Burrows", "Security for Tide Sensors",
                   "Secure Tide Aggregation", "Watermarking Reef Maps", "Unlearning a Tide Table",
                   "Membership Inference on Burrows", "Malware in the Lighthouse", "Safety of Reef Agents",
                   "A Defense for Burrows", "In Defence of Burrows", "Red Teaming the Reef",
                   "Red-Team Notes on Burrows", "Prompt Injection at Low Tide", "Differential Privacy for Reefs",
                   "Trojaned Reef Models", "Malicious Tide Edits", "Deepfake Lighthouse Audio", "Threats to Burrows"]
        plain = ["Invented Tide Tables", "Counting Quokkas at Dusk", "Securities Pricing with Tides",
                 "A Probe of Reef Geometry", "Unsafely Named Wombats"]
        titles = flagged + plain
        records = self.convert([row(id="inv2030-%d" % i, title=title) for i, title in enumerate(titles)])
        by_title = {rec["title"]: rec for rec in records}
        self.assertEqual([t for t in titles if by_title[t]["security"]], flagged)
        self.assertEqual({rec["security_basis"] for rec in records}, {"title-keyword"})

    def test_shape_and_mark_tags(self):
        cases = [((2000, 1000), ["conceptual", "wide"]), ((1999, 1000), ["conceptual"]),
                 ((800, 1000), ["conceptual", "tall"]), ((801, 1000), ["conceptual"])]
        for (width, height), tags in cases:
            with self.subTest(width=width):
                rec = self.one(w=width, h=height)
                self.assertEqual((rec["tags"], rec["width"], rec["height"]), (tags, width, height))
        self.assertEqual(self.one(w=1092, h=599)["aspect_ratio"], 1.82)
        marked = self.one(tier="spotlight", award="honorable")
        self.assertEqual((marked["tags"], marked["tier"], marked["award"]),
                         (["conceptual", "honorable", "spotlight"], "spotlight", "honorable"))
        bare = self.one()
        self.assertFalse({"tier", "award"} & set(bare))

    def test_authors_are_read_from_a_list_or_a_list_literal_and_never_evaluated(self):
        marker = self.dir / "evaluated"
        hostile = "[__import__('pathlib').Path(%r).write_text('x')]" % str(marker)
        cases = [(["Ada Quill", "Bo Reed"], ["Ada Quill", "Bo Reed"]),
                 ("['Ada Quill', \"Bo O'Reed\"]", ["Ada Quill", "Bo O'Reed"]),
                 ("Ada Quill, Bo Reed", ["Ada Quill, Bo Reed"]),
                 ("['Ada Quill', 3]", ["['Ada Quill', 3]"]),
                 ("[unclosed", ["[unclosed"]),
                 (hostile, [hostile]),
                 (..., [])]
        for source, authors in cases:
            with self.subTest(source=source):
                self.assertEqual(self.one(authors=source)["authors"], authors)
        self.assertFalse(marker.exists())

    def test_empty_links_are_dropped(self):
        self.assertEqual(set(self.one(pdf_source="", paper="")["links"]), {"gallery_image"})
        self.assertEqual(set(self.one(image="")["links"]), {"paper", "pdf"})

    def test_refuses_input_it_cannot_convert_faithfully_and_writes_nothing(self):
        bad = {
            "no id": [row(id=...)],
            "empty title": [row(title="  ")],
            "no title": [row(title=...)],
            "duplicate id": [row(), row()],
            "id with a space": [row(id="inv 1")],
            "zero height": [row(h=0)],
            "year as text": [row(year="2030")],
            "script link": [row(paper="javascript:alert(1)")],
            "image path leaves the repository": [row(image="../../other/repo/x.jpg")],
            "terminal escape in title": [row(title="Tide \x1b[2K Tables")],
            "direction override in author": [row(authors=["Ada " + chr(0x202E) + "lliuQ"])],
            "authors as a number": [row(authors=7)],
            "record is not an object": ["tide"],
            "source is not an array": {"figures": [row()]},
            "source is not JSON": "{",
        }
        for name, rows in bad.items():
            with self.subTest(name):
                self.convert(rows, status=2)
                self.assertFalse(self.out.exists())
        self.convert([row()], commit="bf42ab8", status=2)
        self.assertFalse(self.out.exists())


if __name__ == "__main__":
    unittest.main()
