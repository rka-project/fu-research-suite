"""The first-reading check: the pinned reader scripts, the checkpoint plan, and the records made from reader answers.

No model is called. The readers are played by a local chat-completions endpoint in a thread.
"""
import hashlib
import http.server
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import unittest


ROOT = Path(os.environ.get("FU_RESEARCH_SUITE_ROOT", Path(__file__).resolve().parents[1] / "fu-research-suite"))
REVIEW = ROOT / "skills/grounded-review-and-polish"
VENDOR = REVIEW / "vendor/review-academic-writing"
FIRST_READING = REVIEW / "scripts/first_reading.py"
DISPATCH = VENDOR / "scripts/dispatch_reader.py"
VALIDATE_FINDINGS = REVIEW / "scripts/validate_findings.py"
VALIDATE_RECEIPT = ROOT / "skills/research-orchestrator/scripts/validate_review_receipt.py"

sys.dont_write_bytecode = True
sys.path.insert(0, str(FIRST_READING.parent))
import first_reading as fr  # noqa: E402

# Invented teaching text: the BLE smart-lock relay monitor. B0001 heading, B0002, B0003 heading, B0004, B0005,
# B0006 heading, B0007. "the monitor" occurs once in each of B0004, B0005 and B0007.
MANUSCRIPT = """# Relay detection for BLE smart locks

A relay attacker forwards live frames between a distant key and the lock. We present a hub-side check that times each exchange and flags sessions whose round trip is too slow for a nearby key.

## Design

The hub records the round trip of every challenge. A session is flagged when the monitor sees an RTB above the calibrated limit for that lock model.

The hub keeps one limit per lock model, and the monitor updates it after each firmware release.

## Evaluation

We replay 3,000 recorded sessions on three lock models. In this set the monitor flags every relayed session, and it flags 12 of the 2,400 direct sessions.
"""
# Invented teaching text: acoustic injection on MEMS microphones.
LATEX = r"""\documentclass{article}
% The reader of the PDF never sees this comment.
\begin{document}
\section{Introduction}

Acoustic injection drives a MEMS microphone at its resonant frequency. The injected tone appears as a voice command.

\section{Design}

The guard compares two microphones. The guard rejects a command when the DPR exceeds its limit.
\end{document}
"""
PROFILE = json.loads((VENDOR / "assets/reader-profile.json").read_text(encoding="utf-8"))
MAKER = ["--maker-tool", "claude_code", "--maker-model", "claude-fixture-1", "--maker-family", "claude"]


def issue(number, block_id, quote, category="unavailable_prerequisite", severity="major", confidence="high"):
    return {"id": "R%d" % number, "category": category, "anchor": {"block_id": block_id, "quote": quote},
            "reader_question": "What does this refer to?", "consequence": "The reader cannot tell what is measured.",
            "severity": severity, "confidence": confidence}


def run(script, *argv, cwd=None):
    return subprocess.run([sys.executable, "-B", str(script), *[str(a) for a in argv]],
                          capture_output=True, text=True, timeout=120, cwd=cwd)


class ReaderEndpoint:
    """A chat-completions endpoint that answers each prefix packet from `answers`, keyed by the last visible block.

    An answer is {"issues": [...], "cannot_place": [...]} or a string sent back as it is. A block without an
    answer gets a reader that raises nothing.
    """

    def __init__(self):
        self.answers = {}
        self.model = "stub-reader-1"
        self.requests = []
        self.lock = threading.Lock()
        endpoint = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", "0"))))
                packet = json.loads(body["messages"][1]["content"].rsplit("\n\n", 1)[1])
                last = packet["blocks"][-1]["block_id"]
                with endpoint.lock:
                    endpoint.requests.append(last)
                    number = len(endpoint.requests)
                answer = endpoint.answers.get(last, {})
                if not isinstance(answer, str):
                    observation = {k: packet[k] for k in ("snapshot_id", "checkpoint_id", "prefix_sha256", "packet_sha256")}
                    observation.update({"understanding": "The text so far describes work read through %s." % last, "issues": []})
                    observation.update(answer)
                    answer = json.dumps(observation)
                envelope = {"id": "chatcmpl-%04d" % number, "object": "chat.completion",
                            "choices": [{"index": 0, "message": {"role": "assistant", "content": answer}, "finish_reason": "stop"}],
                            "usage": {"prompt_tokens": 200, "completion_tokens": 50, "total_tokens": 250}}
                if endpoint.model is not None:
                    envelope["model"] = endpoint.model
                payload = json.dumps(envelope).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)

            def log_message(self, *args):
                pass

        self.httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.thread = threading.Thread(target=self.httpd.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True)
        self.thread.start()

    @property
    def base_url(self):
        return "http://127.0.0.1:%d/v1" % self.httpd.server_address[1]

    def close(self):
        self.httpd.shutdown()
        self.httpd.server_close()


class VendorPinTests(unittest.TestCase):
    """The copy is the source commit's bytes: an edit, a missing file, or an added file fails here."""

    def test_every_file_matches_its_recorded_sha256_and_no_other_file_exists(self):
        record = json.loads((VENDOR / "VENDOR.json").read_text(encoding="utf-8"))
        self.assertEqual(sorted(record), ["commit", "files", "license", "source"])
        self.assertEqual(record["source"], "https://github.com/rka-project/review-academic-writing")
        self.assertRegex(record["commit"], r"^[0-9a-f]{40}$")
        self.assertEqual(record["license"], "Apache-2.0")
        present = {p.relative_to(VENDOR).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
                   for p in VENDOR.rglob("*") if p.is_file() and p.name != "VENDOR.json"}
        self.assertEqual(present, record["files"])
        for name in ("scripts/review_packets.py", "scripts/dispatch_reader.py", "scripts/masked_reader.py",
                     "assets/prompts/prefix.txt", "assets/reader-profile.json", "assets/masked-reader-profile.json", "LICENSE"):
            self.assertIn(name, record["files"])


