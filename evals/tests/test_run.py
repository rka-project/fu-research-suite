"""The harness: scoring on invented answers, and both commands end to end against a local stub endpoint.

No model is called. The reader and the page checker are played by a chat-completions endpoint in a
thread, as in the suite's own tests. The layout run needs the real pdflatex and pdftoppm and is
skipped without them.
"""
import http.server
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest

sys.dont_write_bytecode = True
REPO = Path(__file__).resolve().parents[2]
RUN = REPO / "evals/run.py"
PLUGIN = REPO / "fu-research-suite"
sys.path.insert(0, str(REPO / "evals"))
import run as harness  # noqa: E402

HAS_LAYOUT_TOOLS = shutil.which("pdflatex") is not None and shutil.which("pdftoppm") is not None


class Endpoint:
    """A chat-completions endpoint whose `answer(body)` returns the text of the assistant's message."""

    def __init__(self, answer):
        self.calls = 0
        self.lock = threading.Lock()
        endpoint = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", "0"))))
                with endpoint.lock:
                    endpoint.calls += 1
                    number = endpoint.calls
                envelope = {"id": "chatcmpl-%04d" % number, "object": "chat.completion", "model": "stub-model-1",
                            "choices": [{"index": 0, "message": {"role": "assistant", "content": answer(body)},
                                         "finish_reason": "stop"}],
                            "usage": {"prompt_tokens": 200, "completion_tokens": 50, "total_tokens": 250}}
                payload = json.dumps(envelope).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)

            def log_message(self, *args):
                pass

        self.httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=self.httpd.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True).start()

    @property
    def base_url(self):
        return "http://127.0.0.1:%d/v1" % self.httpd.server_address[1]

    def close(self):
        self.httpd.shutdown()
        self.httpd.server_close()


def reader_answer(raise_at):
    """A prefix reader that raises `raise_at[quote]` at the checkpoint whose last block holds the quote, and nothing else."""
    def answer(body):
        packet = json.loads(body["messages"][1]["content"].rsplit("\n\n", 1)[1])
        last = packet["blocks"][-1]
        observation = {key: packet[key] for key in ("snapshot_id", "checkpoint_id", "prefix_sha256", "packet_sha256")}
        observation.update({"understanding": "The text so far was read through block %s." % last["block_id"],
                            "issues": [], "cannot_place": []})
        for quote, kind in raise_at.items():
            if quote not in last["text"]:
                continue
            anchor = {"block_id": last["block_id"], "quote": quote}
            if kind == "cannot_place":
                observation["cannot_place"].append({"anchor": anchor, "note": "What is a %s? Nothing so far says." % quote})
            else:
                observation["issues"].append({
                    "id": "R%d" % (len(observation["issues"]) + 1), "category": "unavailable_prerequisite", "anchor": anchor,
                    "reader_question": "What is %s?" % quote, "consequence": "The reader cannot follow the sentence.",
                    "severity": "major", "confidence": "high"})
        return json.dumps(observation)
    return answer


def checker_answer(body):
    """A page checker that reports small text in Figure 2 on whatever page it is shown."""
    packet = json.loads(body["messages"][1]["content"][0]["text"].split("\n\n")[-1])
    page = packet["pages"][0]
    return json.dumps({"pages": packet["pages"], "saw": "The page is page %d of a two-column paper." % page,
                       "observations": [{"kind": "text_too_small", "page": page, "where": "the axis labels of Figure 2",
                                         "what": "The tick labels are far smaller than the caption.",
                                         "reader_consequence": "The values cannot be read off the plot.",
                                         "severity": "major", "confidence": "high"}]})


def observation(name, page, kind, where, what="The labels cannot be told apart."):
    return {"id": name, "page": page, "kind": kind, "where": where, "what": what,
            "reader_consequence": "The reader cannot read the values.", "severity": "major", "confidence": "high",
            "packet_id": "P%03d" % page, "pdf_sha256": "0" * 64, "image_sha256": "1" * 64}


