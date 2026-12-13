"""Exercise local review receipts via their public CLI against realistic versioned targets."""
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest


SUITE = Path(os.environ.get("FU_RESEARCH_SUITE_ROOT", Path(__file__).resolve().parents[1] / "fu-research-suite"))
ORCHESTRATOR = SUITE / "skills/research-orchestrator"
CLI = ORCHESTRATOR / "scripts/validate_review_receipt.py"
GUIDE = ORCHESTRATOR / "references/review-receipts.md"


def receipt(**fields):
    value = dict(
        schema_version=1, target="paper/Results/S2", input_revision="m12+d3",
        role="citation_checker", requested_tool="claude_code", requested_model="claude-opus-5-5",
        actual_tool="claude_code", actual_model="claude-opus-5-5",
        maker_family="gpt", reviewer_family="claude", first_pass="isolated", run_status="completed",
        evidence_checked=[{"kind": "source_read", "locator": "Example 2026, Table 2, row B",
                           "result": "Both listed models show the stated 5 ms median."}],
        verdict="supported")
    value.update(fields)
    return value


class ReviewReceiptTests(unittest.TestCase):
    def cli(self, value, *options, code=0):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "attempt.json"
            content = value if isinstance(value, str) else json.dumps(value)
            p.write_text(content)
            result = subprocess.run([sys.executable, "-B", str(CLI), str(p), "--json", *options],
                                    capture_output=True, text=True)
            self.assertEqual(result.returncode, code, result.stdout + result.stderr)
            self.assertEqual(p.read_text(), content)
            return json.loads(result.stdout) if result.stdout else result.stderr

    def test_current_independent_source_check(self):
        out = self.cli(receipt(), "--target", "paper/Results/S2", "--input-revision", "m12+d3",
                       "--role", "citation_checker", "--require-independent", "--require-supported")
        self.assertTrue(out["independent_check"] and out["accepted"] and out["revision_matches"])
        self.assertEqual(out["route"], "matched")

    def test_stale_evidence_revision(self):
        out = self.cli(receipt(), "--target", "paper/Results/S2", "--input-revision", "m12+d4", code=1)
        self.assertTrue(out["valid"] and out["target_matches"])
        self.assertFalse(out["revision_matches"] or out["accepted"])

    def test_target_and_role_are_independently_scoped(self):
        out = self.cli(receipt(), "--role", "visual_checker", "--target", "paper/Fig1", code=1)
        self.assertFalse(out["target_matches"] or out["role_matches"])
        self.assertEqual(len(out["gate_errors"]), 2)

    def test_documented_abstract_only_receipt_cannot_clear_the_claim(self):
        example = re.search(r"```json\n(.*?)\n```", GUIDE.read_text(), re.S).group(1)
        out = self.cli(example)
        self.assertTrue(out["valid"])
        self.assertEqual((out["run_status"], out["verdict"]), ("completed", "insufficient_evidence"))
        self.assertFalse(self.cli(example, "--require-independent", code=1)["independent_check"])

    def test_counterevidence_is_independent_but_blocks_support(self):
        value = receipt(verdict="contradicted", evidence_checked=[dict(kind="source_read",
                        locator="Table 2, rows A/B", result="Only A has a 5 ms median.")],
                        finding_ids=["F-14"], disposition=dict(action="patch", reason="Restore the approved scope.",
                        affected_revision="m13", pi_decision="not_needed"))
        self.assertTrue(self.cli(value, "--require-independent")["accepted"])
        self.assertFalse(self.cli(value, "--require-supported", code=1)["accepted"])

    def test_bounded_support_records_its_scope(self):
        value = receipt(verdict="bounded")
        self.assertFalse(self.cli(value, code=1)["valid"])
        value["scope_limit"] = "only the two listed models"
        self.assertTrue(self.cli(value, "--require-independent")["independent_check"])
        self.assertFalse(self.cli(value, "--require-supported", code=1)["accepted"])

    def test_no_dispatch_or_quota_failure(self):
        for status in ("skipped", "unavailable", "failed"):
            with self.subTest(status=status):
                value = receipt(run_status=status, actual_model=None, actual_tool=None, first_pass="unknown",
                                reviewer_family="unknown", verdict="not_assessed", evidence_checked=[],
                                reason="No review began.", next_action="Retry the same frozen packet.")
                self.assertEqual(self.cli(value)["route"], "not_run")
                self.assertFalse(self.cli(value, "--require-independent", code=1)["independent_check"])
                value["evidence_checked"] = receipt()["evidence_checked"]
                self.assertFalse(self.cli(value, code=1)["valid"])

    def test_partial_review_retains_what_was_checked(self):
        value = receipt(run_status="partial", verdict="insufficient_evidence", reason="Timed out after the abstract.",
                        next_action="Inspect Table 2 before stamping a verdict.")
        self.assertTrue(self.cli(value)["valid"])
        value["verdict"] = "supported"
        self.assertFalse(self.cli(value, code=1)["valid"])

    def test_same_family_fallback_and_prior_information(self):
        value = receipt(actual_tool="codex", actual_model="gpt-6.2", reviewer_family="gpt")
        out = self.cli(value, "--require-independent", code=1)
        self.assertEqual(out["route"], "tool_changed")
        self.assertTrue(out["valid"])
        for exposure in ("shared", "unknown"):
            with self.subTest(first_pass=exposure):
                self.assertFalse(self.cli(receipt(first_pass=exposure), "--require-independent",
                                          code=1)["independent_check"])

    def test_an_unreported_model_on_a_single_family_tool_is_a_separate_lower_grade(self):
        codex = receipt(requested_tool="codex", actual_tool="codex", requested_model="gpt-6.3-astra",
                        actual_model="unknown", maker_family="claude", reviewer_family="unknown")
        strict = self.cli(codex, "--require-independent", code=1)
        self.assertEqual((strict["independent_check"], strict["independence"]), (False, "unconfirmed"))
        self.assertIn("--allow-unconfirmed-model", strict["gate_errors"][0])
        allowed = self.cli(codex, "--require-independent", "--allow-unconfirmed-model")
        self.assertEqual((allowed["independent_check"], allowed["independence"], allowed["accepted"]),
                         (False, "unconfirmed", True))
        self.assertEqual(self.cli(receipt(), "--require-independent")["independence"], "confirmed")
        for change in (dict(maker_family="gpt"), dict(requested_model=None), dict(requested_model="claude-opus-5-5"),
                       dict(requested_tool="http_chat_completions", actual_tool="http_chat_completions"),
                       dict(first_pass="shared"), dict(reviewer_family="gpt"), dict(requested_tool="claude_code")):
            with self.subTest(change=change):
                out = self.cli(dict(codex, **change), "--require-independent", "--allow-unconfirmed-model", code=1)
                self.assertEqual(out["independence"], "none")

    def test_report_observed_model_change_without_counting_unknown_model(self):
        out = self.cli(receipt(actual_model="claude-sonnet-4-6"), "--require-independent")
        self.assertEqual(out["route"], "model_differs_from_request")
        self.assertEqual(self.cli(receipt(actual_model="unknown"), "--require-independent",
                                  code=1)["route"], "model_unobserved")

    def test_host_and_backend_are_separate(self):
        value = receipt(actual_tool="codex", requested_tool="codex", actual_model="gpt-model",
                        reviewer_family="gpt", maker_family="claude", maker_tool="codex",
                        maker_model="claude-opus-5-5")
        self.assertTrue(self.cli(value, "--require-independent")["independent_check"])
        self.assertFalse(self.cli(receipt(reviewer_family="gpt"), code=1)["valid"])

    def test_visual_must_see_render_and_numeric_must_recompute(self):
        for role, kind in (("visual_checker", "render_read"), ("numeric_checker", "recomputed"),
                           ("panel_reader", "document_read")):
            with self.subTest(role=role):
                value = receipt(role=role)
                self.assertFalse(self.cli(value, code=1)["valid"])
                value["evidence_checked"] = [dict(kind=kind, locator="f3-r7, panel A",
                    result="Independent check against the specified unit and legend.")]
                self.assertTrue(self.cli(value, "--require-independent")["independent_check"])

    def test_forged_proof_extra_fields_bad_version_and_missing_input(self):
        for change in (dict(evidence_checked=[]), dict(schema_version=2), dict(schema_version=True),
                       dict(rka_independent=True), dict(input_revision=" "), dict(actual_tool=None),
                       dict(actual_model=None)):
            with self.subTest(change=change):
                self.assertFalse(self.cli(receipt(**change), code=1)["valid"])
        self.assertIn("duplicate JSON field", self.cli('{"run_status":"failed","run_status":"completed"}', code=2))
        self.assertIn("Cannot read", self.cli("{", code=2))

    def test_unknown_evidence_proof_is_not_a_decisive_check(self):
        for key in ("locator", "result"):
            value = receipt()
            value["evidence_checked"][0][key] = "unknown"
            self.assertFalse(self.cli(value, code=1)["valid"])

    def test_alias_model_prefixes_cannot_spoof_family(self):
        for model, claimed_family in (("o3", "claude"), ("o4-mini", "gemini"), ("opus-5.5", "gpt")):
            with self.subTest(model=model, claimed_family=claimed_family):
                bad = receipt(actual_model=model, reviewer_family=claimed_family, maker_family=claimed_family)
                self.assertFalse(self.cli(bad, code=1)["valid"])
        good = receipt(actual_model="o3-mini", reviewer_family="gpt", maker_family="gemini")
        self.assertTrue(self.cli(good, "--require-independent")["independent_check"])

    def test_render_read_requires_artifact_locator_and_substantive_observation(self):
        vague_loc = receipt(
            role="visual_checker",
            evidence_checked=[{"kind": "render_read", "locator": "figure 1",
                               "result": "Legend color matches red attack curve and 40 ms label."}],
        )
        self.assertFalse(self.cli(vague_loc, code=1)["valid"])
        rubber_stamp = receipt(
            role="visual_checker",
            evidence_checked=[{"kind": "render_read", "locator": "fig1.png, page 1", "result": "Looks good."}],
        )
        self.assertFalse(self.cli(rubber_stamp, code=1)["valid"])
        concrete = receipt(
            role="visual_checker",
            evidence_checked=[{"kind": "render_read", "locator": "fig1.png, page 1, sha256:9f8a",
                               "result": "Red dashed curve sits below 40 ms y-tick and matches legend."}],
        )
        self.assertTrue(self.cli(concrete, "--require-independent")["independent_check"])


if __name__ == "__main__":
    unittest.main()