class Workspace(unittest.TestCase):
    """A temporary project with the manuscript and its index."""

    text, filename = MANUSCRIPT, "relay.md"

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name).resolve()
        self.manuscript = self.dir / self.filename
        self.manuscript.write_text(self.text, encoding="utf-8")
        self.index_path = self.dir / "index.json"
        done = run(FIRST_READING, "index", "--manuscript", self.manuscript, "--out", self.index_path)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.index_output = done.stdout
        self.index = json.loads(self.index_path.read_text(encoding="utf-8"))
        self.blocks = {b["block_id"]: b for b in self.index["blocks"]}

    def plan(self, *schedule, out="plan.json", code=0):
        done = run(FIRST_READING, "plan", "--index", self.index_path, "--out", self.dir / out, *schedule)
        self.assertEqual(done.returncode, code, done.stdout + done.stderr)
        return json.loads((self.dir / out).read_text(encoding="utf-8")) if code == 0 else done.stderr

    def words_through(self, block_id):
        return len(self.text[:self.blocks[block_id]["end_offset"]].split())


class IndexAndPlanTests(Workspace):
    def test_index_reports_the_snapshot_and_refuses_an_existing_output(self):
        self.assertEqual(self.index["snapshot_id"], "sha256:" + hashlib.sha256(MANUSCRIPT.encode()).hexdigest())
        self.assertEqual([b["block_id"] for b in self.index["blocks"]], ["B%04d" % n for n in range(1, 8)])
        self.assertIn(self.index["snapshot_id"], self.index_output)
        self.assertIn("7 blocks", self.index_output)
        before = self.index_path.read_bytes()
        again = run(FIRST_READING, "index", "--manuscript", self.manuscript, "--out", self.index_path)
        self.assertEqual(again.returncode, 2)
        self.assertIn("already exists", again.stderr)
        self.assertEqual(self.index_path.read_bytes(), before)

    def assert_entries(self, entries, expected):
        """`expected` is (id, block) pairs; every entry stops at the end of its block with a quote that names one place."""
        self.assertEqual([(e["id"], e["anchor"]["block_id"]) for e in entries], expected)
        for entry in entries:
            self.assertEqual(sorted(entry), ["anchor", "id", "mode", "reason", "words_seen"])
            self.assertEqual(entry["mode"], "bounded-request")
            block = self.blocks[entry["anchor"]["block_id"]]
            self.assertEqual(block["text"].count(entry["anchor"]["quote"]), 1)
            self.assertTrue(block["text"].endswith(entry["anchor"]["quote"]))
            self.assertEqual(entry["words_seen"], self.words_through(block["block_id"]))

    def test_section_ends_stop_at_the_last_body_block_of_each_section(self):
        entries = self.plan("--section-ends")
        self.assert_entries(entries, [("S01", "B0002"), ("S02", "B0005"), ("S03", "B0007")])
        self.assertEqual([e["reason"] for e in entries], ['end of section "Relay detection for BLE smart locks"',
                                                         'end of section "Design"', 'end of section "Evaluation"'])
        top = self.plan("--section-ends", "--max-level", "1", out="top.json")
        self.assert_entries(top, [("S01", "B0007")])

    def test_after_words_stops_at_the_end_of_the_block_that_holds_the_word(self):
        last_of_intro = self.words_through("B0002")
        inside_design = self.words_through("B0003") + 4
        entries = self.plan("--after-words", last_of_intro, inside_design)
        self.assert_entries(entries, [("W01", "B0002"), ("W02", "B0004")])
        self.assertEqual(entries[0]["words_seen"], last_of_intro)
        self.assertGreater(entries[1]["words_seen"], inside_design)
        first_of_next = self.plan("--after-words", last_of_intro + 1, out="next.json")
        self.assert_entries(first_of_next, [("W01", "B0003")])

    def test_through_block_takes_the_named_blocks_in_the_order_given(self):
        self.assert_entries(self.plan("--through-block", "B0005", "B0002"), [("B01", "B0005"), ("B02", "B0002")])

    def test_plan_refusals_write_nothing(self):
        cases = {
            "the text has %d words" % len(MANUSCRIPT.split()): ["--after-words", "100000"],
            "B0099 is not a block of the index": ["--through-block", "B0099"],
            "would send the same prefix to two readers": ["--after-words", "3", "4"],
            "--max-level applies to --section-ends only": ["--through-block", "B0002", "--max-level", "1"],
            "not allowed with argument": ["--section-ends", "--through-block", "B0002"],
            "one of the arguments": [],
        }
        for message, schedule in cases.items():
            self.assertIn(message, self.plan(*schedule, out="refused.json", code=2))
            self.assertFalse((self.dir / "refused.json").exists())
        self.plan("--section-ends")
        before = (self.dir / "plan.json").read_bytes()
        self.assertIn("already exists", self.plan("--through-block", "B0002", code=2))
        self.assertEqual((self.dir / "plan.json").read_bytes(), before)

    def test_help_says_what_section_ends_finds_in_latex_source(self):
        for argv in (["--help"], ["plan", "--help"]):
            done = run(FIRST_READING, *argv)
            self.assertEqual(done.returncode, 0)
            self.assertIn("usage", done.stdout.lower())
            self.assertIn("is not a Markdown heading", " ".join(done.stdout.split()))

    def test_the_script_imports_no_network_module(self):
        source = FIRST_READING.read_text(encoding="utf-8")
        self.assertNotRegex(source, r"(?m)^\s*(import|from)\s+(urllib|http|socket|requests|ssl|dispatch_reader)\b")


class LatexPlanTests(Workspace):
    text, filename = LATEX, "guard.tex"

    def test_section_ends_sees_no_latex_section_and_gives_one_checkpoint_at_the_end(self):
        entries = self.plan("--section-ends")
        self.assertEqual([(e["id"], e["anchor"]["block_id"]) for e in entries], [("S01", self.index["blocks"][-1]["block_id"])])
        self.assertEqual(entries[0]["reason"], "end of the text before the first heading")