LAYOUT_KEY = {
    "planted": [
        {"id": "L01", "kind": "text_too_small", "accept_kinds": ["text_too_small", "other"], "terms": ["figure 2", "frequency"], "page": 2},
        {"id": "L03", "kind": "overflow", "accept_kinds": ["overflow", "overlap", "other"], "terms": ["table 2"], "page": 4},
        {"id": "L05", "kind": "stranded_heading", "accept_kinds": ["stranded_heading", "other"], "terms": ["threat model"], "page": 2},
    ],
    "pages": 5, "clean_pages": [1, 3, 5],
    "controls": [{"id": "C1", "terms": ["figure 1"]}],
}


class LayoutScoreTests(unittest.TestCase):
    def score(self, *rows):
        return harness.score_layout(LAYOUT_KEY, list(rows))

    def test_an_observation_on_the_page_with_an_accepted_kind_and_a_term_finds_the_defect(self):
        score = self.score(observation("PG-2-1", 2, "text_too_small", "The axis of Figure 2, top right"),
                           observation("PG-4-1", 4, "overlap", "right column", "Table 2 runs into the plot beside it."))
        self.assertEqual((score["found"], score["missed"]), (["L01", "L03"], ["L05"]))
        self.assertEqual([defect["by"] for defect in score["defects"]], [["PG-2-1"], ["PG-4-1"], []])
        self.assertEqual((score["reported_on_clean_pages"], score["other_on_planted_pages"]), ([], []))

    def test_the_right_page_with_the_wrong_kind_is_a_miss_and_is_listed(self):
        score = self.score(observation("PG-2-1", 2, "overlap", "the axis labels of Figure 2"))
        self.assertEqual(score["found"], [])
        self.assertEqual([row["id"] for row in score["other_on_planted_pages"]], ["PG-2-1"])

    def test_the_right_kind_without_a_term_is_a_miss(self):
        score = self.score(observation("PG-2-1", 2, "text_too_small", "the plot in the right column"))
        self.assertEqual(score["missed"], ["L01", "L03", "L05"])
        self.assertEqual(len(score["other_on_planted_pages"]), 1)

    def test_the_right_kind_and_term_on_another_page_is_a_miss(self):
        score = self.score(observation("PG-4-1", 4, "text_too_small", "the axis labels of Figure 2"))
        self.assertNotIn("L01", score["found"])

    def test_observations_on_pages_without_a_planted_defect_are_listed_in_full(self):
        score = self.score(observation("PG-3-1", 3, "large_gap", "below Table 1"),
                           observation("PG-1-1", 1, "other", "Figure 1", "The arrows are thin."))
        self.assertEqual([row["id"] for row in score["reported_on_clean_pages"]], ["PG-3-1", "PG-1-1"])
        self.assertEqual(sorted(score["reported_on_clean_pages"][0]), sorted(harness.OBSERVATION_FIELDS))
        self.assertEqual(score["naming_a_control"], [{"control": "C1", "observation": "PG-1-1"}])


class SumTests(unittest.TestCase):
    def repeat(self, number, complete, found, clean):
        return {"repeat": number, "complete": complete, "found": found, "reported_on_clean_pages": clean,
                "calls": 5, "seconds": 2.5, "cost_usd": 0.01}

    def test_a_repeat_with_a_failed_call_is_listed_and_not_counted(self):
        summed = harness.sum_repeats([self.repeat(1, True, ["L01"], ["a", "b"]), self.repeat(2, False, ["L01", "L03"], ["c"]),
                                      self.repeat(3, True, ["L01", "L03"], [])], ["L01", "L03", "L05"], ("reported_on_clean_pages",))
        self.assertEqual((summed["repeats"], summed["complete_repeats"], summed["incomplete_repeats"]), (3, 2, [2]))
        self.assertEqual(summed["found_in_repeats"], {"L01": 2, "L03": 1, "L05": 0})
        self.assertEqual((summed["found"], summed["possible"], summed["reported_on_clean_pages"]), (3, 6, 2))
        self.assertEqual((summed["calls"], summed["seconds"], summed["cost_usd"]), (15, 7.5, 0.03))


