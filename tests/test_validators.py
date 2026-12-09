"""CLI regression cases for grounded reviews, change reports and local figure search."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(os.environ.get("FU_RESEARCH_SUITE_ROOT", Path(__file__).resolve().parents[1] / "fu-research-suite"))
VALIDATE = ROOT / "skills/grounded-review-and-polish/scripts/validate_findings.py"
FIGURES = ROOT / "skills/syssec-paper-guide/scripts/fig1_search.py"


def finding(quote, location="Results paragraph", **extra):
    return dict(id="F-1", severity="MAJOR", responsible_layer="expression", category="EXPR-H1",
                exact_quote=quote, location=location, basis_id="H1", reader_consequence="Scope changes.",
                uncertainty="low", protected_meaning="Preserve denominator.", repair_options=["Clarify."],
                rka_refs=[], **extra)


def report():
    axis_values = {
        "scientific_record": ("Scientific record", "unchanged"),
        "expressed_proposition": ("Expressed proposition", "preserved"),
        "evidence_and_citations": ("Evidence and citations", "selected_uses_unchanged"),
        "quantitative_meaning": ("Quantitative meaning", "preserved"),
        "concept_and_terminology": ("Concept and terminology", "concept_unchanged"),
        "discourse_and_mapping": ("Discourse and mapping", "function_and_order_preserved"),
        "style_and_authorization": ("Style and authorization", "local_choice_only"),
    }
    axes = {k: dict(axis=a, status=s, detail="Inspected both revisions.") for k, (a, s) in axis_values.items()}
    return dict(report_id="r1", issue_ids=[], base_revision="abc", revised_revision=None,
                targets=[dict(location="methods.tex:8-9", intent_id="legacy:methods.tex:8-9")],
                protected_spans=[], axes=axes, review_required=False, auto_apply_policy=None)


class CliChecks(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.main = self.base / "main.tex"
        self.main.write_text(r"\begin{document}" + "\n" + r"\input{methods}" + "\n" + r"\end{document}")
        self.child = self.base / "methods.tex"
        self.child.write_text(r"\section{Results}" + "\n" +
                              r"See Figure~\ref{fig:a}. The \emph{median} is 5\% \cite{paperA} here.")

    def cli(self, script, *args, code=0):
        process = subprocess.run([sys.executable, "-B", str(script), *map(str, args), "--json"],
                                 capture_output=True, text=True)
        self.assertEqual(process.returncode, code, process.stderr + process.stdout)
        return json.loads(process.stdout), process.stderr

    def validate(self, data, *args, code=0):
        source = self.base / "review.json"
        source.write_text(json.dumps(data))
        return self.cli(VALIDATE, source, *args, code=code)[0]

    def anchor(self, entry, code=0):
        return self.validate([entry], "--manuscript", self.main, code=code)

    def test_citation_can_be_omitted_from_rendered_quote(self):
        out = self.anchor(finding("The median is 5% here.", "methods.tex:2"))
        self.assertEqual(out["valid_anchored"][0]["anchor_status"], "normalized")

    def test_citation_supplied_in_quote_must_match(self):
        original = finding(r"The median is 5% \cite{paperB} here.", "methods.tex:2")
        out = self.anchor(original, code=1)
        self.assertEqual(out["quarantined_unanchored"], [dict(original, anchor_status="quarantined")])
        self.assertEqual(out["errors"][0]["index"], 0)

    def test_rendered_reference_with_known_label(self):
        (self.base / "main.aux").write_text(r"\newlabel{fig:a}{{4}{1}{Caption}{figure.4}{}}")
        out = self.anchor(finding("See Figure 4.", "methods.tex:2"))
        self.assertEqual(out["valid_anchored"][0]["anchor_status"], "normalized")
        self.anchor(finding("See Figure 9.", "methods.tex:2"), code=1)

    def test_reference_with_stale_label_goes_to_quarantine(self):
        aux = self.base / "main.aux"
        aux.write_text(r"\newlabel{fig:a}{{4}{1}}")
        os.utime(aux, (1000, 1000))
        self.assertTrue(self.anchor(finding("See Figure 4."), code=1)["quarantined_unanchored"])

    def test_freeform_anchor_may_span_inline_include(self):
        self.main.write_text(r"\begin{document}We observe \input{methods} in both runs.\end{document}")
        self.child.write_text("stable measurements")
        out = self.anchor(finding("We observe stable measurements in both runs."))
        self.assertEqual(out["valid_anchored"][0]["anchor_status"], "exact")

    def test_repeated_text_requires_a_unique_location(self):
        self.child.write_text("First. Same words.\nSecond. Same words.\n")
        self.assertTrue(self.anchor(finding("Same words."), code=1)["quarantined_unanchored"])
        self.assertTrue(self.anchor(finding("Same words.", "methods.tex:2"))["valid_anchored"])

    def test_structural_finding_contradicted_by_heading(self):
        entry = finding("[STRUCTURAL: missing section Results]", anchor_status="structural")
        self.assertTrue(self.anchor(entry, code=1)["quarantined_unanchored"])

    def test_postamble_cannot_anchor(self):
        with self.main.open("a") as doc:
            doc.write("\nObsolete wording that was withdrawn.\n")
        self.assertTrue(self.anchor(finding("Obsolete wording"), code=1)["quarantined_unanchored"])

    def test_snapshot_revision_must_match(self):
        item = finding("See Figure", document_revision="old")
        out = self.validate([item], "--document-revision", "new", "--manuscript", self.main, code=1)
        self.assertEqual(out["quarantined_unanchored"][0]["document_revision"], "old")

    def test_partial_tool_envelope_cannot_pass_as_clean_review(self):
        self.assertFalse(self.validate(dict(status="partial", findings=[]), code=1)["valid"])

    def test_legacy_custom_envelope_schema(self):
        schema = self.base / "custom.json"
        schema.write_text(json.dumps({"type": "object", "properties": {"findings": {
            "type": "array", "items": {"type": "object", "required": ["verdict"]}}}}))
        out = self.validate({"findings": [{"verdict": "ok"}], "round": 2}, "--schema", schema)
        self.assertEqual(out["valid_schema_only"], [{"verdict": "ok"}])
        self.assertEqual((out["count"], out["errors"]), (1, []))

    def test_legacy_file_range_is_a_valid_intent(self):
        self.assertTrue(self.validate(report())["valid"])

    def test_empty_legacy_span_rejected(self):
        data = report()
        data["targets"][0]["intent_id"] = "legacy:"
        self.assertTrue(self.validate(data, code=1)["schema_errors"])

    def test_unknown_denominator_requires_review(self):
        data = report()
        components = dict.fromkeys("value metric unit denominator comparator condition uncertainty".split(),
                                   "preserved")
        components["denominator"] = "unknown"
        data["axes"]["quantitative_meaning"]["components"] = components
        self.assertFalse(self.validate(data, code=1)["valid"])
        data["review_required"] = True
        self.assertTrue(self.validate(data)["valid"])

    def test_non_ascii_tags_cannot_return_unearned_hits(self):
        out, err = self.cli(FIGURES, "--role", "pipeline", "--tags", "中文", code=1)
        self.assertIn("no searchable terms", err)
        self.assertEqual(out, {"results": [], "match_mode": "empty", "fallback": False})

    def test_useful_tags_survive_empty_query(self):
        out, _ = self.cli(FIGURES, "--query", "the", "--tags", "jailbreak")
        self.assertEqual(out["match_mode"], "scored")
        self.assertGreater(out["results"][0]["score"], 0)

    def test_useful_query_survives_empty_tags(self):
        out, _ = self.cli(FIGURES, "--query", "prompt injection", "--tags", ",")
        self.assertEqual(out["match_mode"], "scored")
        self.assertFalse(out["fallback"])

    def test_corrupt_extra_record_does_not_hide_valid_following_record(self):
        extra = self.base / "figs.jsonl"
        good = dict(id="local-id", title="quokkawatcher", role="concept", year="in press")
        extra.write_bytes(b'{"id":"broken\xff"}\n' + json.dumps(good).encode() + b"\n")
        out, err = self.cli(FIGURES, "--corpus", extra, "--query", "quokkawatcher")
        self.assertIn("skipped 1", err)
        self.assertEqual([r["id"] for r in out["results"]], ["local-id"])


if __name__ == "__main__":
    unittest.main()