class ReaderCase(Workspace):
    """A workspace with the stub endpoint, and the two commands that follow the plan: dispatch and collect."""

    def setUp(self):
        super().setUp()
        self.endpoint = ReaderEndpoint()
        self.addCleanup(self.endpoint.close)
        self.config = self.dir / "llm.json"
        self.config.write_text(json.dumps({"base_url": self.endpoint.base_url, "model": "fake-llm",
                                           "timeout_seconds": 30, "retry_backoff_seconds": 0.01}))
        self.profile = self.dir / "profile.json"
        self.profile.write_text(json.dumps(PROFILE))
        self.events = self.dir / "events"
        self.findings_path = self.dir / "review/findings.json"
        self.leads_path = self.dir / "review/findings.cannot-place.json"
        self.receipts = self.dir / "review/receipts"

    def dispatch(self, *options, code=0):
        done = run(DISPATCH, "prefix-batch", "--plan", self.dir / "plan.json", "--profile", self.profile,
                   "--index", self.index_path, "--events", self.events, "--runtime", "http", "--config", self.config,
                   *options, cwd=self.dir)
        self.assertEqual(done.returncode, code, done.stdout + done.stderr)
        return {row["plan_id"]: row["status"] for row in json.loads((self.events / "prefix-batch.json").read_text())["entries"]}

    def collect(self, *maker, code=0):
        done = run(FIRST_READING, "collect", "--index", self.index_path, "--events", self.events,
                   "--manuscript", self.manuscript, *(maker or MAKER),
                   "--out-findings", self.findings_path, "--out-receipts", self.receipts)
        self.assertEqual(done.returncode, code, done.stdout + done.stderr)
        return done.stdout if code == 0 else done.stderr

    def findings(self):
        return json.loads(self.findings_path.read_text(encoding="utf-8"))

    def receipt(self, plan_id):
        return json.loads((self.receipts / (plan_id + ".receipt.json")).read_text(encoding="utf-8"))

    def checkpoint(self, plan_id):
        return json.loads((self.events / (plan_id + ".packet.json")).read_text(encoding="utf-8"))["checkpoint_id"]

    def validate_findings(self):
        """The suite's validator on the written findings: (exit code, its JSON answer)."""
        done = run(VALIDATE_FINDINGS, self.findings_path, "--manuscript", self.manuscript, "--json")
        return done.returncode, json.loads(done.stdout)

    def validate_receipt(self, plan_id, *gates):
        """The suite's validator on one written receipt, held to its own target, revision and role."""
        receipt = self.receipt(plan_id)
        done = run(VALIDATE_RECEIPT, self.receipts / (plan_id + ".receipt.json"), "--json", "--role", "panel_reader",
                   "--target", receipt["target"], "--input-revision", receipt["input_revision"], *gates)
        return done.returncode, json.loads(done.stdout)

    def written(self):
        review = self.dir / "review"
        return sorted(p.relative_to(self.dir).as_posix() for p in review.rglob("*") if p.is_file()) if review.exists() else []


class EndToEndTests(ReaderCase):
    def test_section_ends_through_dispatch_to_records_the_suite_validators_accept(self):
        self.endpoint.model = "gemini-fixture-1"
        self.endpoint.answers = {
            "B0002": {"cannot_place": [{"anchor": {"block_id": "B0002", "quote": "hub-side check"}, "note": "Which hub is meant?"}]},
            "B0005": {"issues": [issue(1, "B0004", "RTB"), issue(2, "B0005", "the monitor", "ambiguous_reference", "minor", "medium")]},
            "B0007": {"issues": [issue(1, "B0007", "direct sessions", "retrieval_burden", "critical", "low")]},
        }
        self.plan("--section-ends")
        self.assertEqual(self.dispatch(), {"S01": "ok", "S02": "ok", "S03": "ok"})
        summary = self.collect()

        code, answer = self.validate_findings()
        self.assertEqual(code, 0, answer)
        self.assertEqual(answer["schema_errors"], [])
        self.assertEqual(answer["quarantined_unanchored"], [])
        self.assertEqual([f["anchor_status"] for f in answer["valid_anchored"]], ["exact", "exact", "exact"])
        self.assertIn("3 draft finding(s)", summary)
        self.assertIn("3 exact, 0 normalized, 0 quarantined anchor(s).", summary)

        findings = {f["id"]: f for f in self.findings()}
        self.assertEqual(sorted(findings), ["FR-S02-1", "FR-S02-2", "FR-S03-1"])
        self.assertEqual(findings["FR-S02-1"], {
            "id": "FR-S02-1", "severity": "MAJOR", "responsible_layer": "discourse", "category": "EXPR-E7",
            "exact_quote": "RTB", "location": "B0004, line 7", "basis_id": "first-reading:S02:" + self.checkpoint("S02"),
            "reader_consequence": "The reader cannot tell what is measured.", "uncertainty": "low",
            "protected_meaning": "", "rka_refs": [],
            "repair_options": ["Unassessed: a first-reading reader proposes no repair. "
                               "The coordinator adds the smallest repair, or records No change."],
            "persona": "first-reading reader, prefix to B0005", "document_revision": self.index["snapshot_id"],
            "researcher_question": "What does this refer to?"})
        self.assertEqual(json.loads(self.leads_path.read_text()), [{
            "plan_id": "S01", "checkpoint_id": self.checkpoint("S01"),
            "anchor": {"block_id": "B0002", "quote": "hub-side check"}, "exact_quote": "hub-side check",
            "location": "B0002, line 3", "note": "Which hub is meant?"}])

        self.assertEqual(self.receipt("S01"), {
            "schema_version": 1, "target": "relay.md: prefix through B0002", "input_revision": self.index["snapshot_id"],
            "role": "panel_reader", "maker_tool": "claude_code", "maker_model": "claude-fixture-1", "maker_family": "claude",
            "requested_tool": "http_chat_completions", "requested_model": "fake-llm",
            "actual_tool": "http_chat_completions", "actual_model": "gemini-fixture-1", "reviewer_family": "gemini",
            "first_pass": "isolated", "run_status": "completed",
            "evidence_checked": [{
                "kind": "document_read",
                "locator": "snapshot %s, characters 0-%d" % (self.index["snapshot_id"], self.blocks["B0002"]["end_offset"]),
                "result": "Reader's understanding: \"The text so far describes work read through B0002.\" Questions raised: 0."}],
            "verdict": "supported", "finding_ids": []})
        asked = self.receipt("S02")
        self.assertEqual((asked["verdict"], asked["finding_ids"]), ("bounded", ["FR-S02-1", "FR-S02-2"]))
        self.assertEqual(asked["scope_limit"], "The reader followed the prefix except where it raised FR-S02-1, FR-S02-2.")
        for plan_id in ("S01", "S02", "S03"):
            code, answer = self.validate_receipt(plan_id)
            self.assertEqual((code, answer["accepted"], answer["errors"], answer["gate_errors"]), (0, True, [], []), answer)
            self.assertEqual(answer["route"], "model_differs_from_request")
            self.assertTrue(answer["independent_check"], "a gemini reader of a claude-made text, recorded as such")
        code, answer = self.validate_receipt("S01", "--require-independent", "--require-supported")
        self.assertEqual(code, 0, answer)
        code, answer = self.validate_receipt("S02", "--require-supported")
        self.assertEqual((code, answer["gate_errors"]), (1, ["target lacks an unqualified supported verdict"]))

    def test_the_other_two_schedules_give_plans_the_dispatcher_accepts(self):
        self.plan("--after-words", self.words_through("B0002"))
        self.assertEqual(self.dispatch(), {"W01": "ok"})
        self.collect()
        self.assertEqual(self.receipt("W01")["target"], "relay.md: prefix through B0002")
        self.events = self.dir / "events-blocks"
        (self.dir / "plan.json").unlink()
        self.plan("--through-block", "B0004", "B0007")
        self.assertEqual(self.dispatch(), {"B01": "ok", "B02": "ok"})

    def test_a_reader_never_receives_text_after_its_checkpoint(self):
        self.plan("--through-block", "B0004")
        self.dispatch()
        prompt = (self.events / "B01.prompt.txt").read_text(encoding="utf-8")
        self.assertIn("calibrated limit for that lock model", prompt)
        self.assertNotIn("firmware release", prompt)
        self.assertNotIn("Evaluation", prompt)