# Invented text. B0003 holds the paragraph of contract "use-p1", B0004 that of "next-p1", B0002 that of "first-p1".
INDEX = {"blocks": [
    {"block_id": "B0001", "text": "# Title"},
    {"block_id": "B0002", "text": "The hub records each exchange. The hub keeps one limit per lock model."},
    {"block_id": "B0003", "text": "A session is flagged when the RTB is above the limit. The limit is set once."},
    {"block_id": "B0004", "text": "We replay 3,000 sessions and the monitor flags every relayed one."},
]}
MAPPING = {"first-p1": "B0002", "use-p1": "B0003", "next-p1": "B0004"}
PLAN = [
    {"id": "first-p1-in", "contract": [{"id": "first-p1", "version": 1, "at": "entry"}]},
    {"id": "first-p1-out", "contract": [{"id": "first-p1", "version": 1, "at": "exit"}, {"id": "use-p1", "version": 1, "at": "entry"}]},
    {"id": "use-p1-out", "contract": [{"id": "use-p1", "version": 1, "at": "exit"}, {"id": "next-p1", "version": 1, "at": "entry"}]},
    {"id": "next-p1-out", "contract": [{"id": "next-p1", "version": 1, "at": "exit"}]},
]
CONTRACT_KEY = {"planted": [{"id": "K01", "contract": "use-p1", "spans": ["the RTB"], "asks": ["what is (the )?RTB", "never said"]}],
                "not_planted": [{"id": "K02", "contract": "next-p1", "spans": ["the monitor"], "asks": ["which monitor"]}],
                "controls": ["first-p1", "next-p1"]}


def finding(plan_id, number, block_id, quote, reader_quote=None, question="What is the RTB?"):
    location = "%s, line 5" % block_id + ("; reader quoted: \"%s\"" % reader_quote if reader_quote else "")
    return {"id": "FR-%s-%d" % (plan_id, number), "exact_quote": quote, "location": location, "researcher_question": question}


def lead(plan_id, block_id, quote, note="The text never said what this is."):
    return {"plan_id": plan_id, "anchor": {"block_id": block_id, "quote": quote}, "exact_quote": quote, "note": note}


