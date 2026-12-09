"""Independent command-line checks against manuscript pairs from the upgrade audit."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(os.environ.get("FU_RESEARCH_SUITE_ROOT",
                           Path(__file__).resolve().parents[1] / "fu-research-suite"))
SCRIPT = ROOT / "skills/grounded-review-and-polish/scripts/verify_prose_fidelity.py"


class FidelityTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.directory = Path(temp.name)

    def write(self, name, contents):
        path = self.directory / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(contents, encoding="utf-8")
        return path

    def cli(self, *args, code):
        result = subprocess.run([sys.executable, str(SCRIPT), *map(str, args), "--json"],
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, code, result.stdout + result.stderr)
        return json.loads(result.stdout)["findings"]

    def diff(self, before, after, code):
        return self.cli("diff", "--before", self.write("old.tex", before),
                        "--after", self.write("new.tex", after), code=code)

    def test_scientific_notation(self):
        self.diff("FPR 2e-6.", "FPR 0.000002.", 0)
        findings = self.diff("FPR 2e-6.", "FPR 3e-6.", 1)
        self.assertEqual(findings[0]["check"], "H1-number")

    def test_bytes_and_counted_billions(self):
        self.diff("8 B", "8 bytes", 0)
        self.diff("8 B", "8", 1)
        self.diff("2B flows", "2,000,000,000 flows", 0)

    def test_rate_units(self):
        self.diff("5 Mbit/s", "5 Mbps", 0)
        self.diff("5 Mbit/s", "5 Gbit/s", 1)

    def test_comparator_aliases_on_both_sides(self):
        self.diff(r"$3 \le x \leq 4$", "$3 <= x <= 4$", 0)
        self.diff(r"$3 \le x \leq 4$", "$3 >= x <= 4$", 1)

    def test_formatted_cell_contents(self):
        a = r"\multicolumn{2}{p{2cm}}{\textcolor[rgb]{0.5,0,0}{8 ms}}"
        b = r"\multicolumn{1}{p{3cm}}{\textcolor[rgb]{0.9,0,0}{8 ms}}"
        self.diff(a, b, 0)
        findings = self.diff(a, b.replace("8 ms", "9 ms"), 1)
        self.assertEqual([f["check"] for f in findings], ["H1-number"])

    def test_spread_unit_placement(self):
        before = r"Latency was 2.1 $\pm$ 0.3 ms."
        self.diff(before, r"Latency was 2.1 ms ($\pm$ 0.3).", 0)
        self.diff(before, r"Latency was 2.1 ms ($\pm$ 0.3 s).", 1)

    def test_swap_is_visible_alongside_separate_change(self):
        old = r"TPR 90\%, FPR 10\%. Latency 5 ms."
        new = r"TPR 10\%, FPR 90\%. Latency 8 ms."
        findings = self.diff(old, new, 1)
        self.assertTrue({"H1-context", "H1-number"} <= {f["check"] for f in findings})

    def test_evidence_reference_change(self):
        findings = self.diff(r"Result \evref{clm_X}.", r"Result \evref{clm_Y}.", 1)
        self.assertIn("evidence-ref-removed", {f["check"] for f in findings})

    def test_citation_binding_while_adding_unrelated_key(self):
        findings = self.diff(r"One \cite{a}. Two. Three.",
                             r"One. Two \cite{a}. Three \cite{b}.", 1)
        self.assertTrue({"citation-context", "citation-added"} <= {f["check"] for f in findings})

    def test_child_offsets_and_suppressed_include(self):
        child = self.write("sections/child.tex", "Ordinary prose.\nSure!\n")
        main = self.write("main.tex", r"\input{sections/child} % fidelity-ok")
        findings = self.cli("scan", main, code=1)
        self.assertEqual([(f["file"], f["line"]) for f in findings], [(str(child.resolve()), 2)])

    def test_ended_manuscript(self):
        self.write("child.tex", r"\verb|\end{document}| \end{document} \input{not-rendered}")
        main = self.write("main.tex", "\\begin{document}\n\\input{child}\nXXX\n")
        self.assertEqual(self.cli("scan", main, code=0), [])

    def test_security_paper_terms_and_significance_markers(self):
        main = self.write("main.tex", r"\begin{abstract}As an AI assistant for SOC analysts, "
                          r"the tool summarizes MQTT logs.\end{abstract}" + "\n0.91** & 0.85**")
        self.assertEqual(self.cli("scan", main, "--fail-on", "MINOR", code=0), [])
        main.write_text("As an AI, I cannot edit the manuscript.\n**Accidental markup**", encoding="utf-8")
        self.assertEqual({f["check"] for f in self.cli("scan", main, code=1)},
                         {"E6-chat-residue", "E6-markdown-bold"})

    def test_figure_and_range_reference_forms(self):
        main = self.write("main.tex", r"\label{fig:a}\label{fig:b}\label{fig:c}"
                          r"\figref{fig:a} and \crefrange{fig:b}{fig:c}.")
        self.assertEqual(self.cli("scan", main, "--fail-on", "MINOR", code=0), [])

    def test_revision_plan_downgrades_declared_updates_but_catches_undeclared_drift(self):
        before = self.write("old.tex", "Recall was 94% on Hub A.\nLatency stayed below 12 ms on Hub B.\n")
        after = self.write("new.tex", "Recall was 82% on Hub A.\nLatency stayed below 12 ms on Hub B.\n")
        plan = self.write("revision.json", json.dumps({
            "version": 1,
            "sources": {"S1": {"path": "eval.csv", "sha256": "deadbeef", "locator": "row 4"}},
            "targets": [{"path": "new.tex", "base_sha256": "deadbeef", "edits": [
                {"old": "Recall was 94% on Hub A.", "new": "Recall was 82% on Hub A.", "source_ids": ["S1"]}
            ]}]
        }))
        findings = self.cli("diff", "--before", before, "--after", after, "--revision-plan", plan, code=0)
        self.assertEqual(findings[0]["severity"], "INFO")
        self.assertTrue(findings[0].get("evidenced_update"))
        # Undeclared edit on line 2 still triggers CRITICAL exit 1.
        drifted = self.write("drift.tex", "Recall was 82% on Hub A.\nLatency stayed below 8 ms on Hub B.\n")
        bad = self.cli("diff", "--before", before, "--after", drifted, "--revision-plan", plan, code=1)
        self.assertEqual([f["check"] for f in bad if f["severity"] != "INFO"], ["H1-number"])


if __name__ == "__main__":
    unittest.main()