class QuoteWideningTests(ReaderCase):
    def test_a_quote_that_occurs_three_times_becomes_a_span_that_occurs_once_inside_its_block(self):
        self.assertEqual(MANUSCRIPT.count("the monitor"), 3)
        self.endpoint.answers = {"B0005": {
            "issues": [issue(1, "B0005", "the monitor"), issue(2, "B0005", "after each firmware release")],
            "cannot_place": [{"anchor": {"block_id": "B0005", "quote": "the monitor"}, "note": "Is this the hub?"}]}}
        self.plan("--through-block", "B0005")
        self.dispatch()
        self.collect()
        widened, unique = self.findings()
        self.assertEqual(widened["exact_quote"], "and the monitor")
        self.assertEqual(MANUSCRIPT.count(widened["exact_quote"]), 1)
        self.assertIn(widened["exact_quote"], self.blocks["B0005"]["text"])
        self.assertEqual(widened["location"], 'B0005, line 9; reader quoted: "the monitor"')
        self.assertEqual((unique["exact_quote"], unique["location"]), ("after each firmware release", "B0005, line 9"))
        lead = json.loads(self.leads_path.read_text())[0]
        self.assertEqual((lead["anchor"]["quote"], lead["exact_quote"]), ("the monitor", "and the monitor"))
        code, answer = self.validate_findings()
        self.assertEqual((code, len(answer["valid_anchored"]), answer["quarantined_unanchored"]), (0, 2, []))


class RepeatedBlockTests(ReaderCase):
    text = "The hub times each frame.\n\nRelay sessions are slow.\n\nThe hub times each frame.\n"

    def test_a_quote_whose_whole_block_occurs_twice_is_written_and_reported_as_quarantined(self):
        self.endpoint.answers = {"B0003": {"issues": [issue(1, "B0001", "each frame"), issue(2, "B0002", "slow")]}}
        self.plan("--through-block", "B0003")
        self.dispatch()
        summary = self.collect()
        self.assertIn("1 exact, 0 normalized, 1 quarantined anchor(s).", summary)
        self.assertIn("quarantined FR-B01-1: verify manually: The hub times each frame.", summary)
        code, answer = self.validate_findings()
        self.assertEqual((code, answer["schema_errors"]), (1, []))
        self.assertEqual([f["id"] for f in answer["quarantined_unanchored"]], ["FR-B01-1"])
        self.assertEqual([f["id"] for f in answer["valid_anchored"]], ["FR-B01-2"])


class WidenQuoteTests(unittest.TestCase):
    def widen(self, block, quote, manuscript=None):
        return fr.widen_quote(block, quote, (manuscript or block).count)

    def test_the_span_grows_by_whole_words_left_then_right_until_it_names_one_place(self):
        self.assertEqual(self.widen("a b a b c a b", "c"), "c")
        self.assertEqual(self.widen("x a b y a b", "a b"), "x a b")
        self.assertEqual(self.widen("a b y a b", "a b"), "a b y")
        self.assertEqual(self.widen("a b a b c a b", "a b"), "a b a")
        self.assertEqual(self.widen("p q r q s q", "q"), "p q")
        self.assertEqual(self.widen("p q q q s", "q"), "p q")

    def test_a_quote_inside_a_word_is_completed_to_the_word_first(self):
        self.assertEqual(self.widen("the relay, a relayed frame", "rela"), "relay,")

    def test_a_span_that_no_widening_makes_unique_stops_at_the_whole_block(self):
        self.assertEqual(self.widen("one two", "one", "one two. one two"), "one two")


class ReaderValueTests(ReaderCase):
    def test_every_reader_category_severity_and_confidence_maps_to_its_suite_value(self):
        expected = {
            ("unavailable_prerequisite", "critical", "high"): ("EXPR-E7", "discourse", "MAJOR", "low"),
            ("retrieval_burden", "major", "medium"): ("EXPR-E7", "discourse", "MAJOR", "medium"),
            ("missing_relation", "minor", "low"): ("OTHER", "discourse", "MINOR", "high"),
            ("ambiguous_reference", "optional", "high"): ("EXPR-E4", "expression", "MINOR", "low"),
            ("scope_ambiguity", "critical", "medium"): ("OTHER", "expression", "MAJOR", "medium"),
            ("other", "optional", "low"): ("OTHER", "expression", "MINOR", "high"),
        }
        self.endpoint.answers = {"B0002": {"issues": [issue(n, "B0002", "relay attacker", *values)
                                                       for n, values in enumerate(expected, 1)]}}
        self.plan("--through-block", "B0002")
        self.dispatch()
        self.collect()
        got = [(f["category"], f["responsible_layer"], f["severity"], f["uncertainty"]) for f in self.findings()]
        self.assertEqual(got, list(expected.values()))
        self.assertEqual(self.validate_findings()[0], 0)

    def test_the_tables_cover_every_value_a_reader_may_return_and_never_give_critical(self):
        self.assertEqual(set(fr.READER_CATEGORY), fr.rp.OBSERVATION_CATEGORIES)
        self.assertEqual(set(fr.SEVERITY), fr.rp.SEVERITIES)
        self.assertEqual(set(fr.UNCERTAINTY), fr.rp.CONFIDENCES)
        self.assertEqual(set(fr.SEVERITY.values()), {"MAJOR", "MINOR"})