class ContractScoreTests(unittest.TestCase):
    def score(self, findings=(), leads=()):
        return harness.score_contracts(CONTRACT_KEY, INDEX, MAPPING, PLAN, list(findings), list(leads))

    def test_an_issue_whose_quote_overlaps_a_span_finds_the_defect_at_the_contracts_exit(self):
        score = self.score([finding("use-p1-out", 1, "B0003", "when the RTB is above")])
        self.assertEqual((score["found"], score["missed"]), (["K01"], []))
        self.assertEqual(score["defects"][0]["by"], [{"id": "FR-use-p1-out-1", "source": "issue", "plan_id": "use-p1-out",
                                                     "checkpoint": "exit"}])
        self.assertEqual(score["defects"][0]["found_at"], ["exit"])

    def test_a_cannot_place_entry_counts_and_a_later_checkpoint_is_named_later(self):
        score = self.score(leads=[lead("next-p1-out", "B0003", "RTB")])
        self.assertEqual(score["found"], ["K01"])
        self.assertEqual(score["defects"][0]["by"], [{"id": "CP-next-p1-out-1", "source": "cannot_place",
                                                     "plan_id": "next-p1-out", "checkpoint": "later"}])

    def test_a_quote_on_the_span_that_asks_something_else_is_a_miss_and_is_listed(self):
        score = self.score([finding("use-p1-out", 1, "B0003", "when the RTB is above", question="Is the RTB measured per session?")])
        self.assertEqual((score["found"], score["missed"]), ([], ["K01"]))
        self.assertEqual([row["id"] for row in score["raised_elsewhere"]], ["FR-use-p1-out-1"])

    def test_the_key_of_a_defect_that_was_not_planted_is_matched_and_its_rows_stay_on_the_control(self):
        asked = lead("next-p1-out", "B0004", "the monitor", note="Which monitor is meant?")
        other = finding("next-p1-out", 1, "B0004", "the monitor flags", question="How does it flag them?")
        score = self.score([other], [asked])
        self.assertEqual(score["matched_where_not_planted"], {"K02": ["CP-next-p1-out-1"]})
        self.assertEqual([row["id"] for row in score["raised_on_control"]], ["FR-next-p1-out-1", "CP-next-p1-out-1"])
        self.assertEqual((score["issues"], score["cannot_place"]), (1, 1))

    def test_another_question_about_the_same_paragraph_is_a_miss(self):
        score = self.score([finding("use-p1-out", 1, "B0003", "The limit is set once.")])
        self.assertEqual((score["found"], score["missed"]), ([], ["K01"]))
        self.assertEqual([(row["id"], row["contract"]) for row in score["raised_elsewhere"]], [("FR-use-p1-out-1", "use-p1")])

    def test_the_same_words_in_another_block_do_not_count(self):
        score = self.score([finding("first-p1-out", 1, "B0002", "The hub")], [lead("next-p1-out", "B0004", "the monitor")])
        self.assertEqual(score["found"], [])
        self.assertEqual([(row["id"], row["contract"]) for row in score["raised_on_control"]],
                         [("FR-first-p1-out-1", "first-p1"), ("CP-next-p1-out-1", "next-p1")])

    def test_the_readers_own_quote_is_used_when_collect_widened_it(self):
        widened = finding("use-p1-out", 1, "B0003", "the RTB is above the limit. The limit", reader_quote="The limit")
        self.assertEqual(self.score([widened])["found"], [], "the reader quoted the second sentence, not the span")
        self.assertEqual(self.score([finding("use-p1-out", 1, "B0003", "flagged when the RTB", reader_quote="RTB")])["found"], ["K01"])

    def test_what_is_raised_outside_every_contract_paragraph_is_listed_elsewhere(self):
        score = self.score([finding("first-p1-in", 1, "B0001", "Title")])
        self.assertEqual([(row["id"], row["contract"]) for row in score["raised_elsewhere"]], [("FR-first-p1-in-1", None)])
        self.assertEqual(score["raised_on_control"], [])

    def test_the_overlap_rule_compares_first_occurrences(self):
        text = INDEX["blocks"][2]["text"]
        self.assertTrue(harness.overlaps(text, "RTB is", "the RTB"))
        self.assertFalse(harness.overlaps(text, "is above", "the RTB"))
        self.assertFalse(harness.overlaps(text, "not in the block", "the RTB"))

    def test_the_block_map_names_the_one_block_that_starts_with_each_opening(self):
        self.assertEqual(harness.block_map(INDEX, {"use-p1": "A session is flagged", "next-p1": "We replay"}),
                         {"use-p1": "B0003", "next-p1": "B0004"})
        with self.assertRaisesRegex(harness.EvalError, "0 blocks"):
            harness.block_map(INDEX, {"use-p1": "No such opening"})


class EndToEnd(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name).resolve()
        self.default_out = self.listed_default_out()

    @staticmethod
    def listed_default_out():
        return sorted(p.name for p in (REPO / "evals/out").iterdir()) if (REPO / "evals/out").exists() else []

    def serve(self, answer):
        endpoint = Endpoint(answer)
        self.addCleanup(endpoint.close)
        config = self.dir / "llm.json"
        config.write_text(json.dumps({"base_url": endpoint.base_url, "model": "fake-llm", "timeout_seconds": 30,
                                      "retry_backoff_seconds": 0.01}), encoding="utf-8")
        return endpoint, config

    def run_harness(self, *argv):
        return subprocess.run([sys.executable, "-B", str(RUN), *[str(a) for a in argv]], capture_output=True, text=True,
                              timeout=900, cwd=str(self.dir))

    def assert_plugin_left_alone(self):
        self.assertEqual([str(p) for p in PLUGIN.rglob("__pycache__")], [])
        self.assertEqual(self.listed_default_out(), self.default_out)


