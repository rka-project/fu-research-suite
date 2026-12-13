"""Venue, funder and methodology regressions at their public lookup and scan interfaces."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from urllib.parse import urlparse


PLUGIN = Path(os.environ.get("FU_RESEARCH_SUITE_ROOT", Path(__file__).resolve().parents[1] / "fu-research-suite"))
SCANNER = PLUGIN / "skills" / "grounded-review-and-polish" / "scripts" / "verify_prose_fidelity.py"


def profile(group, name):
    return json.loads((PLUGIN / "resources" / group / (name + ".yaml")).read_text())


class ProfileTests(unittest.TestCase):
    def scan(self, source, *args, name="draft.tex"):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / name
            path.write_text(source)
            run = subprocess.run(
                [sys.executable, str(SCANNER), "scan", str(path), "--json", *args],
                capture_output=True, text=True, timeout=10)
        self.assertIn(run.returncode, (0, 1), run.stderr)
        findings = json.loads(run.stdout)["findings"]
        self.assertNotIn("profile-error", [finding["check"] for finding in findings])
        return run.returncode, findings

    def test_description_uses_its_own_required_sections(self):
        for name in ("nsf_pappg", "nsf_satc", "nsf_career"):
            with self.subTest(name=name):
                code, findings = self.scan(r"\section{Broader Impacts}", "--funder", name,
                                           "--document-type", "project_description")
                self.assertEqual((code, findings), (0, []))
                code, findings = self.scan(r"\section{Research Plan}", "--funder", name,
                                           "--document-type", "project_description")
                self.assertEqual(code, 1)
                self.assertEqual([f["after"] for f in findings], ["Broader Impacts"])

    def test_summary_needs_its_other_two_components(self):
        code, findings = self.scan(r"\section{Broader Impacts}", "--funder", "nsf_satc",
                                   "--document-type", "project_summary")
        self.assertEqual(code, 1)
        self.assertEqual({f["after"] for f in findings}, {"Overview", "Intellectual Merit"})

    def test_unknown_nsf_source_does_not_masquerade_as_a_summary(self):
        code, findings = self.scan(r"\section{Prior Work}", "--funder", "nsf_career")
        self.assertEqual(code, 0)
        self.assertEqual([f["check"] for f in findings], ["funder-document-type"])

    def test_filename_identifies_correct_document(self):
        code, findings = self.scan(r"\section{Broader Impacts}", "--funder", "nsf_pappg",
                                   name="project-description.tex")
        self.assertEqual((code, findings), (0, []))

    def test_portal_disclosures_do_not_require_manuscript_headings(self):
        for name in ("sp", "usenix"):
            source = r"\appendix\section{Open Science}" if name == "usenix" else r"\section{Methods}"
            with self.subTest(name=name):
                code, findings = self.scan(source, "--venue", name, "--paper-type", "measurement")
                self.assertEqual(code, 0)
                self.assertFalse(any(f["severity"] == "MAJOR" for f in findings))

    def test_iclr_in_paper_disclosure_is_required(self):
        code, findings = self.scan(r"\section{Reproducibility}", "--venue", "iclr")
        self.assertEqual(code, 1)
        self.assertIn("AI use statement", [f["after"] for f in findings])
        code, _ = self.scan(r"\section{AI Use Statement}", "--venue", "iclr")
        self.assertEqual(code, 0)

    def test_pinned_policy_sources_and_applicability(self):
        venues = {"sp": ("ieee-security.org", 2027), "usenix": ("usenix.org", 2027),
                  "ccs": ("sigsac.org", 2026), "ndss": ("ndss-symposium.org", 2027),
                  "iclr": ("iclr.cc", 2027), "neurips": ("neurips.cc", 2026)}
        for name, (domain, year) in venues.items():
            with self.subTest(name=name):
                p = profile("venues", name)
                self.assertTrue(urlparse(p["source_url"]).hostname.endswith(domain))
                self.assertEqual(p["verified_cycle"], year)
                self.assertTrue(p["ai_use_disclosure"]["applies_when"])
                for rule in p["required_sections"]:
                    self.assertIn(rule["check_target"], ("manuscript", "portal_only"))
                    self.assertIn(rule["requirement_level"], ("mandatory", "conditional", "encouraged"))

    def test_jae_profile_is_a_journal_profile(self):
        p = profile("venues", "jae")
        self.assertTrue(urlparse(p["source_url"]).hostname.endswith("sciencedirect.com"))
        self.assertEqual(p["verified_cycle"], 2026)
        self.assertIn("250 words", p["format"]["main_body_pages"])
        self.assertIn("double anonymized", p["format"]["anonymity"])
        self.assertTrue(p["ai_use_disclosure"]["applies_when"])
        for rule in p["required_sections"]:
            self.assertEqual(rule["applies_to"], ["empirical", "theory"])
        # The AI declaration is conditional: a paper without it is not failed, a paper with it passes.
        code, findings = self.scan(r"\section{Results}", "--venue", "jae", "--paper-type", "empirical")
        self.assertEqual(code, 0)
        self.assertEqual([f["severity"] for f in findings if f["check"] == "venue-section-missing"], ["MINOR"])
        self.assertEqual(sum(f["check"] == "portal-reminder" for f in findings), 3)
        heading = (r"\section*{Declaration of generative AI and AI-assisted technologies "
                   r"in the manuscript preparation process}")
        code, findings = self.scan(heading, "--venue", "jae", "--paper-type", "empirical")
        self.assertEqual(code, 0)
        self.assertFalse([f for f in findings if f["check"] == "venue-section-missing"])
        # A security paper type gets none of the journal's rules.
        code, findings = self.scan(r"\section{Results}", "--venue", "jae", "--paper-type", "system")
        self.assertEqual([f for f in findings if f["check"] in ("venue-section-missing", "portal-reminder")], [])

    def test_approach_for_SaTC_RES_with_TTE_is_distinguishable(self):
        p = profile("funders", "nsf_satc")
        self.assertIn("RES: TTE:", p["program_structure"]["title"])
        self.assertIn("first keyword", p["program_structure"]["keywords"])
        self.assertEqual(urlparse(p["edu_notice"]).hostname, "www.nsf.gov")
        docs = {doc["id"]: doc["note"] for doc in p["required_documents"]}
        self.assertIn("more than one investigator AND", docs["collaboration_plan"])
        self.assertIn("> $600,000", docs["collaboration_plan"])
        self.assertIn("computing", docs["bpc_plan"])

    def test_benchmark_and_expression_namespaces(self):
        p = profile("pitfalls", "kouwe19_bench")
        groups = {g["id"]: g for g in p["categories"]}
        flaws = {f["id"]: f for group in groups.values() for f in group["flaws"]}
        self.assertEqual(len(flaws), 22)
        self.assertEqual(groups["E"]["title"], "Benchmarking omissions")
        self.assertEqual(groups["F"]["title"], "Missing information")
        self.assertEqual(flaws["B3"]["title"], "Bad math")
        self.assertIn("ratios of overheads", flaws["F4"]["description"])
        self.assertIn("default settings", flaws["D1"]["remedy"])


if __name__ == "__main__":
    unittest.main()