class UnassessedTests(ReaderCase):
    def test_a_reader_that_answers_garbage_gives_a_not_assessed_receipt_and_no_finding(self):
        self.endpoint.answers = {"B0005": {"issues": [issue(1, "B0004", "RTB")]}, "B0007": "I could not read this."}
        self.plan("--section-ends")
        self.assertEqual(self.dispatch(code=1), {"S01": "ok", "S02": "ok", "S03": "failed"})
        self.assertEqual(self.endpoint.requests.count("B0007"), 3)
        self.collect()
        self.assertEqual([f["id"] for f in self.findings()], ["FR-S02-1"])
        failed = self.receipt("S03")
        self.assertEqual(
            {k: failed[k] for k in ("run_status", "verdict", "evidence_checked", "finding_ids", "actual_tool",
                                    "actual_model", "first_pass", "target")},
            {"run_status": "failed", "verdict": "not_assessed", "evidence_checked": [], "finding_ids": [],
             "actual_tool": "http_chat_completions", "actual_model": "stub-reader-1", "first_pass": "isolated",
             "target": "relay.md: prefix through B0007"})
        self.assertIn("two corrections were requested", failed["reason"])
        self.assertIn("prefix-batch --only", failed["next_action"])
        for plan_id in ("S01", "S02", "S03"):
            code, answer = self.validate_receipt(plan_id)
            self.assertEqual((code, answer["errors"]), (0, []), answer)
        self.assertEqual(self.validate_receipt("S03", "--require-independent")[0], 1)

    def test_a_checkpoint_left_out_with_only_gives_a_skipped_receipt_with_no_reviewer(self):
        self.plan("--section-ends")
        self.assertEqual(self.dispatch("--only", "S01"), {"S01": "ok", "S02": "not_run", "S03": "not_run"})
        self.collect()
        skipped = self.receipt("S02")
        self.assertEqual(
            {k: skipped[k] for k in ("run_status", "verdict", "requested_tool", "requested_model", "actual_tool",
                                     "actual_model", "reviewer_family", "first_pass", "evidence_checked", "target")},
            {"run_status": "skipped", "verdict": "not_assessed", "requested_tool": "http_chat_completions",
             "requested_model": None, "actual_tool": None, "actual_model": None, "reviewer_family": "unknown",
             "first_pass": "unknown", "evidence_checked": [], "target": "relay.md: prefix checkpoint S02"})
        for plan_id in ("S01", "S02", "S03"):
            self.assertEqual(self.validate_receipt(plan_id)[0], 0)


class UndisclosedModelTests(ReaderCase):
    def test_an_endpoint_that_does_not_name_its_model_is_recorded_as_unknown_not_as_the_request(self):
        self.endpoint.model = None
        self.plan("--through-block", "B0002")
        self.dispatch()
        self.collect()
        receipt = self.receipt("B01")
        self.assertEqual((receipt["requested_model"], receipt["actual_model"], receipt["reviewer_family"]),
                         ("fake-llm", "unknown", "unknown"))
        code, answer = self.validate_receipt("B01")
        self.assertEqual((code, answer["route"], answer["independent_check"]), (0, "model_unobserved", False))


class ReviewerIdentityTests(unittest.TestCase):
    """The provenance shapes are the ones the pinned dispatch_reader.py writes for each runtime."""

    def test_claude_names_the_request_in_its_command_and_the_models_used_in_model_usage(self):
        claude = {"runtime": "claude", "command": ["claude", "-p", "--system-prompt", "x", "--model", "opus"],
                  "model_usage": ["claude-fixture-2"]}
        self.assertEqual(fr.reviewer_identity(claude), ("claude_code", "opus", "claude-fixture-2"))
        self.assertEqual(fr.reviewer_identity(dict(claude, model_usage=["claude-fixture-2", "opus"])),
                         ("claude_code", "opus", "opus"))
        self.assertEqual(fr.reviewer_identity(dict(claude, model_usage=["claude-fixture-2", "claude-fixture-3"])),
                         ("claude_code", "opus", "unknown"))
        self.assertEqual(fr.reviewer_identity({"runtime": "claude", "command": ["claude", "-p"], "model_usage": []}),
                         ("claude_code", None, "unknown"))

    def test_codex_records_only_the_request_so_the_actual_model_is_unknown(self):
        self.assertEqual(fr.reviewer_identity({"runtime": "codex", "model": "gpt-fixture-1"}), ("codex", "gpt-fixture-1", "unknown"))
        self.assertEqual(fr.reviewer_identity({"runtime": "codex", "model": None}), ("codex", None, "unknown"))

    def test_http_names_the_request_as_model_and_the_answer_as_response_model(self):
        self.assertEqual(fr.reviewer_identity({"runtime": "http", "model": "a", "response_model": "b"}),
                         ("http_chat_completions", "a", "b"))
        self.assertEqual(fr.reviewer_identity({"runtime": "http", "model": "a", "response_model": None}),
                         ("http_chat_completions", "a", "unknown"))