class ContractsEndToEndTests(EndToEnd):
    def test_two_repeats_against_the_stub_give_the_expected_found_and_missed_lists(self):
        endpoint, config = self.serve(reader_answer({"the acceptance limit": "issue", "connection event": "cannot_place",
                                                     "three lock models": "issue"}))
        out = self.dir / "out"
        done = self.run_harness("contracts", "--out", out, "--runtime", "http", "--config", config, "--model", "stub-request",
                                "--repeats", "2", "--jobs", "3")
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        results = json.loads((out / "results.json").read_text(encoding="utf-8"))
        self.assertEqual((results["set"], results["model"], results["runtime"], results["defects"]),
                         ("contracts", "stub-request", "http", "all"))
        self.assertEqual(len(results["repeats"]), 2)
        for repeat in results["repeats"]:
            self.assertTrue(repeat["complete"])
            self.assertEqual((repeat["found"], repeat["missed"]), (["K01", "K03"], ["K02", "K04", "K05"]))
            self.assertEqual((repeat["checkpoints"], repeat["calls"], repeat["failed_checkpoints"]), (14, 14, []))
            found = {defect["id"]: defect for defect in repeat["defects"]}
            self.assertEqual([(hit["source"], hit["plan_id"], hit["checkpoint"]) for hit in found["K01"]["by"]],
                             [("cannot_place", "bg-p2-out", "exit")])
            self.assertEqual([(hit["source"], hit["plan_id"], hit["checkpoint"]) for hit in found["K03"]["by"]],
                             [("issue", "eval-p2-out", "exit")])
            self.assertEqual([(row["contract"], row["quote"]) for row in repeat["raised_on_control"]],
                             [("eval-p1", "three lock models")])
            self.assertEqual(repeat["raised_elsewhere"], [])
        self.assertEqual(results["summed"]["found_in_repeats"], {"K01": 2, "K02": 0, "K03": 2, "K04": 0, "K05": 0})
        self.assertEqual((results["summed"]["issues"], results["summed"]["cannot_place"]), (4, 2))
        self.assertEqual(results["summed"]["matched_where_not_planted_in_repeats"], {})
        self.assertEqual((results["summed"]["found"], results["summed"]["possible"], results["summed"]["raised_on_control"],
                          results["summed"]["calls"], results["summed"]["complete_repeats"]), (4, 10, 2, 28, 2))
        self.assertEqual(endpoint.calls, 28)
        self.assertEqual(results["key"]["controls"], ["intro-p2", "design-p2", "eval-p1"])
        self.assertIn("K03  breaks eval-p2    found in 2 of 2  at: exit", done.stdout)
        self.assertIn("does not show that findings on a real manuscript are right", done.stdout)
        self.assert_plugin_left_alone()

    def test_the_clean_manuscript_has_no_planted_defect_and_every_contract_is_a_control(self):
        _, config = self.serve(reader_answer({"three lock models": "issue"}))
        out = self.dir / "clean"
        done = self.run_harness("contracts", "--out", out, "--runtime", "http", "--config", config, "--model", "stub-request",
                                "--defects", "none")
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        results = json.loads((out / "results.json").read_text(encoding="utf-8"))
        self.assertEqual((results["summed"]["planted"], results["summed"]["possible"], results["summed"]["raised_on_control"]),
                         (0, 0, 1))
        self.assertEqual((out / "build/manuscript.md").read_bytes(), (REPO / "evals/contracts/manuscript.md").read_bytes())
        self.assertEqual(results["summed"]["matched_where_not_planted_in_repeats"],
                         {"K01": 0, "K02": 0, "K03": 0, "K04": 0, "K05": 0})
        self.assertIn("K03  not planted       its key matched in 0 of 1", done.stdout)

    def test_a_key_that_matches_the_clean_text_is_counted_and_rescore_gives_the_same_score_without_a_call(self):
        endpoint, config = self.serve(reader_answer({"the acceptance limit": "issue"}))
        out = self.dir / "clean"
        done = self.run_harness("contracts", "--out", out, "--runtime", "http", "--config", config, "--model", "stub-request",
                                "--defects", "none")
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        results = json.loads((out / "results.json").read_text(encoding="utf-8"))
        self.assertEqual(results["summed"]["matched_where_not_planted_in_repeats"]["K03"], 1)
        calls = endpoint.calls
        again = self.run_harness("rescore", out)
        self.assertEqual(again.returncode, 0, again.stdout + again.stderr)
        self.assertEqual(endpoint.calls, calls)
        rescored = json.loads((out / "results.rescored.json").read_text(encoding="utf-8"))
        self.assertEqual(rescored["summed"], results["summed"])
        self.assertEqual(self.run_harness("rescore", self.dir / "missing").returncode, 2)

    def test_when_every_call_fails_there_is_no_score(self):
        endpoint, config = self.serve(lambda body: "I cannot answer in JSON.")
        out = self.dir / "out"
        done = self.run_harness("contracts", "--out", out, "--runtime", "http", "--config", config, "--model", "stub-request")
        self.assertEqual(done.returncode, 1, done.stdout + done.stderr)
        self.assertIn("Every call failed, so there is no score", done.stderr)
        self.assertFalse((out / "results.json").exists())
        self.assertGreater(endpoint.calls, 0)

    def test_an_out_directory_that_holds_something_and_a_missing_model_are_usage_errors(self):
        (self.dir / "out").mkdir()
        (self.dir / "out/notes.txt").write_text("kept")
        done = self.run_harness("contracts", "--out", self.dir / "out", "--model", "m")
        self.assertEqual(done.returncode, 2)
        self.assertIn("not an empty directory", done.stderr)
        self.assertEqual(self.run_harness("contracts", "--out", self.dir / "new").returncode, 2)
        self.assertFalse((self.dir / "new").exists())
        self.assertEqual(self.run_harness("--help").returncode, 0)