class CollectRefusalTests(ReaderCase):
    def setUp(self):
        super().setUp()
        self.endpoint.answers = {"B0002": {"issues": [issue(1, "B0002", "relay attacker")]}}
        self.plan("--through-block", "B0002")
        self.dispatch()

    def test_existing_outputs_are_kept(self):
        self.collect()
        before = {name: (self.dir / name).read_bytes() for name in self.written()}
        self.assertEqual(sorted(before), ["review/findings.cannot-place.json", "review/findings.json", "review/receipts/B01.receipt.json"])
        self.assertIn("Output already exists", self.collect(code=2))
        self.assertEqual({name: (self.dir / name).read_bytes() for name in self.written()}, before)
        self.findings_path.unlink()
        self.assertIn("B01.receipt.json", self.collect(code=2))
        self.assertFalse(self.findings_path.exists())

    def test_a_manuscript_edited_after_indexing_is_refused(self):
        self.manuscript.write_text(MANUSCRIPT.replace("3,000", "4,000"), encoding="utf-8")
        self.assertIn("is not the text of --index", self.collect(code=2))
        self.assertEqual(self.written(), [])

    def test_records_the_receipt_validator_rejects_are_not_written(self):
        message = self.collect("--maker-tool", "codex", "--maker-model", "gpt-fixture-1", "--maker-family", "claude", code=2)
        self.assertIn("Nothing was written", message)
        self.assertIn("maker_family conflicts with maker_model", message)
        self.assertEqual(self.written(), [])


class LatexEndToEndTests(ReaderCase):
    text, filename = LATEX, "guard.tex"

    def test_a_latex_source_goes_through_with_through_block(self):
        last = self.index["blocks"][-1]["block_id"]
        self.endpoint.answers = {last: {"issues": [issue(1, last, "DPR"), issue(2, last, "The guard")]}}
        self.plan("--through-block", last)
        self.dispatch()
        self.collect()
        code, answer = self.validate_findings()
        self.assertEqual((code, answer["schema_errors"], answer["quarantined_unanchored"]), (0, [], []), answer)
        self.assertEqual([f["exact_quote"] for f in self.findings()], ["DPR", "The guard compares"])
        self.assertEqual(self.validate_receipt("B01")[0], 0)


def contract(name, status="approved", version=1, **fields):
    """A Paragraph Contract record in the shape of the Authoring IR guide's example. Invented text."""
    body = {"entry_knowledge": "Reader knows what %s builds on." % name,
            "reader_question": "What does %s settle?" % name,
            "takeaway": "The point of %s." % name,
            "obligations": ["state the limit"],
            "hand_off": "Reader can now use %s." % name}
    body.update(fields)
    return {"id": name, "version": version, "status": status, "approved_in": "B-006" if status == "approved" else None,
            "section": "Design", "contract": body, "sentence_intents": []}


# intro-p1 is B0002, design-p1 is B0004 (after the heading B0003), design-p2 is B0005, eval-p1 is B0007.
CONTRACTS = [contract("intro-p1"), contract("design-p1", version=2), contract("design-p2"),
             contract("eval-p1", status="proposed"), contract("limits-p1")]
BLOCK_MAP = {"intro-p1": "B0002", "design-p1": "B0004", "design-p2": "B0005", "eval-p1": "B0007"}


class ContractCase(ReaderCase):
    """A reader case with Paragraph Contracts as a directory and as a bundle, and the coordinator's map."""

    def setUp(self):
        super().setUp()
        self.contracts = self.dir / "authoring-ir/contracts"
        self.contracts.mkdir(parents=True)
        for record, suffix in zip(CONTRACTS, (".yaml", ".json", ".yml", ".yaml", ".yaml")):
            (self.contracts / (record["id"] + suffix)).write_text(json.dumps(record), encoding="utf-8")
        (self.contracts / "README.md").write_text("Notes, not a record.\n", encoding="utf-8")
        self.bundle = self.dir / "authoring-ir/bundle.json"
        self.bundle.write_text(json.dumps({"contracts": CONTRACTS, "evidence_uses": [], "terms": [], "approvals": []}))
        self.map = self.write_map(BLOCK_MAP)
        self.sheet_path = self.dir / "review/findings.contract-sheet.json"

    def write_map(self, mapping, name="map.json"):
        (self.dir / name).write_text(json.dumps(mapping), encoding="utf-8")
        return self.dir / name

    def contract_plan(self, *options, contracts=None, mapping=None, out="plan.json", code=0):
        done = run(FIRST_READING, "plan", "--index", self.index_path, "--out", self.dir / out,
                   "--contracts", contracts or self.contracts, "--map", mapping or self.map, *options)
        self.assertEqual(done.returncode, code, done.stdout + done.stderr)
        if code:
            self.assertFalse((self.dir / out).exists())
            return done.stderr
        return json.loads((self.dir / out).read_text(encoding="utf-8")), done.stdout

    def collect_sheet(self, code=0, contracts=None):
        return self.collect(*MAKER, "--plan", self.dir / "plan.json", "--contracts", contracts or self.contracts, code=code)

    def sheet(self):
        return {row["contract_id"]: row for row in json.loads(self.sheet_path.read_text(encoding="utf-8"))}


class ContractPlanTests(ContractCase):
    def test_each_contract_stops_a_reader_before_its_paragraph_and_at_its_end(self):
        entries, report = self.contract_plan()
        self.assertEqual([(e["id"], e["anchor"]["block_id"], e["contract"]) for e in entries], [
            ("intro-p1-in", "B0001", [{"id": "intro-p1", "version": 1, "at": "entry"}]),
            ("intro-p1-out", "B0002", [{"id": "intro-p1", "version": 1, "at": "exit"}]),
            ("design-p1-in", "B0003", [{"id": "design-p1", "version": 2, "at": "entry"}]),
            ("design-p1-out", "B0004", [{"id": "design-p1", "version": 2, "at": "exit"},
                                        {"id": "design-p2", "version": 1, "at": "entry"}]),
            ("design-p2-out", "B0005", [{"id": "design-p2", "version": 1, "at": "exit"}]),
        ])
        for entry in entries:
            self.assertEqual(sorted(entry), ["anchor", "contract", "id", "mode", "reason", "words_seen"])
            block = self.blocks[entry["anchor"]["block_id"]]
            self.assertTrue(block["text"].endswith(entry["anchor"]["quote"]))
            self.assertEqual(entry["words_seen"], self.words_through(block["block_id"]))
        self.assertEqual(entries[3]["reason"], "end of the paragraph of contract design-p1 v2; "
                                               "before the paragraph of contract design-p2 v1")
        lines = report.splitlines()
        self.assertIn("used     design-p1 v2  B0004  entry design-p1-in  exit design-p1-out", lines)
        self.assertIn("used     design-p2 v1  B0005  entry design-p1-out  exit design-p2-out", lines)
        self.assertIn("skipped  eval-p1  status proposed", lines)
        self.assertIn("skipped  limits-p1  no entry in the map", lines)
        self.assertIn("5 checkpoint(s)", report)

    def test_a_bundle_gives_the_plan_its_contracts_directory_gives(self):
        from_directory, _ = self.contract_plan()
        from_bundle, _ = self.contract_plan(contracts=self.bundle, out="bundle-plan.json")
        self.assertEqual(from_bundle, from_directory)

    def test_a_paragraph_in_the_first_block_has_no_entry_checkpoint_and_the_report_says_so(self):
        entries, report = self.contract_plan(mapping=self.write_map({"intro-p1": "B0001"}, "first.json"))
        self.assertEqual([(e["id"], e["anchor"]["block_id"]) for e in entries], [("intro-p1-out", "B0001")])
        self.assertIn("entry none (the paragraph is the first block)", report)

    def test_an_unapproved_contract_is_used_only_with_the_flag(self):
        entries, report = self.contract_plan("--include-unapproved")
        self.assertEqual([e["id"] for e in entries][-2:], ["eval-p1-in", "eval-p1-out"])
        self.assertEqual([(e["anchor"]["block_id"]) for e in entries][-2:], ["B0006", "B0007"])
        self.assertNotIn("status proposed", report)
        self.assertIn("skipped  limits-p1  no entry in the map", report)

    def test_refusals_name_the_cause_and_write_nothing(self):
        (self.dir / "prose").mkdir()
        (self.dir / "prose/eval-p9.yaml").write_text("id: eval-p9\nversion: 1\nstatus: approved\n", encoding="utf-8")
        (self.dir / "odd").mkdir()
        (self.dir / "odd/odd.json").write_text(json.dumps(contract("eval p1/a")), encoding="utf-8")
        (self.dir / "flat.json").write_text(json.dumps({"contracts": {"intro-p1": CONTRACTS[0]}}), encoding="utf-8")
        cases = [
            ("--map names ghost-p1, which --contracts does not hold", {"mapping": self.write_map({"ghost-p1": "B0002"}, "m1.json")}),
            ("B0099 (for intro-p1) is not a block of the index", {"mapping": self.write_map({"intro-p1": "B0099"}, "m2.json")}),
            ("gives B0004 to two contracts (design-p1 and design-p2)",
             {"mapping": self.write_map({"design-p1": "B0004", "design-p2": "B0004"}, "m3.json")}),
            ("No contract is both approved and in the map", {"mapping": self.write_map({"eval-p1": "B0007"}, "m4.json")}),
            ("eval-p9.yaml is not JSON. Machine-read records are JSON", {"contracts": self.dir / "prose"}),
            ("Contract id 'eval p1/a' cannot label a reader's files",
             {"contracts": self.dir / "odd", "mapping": self.write_map({"eval p1/a": "B0002"}, "m5.json")}),
            ('a bundle is one JSON object whose "contracts" is a list', {"contracts": self.dir / "flat.json"}),
        ]
        for message, options in cases:
            self.assertIn(message, self.contract_plan(out="refused.json", code=2, **options))
        self.assertIn("eval-p9.yaml", self.contract_plan(out="refused.json", code=2, contracts=self.dir / "prose"))
        done = run(FIRST_READING, "plan", "--index", self.index_path, "--out", self.dir / "refused.json", "--contracts", self.contracts)
        self.assertEqual(done.returncode, 2)
        self.assertIn("--contracts and --map are given together", done.stderr)
        self.assertIn("not allowed with argument", self.plan("--section-ends", "--contracts", self.contracts, "--map", self.map,
                                                             out="refused.json", code=2))
        self.assertFalse((self.dir / "refused.json").exists())

    def test_the_plan_id_rule_is_the_dispatchers(self):
        import dispatch_reader
        self.assertEqual(fr.PLAN_ID.pattern, dispatch_reader.FILE_LABEL.pattern)