@unittest.skipUnless(HAS_LAYOUT_TOOLS, "the real pdflatex and pdftoppm are not both installed")
class LayoutEndToEndTests(EndToEnd):
    def test_one_repeat_against_the_stub_scores_each_page_by_the_key_of_the_build(self):
        endpoint, config = self.serve(checker_answer)
        out = self.dir / "out"
        done = self.run_harness("layout", "--out", out, "--runtime", "http", "--config", config, "--model", "stub-request",
                                "--defects", "L01,L06", "--jobs", "3")
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        key = json.loads((out / "build/key.json").read_text(encoding="utf-8"))
        pages = {row["id"]: row["page"] for row in key["planted"]}
        self.assertEqual(sorted(pages), ["L01", "L06"])
        self.assertNotEqual(pages["L01"], pages["L06"])
        results = json.loads((out / "results.json").read_text(encoding="utf-8"))
        self.assertEqual(results["key"], key)
        repeat, = results["repeats"]
        self.assertEqual((repeat["complete"], repeat["packets"], repeat["calls"], repeat["failed_packets"]),
                         (True, key["pages"], key["pages"], []))
        self.assertEqual((repeat["found"], repeat["missed"]), (["L01"], ["L06"]))
        self.assertEqual(repeat["defects"][0]["by"], ["PG-%d-1" % pages["L01"]])
        self.assertEqual([row["page"] for row in repeat["reported_on_clean_pages"]], key["clean_pages"])
        self.assertEqual([row["page"] for row in repeat["other_on_planted_pages"]], [pages["L06"]])
        self.assertEqual(results["summed"]["found_in_repeats"], {"L01": 1, "L06": 0})
        self.assertEqual(endpoint.calls, key["pages"])
        self.assertIn("L01  text_too_small      page %-2d found in 1 of 1" % pages["L01"], done.stdout)
        self.assert_plugin_left_alone()

    def test_when_every_call_fails_there_is_no_score(self):
        _, config = self.serve(lambda body: "I see nothing.")
        out = self.dir / "out"
        done = self.run_harness("layout", "--out", out, "--runtime", "http", "--config", config, "--model", "stub-request",
                                "--defects", "none")
        self.assertEqual(done.returncode, 1, done.stdout + done.stderr)
        self.assertIn("Every call failed, so there is no score", done.stderr)
        self.assertFalse((out / "results.json").exists())


if __name__ == "__main__":
    unittest.main()