class ContractSheetTests(ContractCase):
    def run_readers(self):
        self.endpoint.model = "gemini-fixture-1"
        self.endpoint.answers = {
            "B0003": {"cannot_place": [{"anchor": {"block_id": "B0002", "quote": "hub-side check"}, "note": "Which hub?"}]},
            "B0004": {"issues": [issue(1, "B0004", "RTB"), issue(2, "B0002", "relay attacker", "other", "minor")]},
            "B0005": {"issues": [issue(1, "B0005", "after each firmware release")]},
        }
        entries, _ = self.contract_plan()
        ids = [e["id"] for e in entries]
        self.assertEqual(self.dispatch(), {plan_id: "ok" for plan_id in ids})
        return ids

    def test_the_sheet_lays_each_contract_beside_the_readers_state_and_fills_no_verdict(self):
        ids = self.run_readers()
        self.assertEqual(sorted(self.endpoint.requests), ["B0001", "B0002", "B0003", "B0004", "B0005"])
        summary = self.collect_sheet()
        self.assertIn("3 contract row(s)", summary)
        self.assertIn("every comparison is unassessed", summary)

        sheet = self.sheet()
        self.assertEqual(list(sheet), ["intro-p1", "design-p1", "design-p2"])
        unassessed = {"entry_knowledge_held": "unassessed", "takeaway_reached": "unassessed", "note": ""}
        self.assertEqual(sheet["design-p1"], {
            "contract_id": "design-p1", "version": 2, "block_id": "B0004",
            "entry_knowledge": "Reader knows what design-p1 builds on.", "reader_question": "What does design-p1 settle?",
            "takeaway": "The point of design-p1.", "hand_off": "Reader can now use design-p1.",
            "at_entry": {"plan_id": "design-p1-in", "understanding": "The text so far describes work read through B0003.",
                         "cannot_place": [{"anchor": {"block_id": "B0002", "quote": "hub-side check"}, "note": "Which hub?"}],
                         "finding_ids": []},
            "at_entry_reason": None,
            "at_exit": {"plan_id": "design-p1-out", "understanding": "The text so far describes work read through B0004.",
                        "cannot_place": [], "finding_ids": ["FR-design-p1-out-1", "FR-design-p1-out-2"]},
            "at_exit_reason": None,
            "comparison": unassessed})
        self.assertEqual(sheet["design-p2"]["at_entry"], sheet["design-p1"]["at_exit"])
        self.assertEqual(sheet["design-p2"]["at_exit"]["finding_ids"], ["FR-design-p2-out-1"])
        self.assertEqual({row["block_id"] for row in sheet.values()}, {"B0002", "B0004", "B0005"})
        for row in sheet.values():
            self.assertEqual(row["comparison"], unassessed)
            for key in ("at_entry", "at_exit"):
                self.assertIsNotNone(row[key])

        self.assertEqual({f["id"]: f["basis_id"] for f in self.findings()}, {
            "FR-design-p1-out-1": "contract:design-p1@v2:exit",
            "FR-design-p1-out-2": "contract:design-p1@v2:exit",
            "FR-design-p2-out-1": "contract:design-p2@v1:exit"})
        code, answer = self.validate_findings()
        self.assertEqual((code, answer["schema_errors"], answer["quarantined_unanchored"]), (0, [], []), answer)
        self.assertEqual(len(answer["valid_anchored"]), 3)
        for plan_id in ids:
            code, answer = self.validate_receipt(plan_id)
            self.assertEqual((code, answer["accepted"], answer["errors"], answer["gate_errors"]), (0, True, [], []), answer)
        self.assertEqual(self.written(), sorted(
            ["review/findings.json", "review/findings.cannot-place.json", "review/findings.contract-sheet.json"]
            + ["review/receipts/%s.receipt.json" % plan_id for plan_id in ids]))

    def test_no_reader_is_sent_a_word_of_a_contract(self):
        self.run_readers()
        prompts = [p.read_text(encoding="utf-8") for p in self.events.glob("*.prompt.txt")]
        self.assertEqual(len(prompts), 5)
        for prompt in prompts:
            for word in ("builds on", "settle", "The point of", "can now use", "design-p1", "intro-p1", "contract"):
                self.assertNotIn(word, prompt)

    def test_a_bundle_gives_the_same_sheet(self):
        self.run_readers()
        self.collect_sheet(contracts=self.bundle)
        self.assertEqual(self.sheet()["design-p1"]["takeaway"], "The point of design-p1.")
        self.assertEqual(len(self.sheet()), 3)

    def test_a_reader_that_failed_at_an_entry_leaves_at_entry_null_with_the_reason(self):
        self.endpoint.answers = {"B0003": "I could not read this."}
        self.contract_plan()
        statuses = self.dispatch(code=1)
        self.assertEqual(statuses["design-p1-in"], "failed")
        self.collect_sheet()
        row = self.sheet()["design-p1"]
        self.assertIsNone(row["at_entry"])
        self.assertIn("The reader at design-p1-in gave no accepted answer (failed)", row["at_entry_reason"])
        self.assertIn("two corrections were requested", row["at_entry_reason"])
        self.assertEqual(row["at_exit"]["plan_id"], "design-p1-out")
        self.assertIsNone(row["at_exit_reason"])
        self.assertEqual(self.receipt("design-p1-in")["verdict"], "not_assessed")
        self.assertEqual(self.validate_receipt("design-p1-in")[0], 0)

    def test_a_first_block_paragraph_has_at_entry_null_because_no_reader_stops_before_it(self):
        self.contract_plan(mapping=self.write_map({"intro-p1": "B0001"}, "first.json"))
        self.dispatch()
        self.collect_sheet()
        row = self.sheet()["intro-p1"]
        self.assertEqual((row["at_entry"], row["at_entry_reason"]),
                         (None, "The paragraph is the first block of the text, so no reader stops before it."))
        self.assertEqual(row["at_exit"]["plan_id"], "intro-p1-out")

    def test_collect_refuses_a_plan_that_was_not_the_one_dispatched_and_half_of_the_two_options(self):
        self.run_readers()
        other = self.dir / "other-plan.json"
        other.write_text(json.dumps(json.loads((self.dir / "plan.json").read_text())[1:]), encoding="utf-8")
        message = self.collect(*MAKER, "--plan", other, "--contracts", self.contracts, code=2)
        self.assertIn("do not name the same plan ids", message)
        self.assertIn("only in prefix-batch.json: intro-p1-in", message)
        self.assertIn("--plan and --contracts are given together", self.collect(*MAKER, "--plan", other, code=2))
        newer = self.dir / "newer"
        newer.mkdir()
        for record in CONTRACTS:
            (newer / (record["id"] + ".json")).write_text(json.dumps(dict(record, version=record["version"] + 1)))
        self.assertIn("tests contract intro-p1 v1, which --contracts does not hold at that version",
                      self.collect_sheet(code=2, contracts=newer))
        self.assertEqual(self.written(), [])

    def test_a_plan_of_another_schedule_is_not_a_contract_plan(self):
        self.plan("--through-block", "B0002")
        self.dispatch()
        self.assertIn("it is not a plan written with --contracts", self.collect_sheet(code=2))
        self.assertEqual(self.written(), [])

    def test_without_the_two_options_collect_writes_what_it_wrote_before(self):
        ids = self.run_readers()
        self.collect()
        self.assertFalse(self.sheet_path.exists())
        self.assertEqual(self.written(), sorted(
            ["review/findings.json", "review/findings.cannot-place.json"]
            + ["review/receipts/%s.receipt.json" % plan_id for plan_id in ids]))
        plain = {name: (self.dir / name).read_bytes() for name in self.written()}
        self.assertEqual({f["id"]: f["basis_id"] for f in self.findings()}, {
            "FR-design-p1-out-1": "first-reading:design-p1-out:" + self.checkpoint("design-p1-out"),
            "FR-design-p1-out-2": "first-reading:design-p1-out:" + self.checkpoint("design-p1-out"),
            "FR-design-p2-out-1": "first-reading:design-p2-out:" + self.checkpoint("design-p2-out")})

        self.findings_path = self.dir / "review2/findings.json"
        self.receipts = self.dir / "review2/receipts"
        self.collect_sheet()
        for name, before in plain.items():
            after = (self.dir / name.replace("review/", "review2/")).read_bytes()
            if name == "review/findings.json":
                strip = lambda raw: [dict(f, basis_id=None) for f in json.loads(raw)]  # noqa: E731
                self.assertEqual(strip(after), strip(before))
            else:
                self.assertEqual(after, before, name)


if __name__ == "__main__":
    unittest.main()
