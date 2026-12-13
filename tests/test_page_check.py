"""The page check: page images, measured facts, packets, and the records made from a checker's answers.

No model is called. The checker is played by a local chat-completions endpoint in a thread, and poppler by
small programs put first on PATH. The PDF and the PNG files are built here; the repository holds no binary fixture.
"""
import base64
import hashlib
import http.server
import inspect
import json
import os
from pathlib import Path
import shlex
import shutil
import struct
import subprocess
import sys
import tempfile
import threading
import unittest
import zlib


ROOT = Path(os.environ.get("FU_RESEARCH_SUITE_ROOT", Path(__file__).resolve().parents[1] / "fu-research-suite"))
REVIEW = ROOT / "skills/grounded-review-and-polish"
PAGE_CHECK = REVIEW / "scripts/page_check.py"
DISPATCH = REVIEW / "vendor/review-academic-writing/scripts/dispatch_reader.py"
PROMPT = ROOT / "resources/page_check_prompt.txt"
VALIDATE_RECEIPT = ROOT / "skills/research-orchestrator/scripts/validate_review_receipt.py"

sys.dont_write_bytecode = True
sys.path.insert(0, str(PAGE_CHECK.parent))
import page_check as pc  # noqa: E402

MAKER = ["--maker-tool", "claude_code", "--maker-model", "claude-fixture-1", "--maker-family", "claude"]
SAW = "The page shows one gray square under the heading Relay timing."
# Invented build log: the BLE relay paper's evaluation section.
LATEX_LOG = r"""This is pdfTeX, Version 3.141592653 (preloaded format=pdflatex)
Overfull \hbox (0.4pt too wide) in paragraph at lines 12--15
[]\OT1/cmr/m/n/10 The hub records the round trip of every challenge.
Overfull \hbox (12.5pt too wide) in paragraph at lines 40--44
[]\OT1/cmr/m/n/10 We replay 3,000 recorded sessions on three lock models.
Underfull \hbox (badness 1009) in paragraph at lines 50--52
Overfull \hbox (3.2pt too wide) detected at line 77
Output written on relay.pdf (3 pages, 20480 bytes).
"""
PDFFONTS_OUTPUT = """name                                 type              encoding         emb sub uni object ID
------------------------------------ ----------------- ---------------- --- --- --- ---------
ABCDEF+NimbusRomNo9L-Regu            Type 1            Custom           yes yes yes      8  0
Helvetica                            Type 1            WinAnsi          no  no  no       9  0
[none]                               Type 3            Custom           yes no  no      11  0
GHIJKL+DejaVu Sans Mono              CID TrueType      Identity-H       yes yes yes     14  0
"""


def png(level):
    """An 8 by 8 gray PNG; `level` (0-255) makes each page's bytes differ."""
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)
    rows = b"".join(b"\x00" + bytes([level]) * 8 for _ in range(8))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 8, 8, 8, 0, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b""))


def tiny_pdf(pages=3):
    """A valid PDF with `pages` letter pages, each holding one line in Helvetica."""
    kids = " ".join("%d 0 R" % (4 + 2 * n) for n in range(pages))
    objects = ["<< /Type /Catalog /Pages 2 0 R >>",
               "<< /Type /Pages /Kids [%s] /Count %d >>" % (kids, pages),
               "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]
    for n in range(pages):
        stream = "BT /F1 18 Tf 72 700 Td (Relay timing, page %d) Tj ET" % (n + 1)
        objects.append("<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents %d 0 R "
                       "/Resources << /Font << /F1 3 0 R >> >> >>" % (5 + 2 * n))
        objects.append("<< /Length %d >>\nstream\n%s\nendstream" % (len(stream), stream))
    body, offsets = b"%PDF-1.4\n", []
    for number, text in enumerate(objects, 1):
        offsets.append(len(body))
        body += ("%d 0 obj\n%s\nendobj\n" % (number, text)).encode("ascii")
    xref = "xref\n0 %d\n0000000000 65535 f \n" % (len(objects) + 1) + "".join("%010d 00000 n \n" % o for o in offsets)
    return body + ("%strailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n"
                   % (xref, len(objects) + 1, len(body))).encode("ascii")


FAKE_PDFTOPPM = """import os, struct, sys, zlib
%s
args = sys.argv[1:]
total = int(os.environ["FAKE_PDF_PAGES"])
first = int(args[args.index("-f") + 1]) if "-f" in args else 1
last = int(args[args.index("-l") + 1]) if "-l" in args else total
if args[:3] != ["-png", "-r", os.environ.get("FAKE_PDF_DPI", "110")] or not os.path.isfile(args[-2]):
    sys.exit("fake pdftoppm: unexpected arguments %%r" %% args)
for number in range(first, last + 1):
    with open("%%s-%%0*d.png" %% (args[-1], len(str(total)), number), "wb") as handle:
        handle.write(png(number * 10))
""" % inspect.getsource(png)
FAKE_PDFINFO = "print('Title:          Relay timing\\nPages:          14\\nPage size:      612 x 792 pts (letter)')\n"
FAKE_PDFFONTS = "import sys\nsys.stdout.write(%r)\n" % PDFFONTS_OUTPUT


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def observation(page, kind="text_too_small", **changes):
    row = {"kind": kind, "page": page, "where": "the axis labels of the figure at the top of the left column",
           "what": "The tick labels are about half the height of the caption text.",
           "reader_consequence": "The reader cannot read the latency values off the plot.",
           "severity": "major", "confidence": "high"}
    row.update(changes)
    return row


class CheckerEndpoint:
    """A chat-completions endpoint that answers each page packet from `answers`, keyed by the packet's first page.

    An answer is the fields to put over a quiet answer, or a string sent back as it is. `images` keeps the
    bytes of the pictures received with each request, by first page.
    """

    def __init__(self):
        self.answers = {}
        self.model = "gemini-fixture-1"
        self.images = {}
        self.lock = threading.Lock()
        endpoint = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", "0"))))
                parts = body["messages"][1]["content"]
                packet = json.loads(parts[0]["text"].split("\n\n")[-1])
                urls = [part["image_url"]["url"] for part in parts[1:]]
                pictures = [base64.b64decode(url.split(";base64,", 1)[1]) for url in urls
                            if url.startswith("data:image/png;base64,")]
                with endpoint.lock:
                    endpoint.images[packet["pages"][0]] = pictures
                    number = len(endpoint.images)
                answer = endpoint.answers.get(packet["pages"][0], {})
                if not isinstance(answer, str):
                    answer = json.dumps(dict({"pages": packet["pages"], "saw": SAW, "observations": []}, **answer))
                envelope = {"id": "chatcmpl-%04d" % number, "object": "chat.completion", "model": endpoint.model,
                            "choices": [{"index": 0, "message": {"role": "assistant", "content": answer}, "finish_reason": "stop"}],
                            "usage": {"prompt_tokens": 900, "completion_tokens": 60, "total_tokens": 960}}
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


class Workspace(unittest.TestCase):
    """A temporary project with a generated PDF, and directories of stand-in programs to put on PATH."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name).resolve()
        self.pdf = self.dir / "relay.pdf"
        self.pdf.write_bytes(tiny_pdf(3))
        self.fake_bin = self.dir / "fake-bin"
        self.empty_bin = self.dir / "empty-bin"
        self.empty_bin.mkdir()
        self.fake_bin.mkdir()
        for name, source in (("pdftoppm", FAKE_PDFTOPPM), ("pdfinfo", FAKE_PDFINFO), ("pdffonts", FAKE_PDFFONTS)):
            program = self.fake_bin / name
            program.write_text("#!%s\n%s" % (sys.executable, source), encoding="utf-8")
            program.chmod(0o755)

    def run_script(self, script, *argv, path=None, pdf_pages=3, code=0):
        """Run a suite script. `path` replaces PATH; by default the stand-in poppler comes first on it."""
        env = dict(os.environ, FAKE_PDF_PAGES=str(pdf_pages),
                   PATH=path if path is not None else str(self.fake_bin) + os.pathsep + os.environ.get("PATH", ""))
        done = subprocess.run([sys.executable, "-B", str(script), *[str(a) for a in argv]],
                              capture_output=True, text=True, timeout=120, env=env)
        self.assertEqual(done.returncode, code, done.stdout + done.stderr)
        return done.stdout if code == 0 else done.stderr

    def page_check(self, *argv, **options):
        return self.run_script(PAGE_CHECK, *argv, **options)

    def render(self, name="pages", **options):
        out = self.dir / name
        self.page_check("render", "--pdf", self.pdf, "--out-dir", out, **options)
        return read_json(out / "pages.json")


class RenderTests(Workspace):
    def test_a_three_page_document_gives_unpadded_names_and_their_hashes(self):
        record = self.render()
        self.assertEqual((record["pdf"], record["pdf_sha256"], record["dpi"]), ("relay.pdf", sha256(self.pdf), 110))
        self.assertEqual([(row["page"], row["file"]) for row in record["pages"]],
                         [(1, "page-1.png"), (2, "page-2.png"), (3, "page-3.png")])
        for row in record["pages"]:
            image = self.dir / "pages" / row["file"]
            self.assertEqual((row["sha256"], row["bytes"]), (sha256(image), image.stat().st_size))
        self.assertEqual(sorted(record), ["dpi", "pages", "pdf", "pdf_sha256"])
        self.assertEqual(sorted(record["pages"][0]), ["bytes", "file", "page", "sha256"])

    def test_a_twelve_page_document_gives_padded_names_and_the_same_page_numbers(self):
        record = self.render(pdf_pages=12)
        self.assertEqual([row["page"] for row in record["pages"]], list(range(1, 13)))
        self.assertEqual([record["pages"][n]["file"] for n in (0, 8, 11)], ["page-01.png", "page-09.png", "page-12.png"])

    def test_a_page_range_keeps_the_pdfs_page_numbers(self):
        out = self.dir / "some"
        self.page_check("render", "--pdf", self.pdf, "--out-dir", out, "--pages", "2-3", pdf_pages=12)
        self.assertEqual([(row["page"], row["file"]) for row in read_json(out / "pages.json")["pages"]],
                         [(2, "page-02.png"), (3, "page-03.png")])

    def test_a_non_empty_out_dir_is_refused(self):
        out = self.dir / "pages"
        out.mkdir()
        (out / "notes.txt").write_text("kept")
        error = self.page_check("render", "--pdf", self.pdf, "--out-dir", out, code=2)
        self.assertIn("not an empty directory", error)
        self.assertEqual([p.name for p in out.iterdir()], ["notes.txt"])

    def test_without_pdftoppm_the_message_names_it_and_the_way_around_it(self):
        error = self.page_check("render", "--pdf", self.pdf, "--out-dir", self.dir / "pages", path=str(self.empty_bin), code=2)
        self.assertIn("pdftoppm is not on PATH", error)
        self.assertIn("render --images DIR", error)
        self.assertFalse((self.dir / "pages").exists())

    @unittest.skipUnless(shutil.which("pdftoppm"), "the real pdftoppm is not installed")
    def test_the_real_pdftoppm_renders_the_generated_pdf(self):
        record = self.render(name="real", path=os.environ["PATH"])
        self.assertEqual([row["page"] for row in record["pages"]], [1, 2, 3])
        for row in record["pages"]:
            self.assertEqual((self.dir / "real" / row["file"]).read_bytes()[:8], b"\x89PNG\r\n\x1a\n")
        self.assertEqual(len({row["sha256"] for row in record["pages"]}), 3, "each page shows its own number")


class ImagesTests(Workspace):
    def images(self, *names):
        directory = self.dir / "scans"
        directory.mkdir()
        for number, name in enumerate(names, 1):
            (directory / name).write_bytes(png(number))
        return directory

    def test_page_numbers_are_read_from_the_file_names(self):
        directory = self.images("page-1.png", "p002.png", "scan_10.png")
        (directory / "readme.txt").write_text("not a page")
        self.page_check("render", "--images", directory, path=str(self.empty_bin))
        record = read_json(directory / "pages.json")
        self.assertEqual([(row["page"], row["file"]) for row in record["pages"]],
                         [(1, "page-1.png"), (2, "p002.png"), (10, "scan_10.png")])
        self.assertEqual((record["pdf"], record["pdf_sha256"], record["dpi"]), (None, None, None))
        self.assertEqual(record["pages"][1]["sha256"], sha256(directory / "p002.png"))

    def test_the_pdf_can_be_named_so_that_receipts_refer_to_it(self):
        directory = self.images("page-1.png")
        self.page_check("render", "--images", directory, "--pdf", self.pdf, path=str(self.empty_bin))
        record = read_json(directory / "pages.json")
        self.assertEqual((record["pdf"], record["pdf_sha256"]), ("relay.pdf", sha256(self.pdf)))

    def test_without_a_pdf_the_receipts_revision_is_a_digest_of_the_page_images(self):
        directory = self.images("page-1.png", "page-2.png")
        self.page_check("render", "--images", directory)
        record = read_json(directory / "pages.json")
        revision = pc.input_revision(record)
        self.assertRegex(revision, r"^page-images-sha256:[0-9a-f]{64}$")
        record["pages"][1]["sha256"] = "0" * 64
        self.assertNotEqual(pc.input_revision(record), revision)
        self.assertEqual(pc.input_revision({"pdf_sha256": "ab" * 32, "pages": []}), "sha256:" + "ab" * 32)

    def test_a_name_with_no_number_and_two_names_for_one_page_are_refused(self):
        directory = self.images("page-1.png", "cover.png")
        self.assertIn("does not end in a page number", self.page_check("render", "--images", directory, code=2))
        (directory / "cover.png").rename(directory / "p01.png")
        self.assertIn("both name page 1", self.page_check("render", "--images", directory, code=2))
        self.assertFalse((directory / "pages.json").exists())


class FactsTests(Workspace):
    def facts(self, *options, **run_options):
        out = self.dir / "facts.json"
        self.page_check("facts", "--pdf", self.pdf, "--out", out, *options, **run_options)
        record = read_json(out)
        self.assertEqual((record["pdf"], record["pdf_sha256"]), ("relay.pdf", sha256(self.pdf)))
        self.assertTrue(all(sorted(row) == ["check", "detail", "status"] for row in record["facts"]))
        return {row["check"]: (row["status"], row["detail"]) for row in record["facts"]}

    def test_statuses_and_details_from_the_three_programs_and_the_log(self):
        log = self.dir / "relay.log"
        log.write_text(LATEX_LOG, encoding="utf-8")
        facts = self.facts("--latex-log", log, "--page-limit", "12")
        self.assertEqual(facts["page_count"], ("flag", "14 page(s), 2 over the limit of 12."))
        self.assertEqual(facts["page_size"], ("ok", "First page: 612 x 792 pts (letter)."))
        self.assertEqual(facts["fonts_embedded"], ("flag", "1 of 4 font(s) not embedded: Helvetica."))
        self.assertEqual(facts["fonts_type3"], ("flag", "1 Type 3 font(s): [none]."))
        self.assertEqual(facts["overfull_hbox"], (
            "flag", "2 of 3 overfull hbox(es) exceed 1pt: 12.5pt in paragraph at lines 40--44; 3.2pt detected at line 77."))

    def test_within_the_limit_and_without_a_log(self):
        facts = self.facts("--page-limit", "14")
        self.assertEqual(facts["page_count"], ("ok", "14 page(s), within the limit of 14."))
        self.assertEqual(facts["overfull_hbox"], ("not_checked", "No --latex-log given."))

    def test_absent_programs_give_not_checked_with_the_reason(self):
        facts = self.facts(path=str(self.empty_bin))
        self.assertEqual({check: status for check, (status, _) in facts.items()},
                         dict.fromkeys(("page_count", "page_size", "fonts_embedded", "fonts_type3", "overfull_hbox"), "not_checked"))
        self.assertIn("pdfinfo is not on PATH", facts["page_count"][1])
        self.assertIn("pdffonts is not on PATH", facts["fonts_type3"][1])

    def test_small_boxes_are_counted_and_not_flagged_and_a_long_list_is_capped_at_forty(self):
        log = self.dir / "build.log"
        log.write_text("Overfull \\hbox (0.9pt too wide) in paragraph at lines 3--4\n", encoding="utf-8")
        self.assertEqual(pc.overfull_fact(log), {"check": "overfull_hbox", "status": "ok",
                                                 "detail": "1 overfull hbox(es), none over 1pt."})
        log.write_text("".join("Overfull \\hbox (%d.5pt too wide) in paragraph at lines %d--%d\n" % (n, n, n + 1)
                               for n in range(1, 46)), encoding="utf-8")
        detail = pc.overfull_fact(log)["detail"]
        self.assertTrue(detail.startswith("45 of 45 overfull hbox(es) exceed 1pt (the largest 40 are listed): 45.5pt in"), detail)
        self.assertEqual(detail.count("pt in paragraph"), 40)
        self.assertNotIn(" 5.5pt in paragraph", detail)

    def test_an_existing_facts_file_is_kept(self):
        out = self.dir / "facts.json"
        out.write_text("{}")
        self.assertIn("already exists", self.page_check("facts", "--pdf", self.pdf, "--out", out, code=2))
        self.assertEqual(out.read_text(), "{}")

    @unittest.skipUnless(shutil.which("pdfinfo") and shutil.which("pdffonts"), "the real pdfinfo and pdffonts are not installed")
    def test_the_real_programs_read_the_generated_pdf(self):
        facts = self.facts(path=os.environ["PATH"])
        self.assertEqual(facts["page_count"], ("ok", "3 page(s); no --page-limit given."))
        self.assertEqual(facts["fonts_embedded"], ("flag", "1 of 1 font(s) not embedded: Helvetica."))
        self.assertEqual(facts["fonts_type3"][0], "ok")


class PromptTests(unittest.TestCase):
    def test_the_prompt_names_every_kind_and_field_the_script_accepts_and_asks_for_no_score(self):
        prompt = PROMPT.read_text(encoding="utf-8")
        for kind, meaning in pc.KINDS.items():
            self.assertIn("- %s: %s" % (kind, meaning), prompt)
        for word in ("saw", "page", "where", "what", "reader_consequence", "severity", "confidence",
                     *pc.SEVERITIES, *pc.CONFIDENCES):
            self.assertIn('"%s"' % word, prompt)
        self.assertIn("Do not judge whether the page is attractive, and give no score.", prompt)


class PacketCase(Workspace):
    def setUp(self):
        super().setUp()
        self.pages = self.render()
        self.pages_json = self.dir / "pages/pages.json"
        self.packets_dir = self.dir / "check"

    def packets(self, *options, out=None, code=0):
        return self.page_check("packets", "--pages", self.pages_json, "--out-dir", out or self.packets_dir, *options, code=code)

    def commands(self, directory=None):
        return [shlex.split(line) for line in ((directory or self.packets_dir) / "commands.txt").read_text().splitlines()]

    def option(self, words, name, count=1):
        start = words.index(name) + 1
        return words[start:start + count]


class PacketsTests(PacketCase):
    def test_one_packet_per_page_with_a_command_that_names_existing_files(self):
        self.assertIn("can run in parallel", self.packets())
        self.assertEqual(sorted(p.name for p in self.packets_dir.iterdir()),
                         ["P001.packet.json", "P002.packet.json", "P003.packet.json", "commands.txt"])
        packet = read_json(self.packets_dir / "P002.packet.json")
        self.assertEqual(packet, {"task": "page check", "pdf_sha256": sha256(self.pdf), "pages": [2], "of": 3, "brief": None,
                                  "checks": [{"kind": k, "meaning": m} for k, m in pc.KINDS.items()]})
        commands = self.commands()
        self.assertEqual(len(commands), 3)
        for number, words in enumerate(commands, 1):
            name = "P%03d" % number
            self.assertEqual(words[:3], ["python3", str(DISPATCH.resolve()), "visual"])
            self.assertEqual(words[-1], "RUNTIME_AND_MODEL")
            self.assertEqual(self.option(words, "--prompt-file"), [str(PROMPT.resolve())])
            self.assertEqual(self.option(words, "--packet"), [str(self.packets_dir / (name + ".packet.json"))])
            self.assertEqual(self.option(words, "--image"), [str(self.dir / "pages" / ("page-%d.png" % number))])
            self.assertEqual(self.option(words, "--out"), [str(self.packets_dir / (name + ".answer.json"))])
            self.assertEqual(self.option(words, "--require", 3), ["pages", "saw", "observations"])
            self.assertEqual(self.option(words, "--events"), [str(self.packets_dir / "events" / name)])
            self.assertEqual(self.option(words, "--label"), [name])
            for path in (words[1], *self.option(words, "--prompt-file"), *self.option(words, "--packet"), *self.option(words, "--image")):
                self.assertTrue(Path(path).is_file(), path)

    def test_two_pages_per_call_groups_consecutive_pages_and_sends_images_in_page_order(self):
        self.packets("--pages-per-call", "2")
        self.assertEqual([read_json(p)["pages"] for p in sorted(self.packets_dir.glob("*.packet.json"))], [[1, 2], [3]])
        first = self.commands()[0]
        self.assertEqual(self.option(first, "--image", 2),
                         [str(self.dir / "pages/page-1.png"), str(self.dir / "pages/page-2.png")])
        self.assertEqual(self.option(first, "--label"), ["P001-002"])

    def test_pages_that_do_not_follow_each_other_are_not_sent_together(self):
        self.assertEqual(pc.page_groups([1, 2, 4, 5, 6, 9], 2), [[1, 2], [4, 5], [6], [9]])
        self.assertEqual(pc.page_groups([1, 2, 4], 1), [[1], [2], [4]])

    def test_the_brief_is_copied_as_given(self):
        text = "Reader question: does the monitor flag relayed sessions?\n\n  Column width: 3.33 in.\nFixed term: \"round trip\"\n"
        brief = self.dir / "brief.txt"
        brief.write_text(text, encoding="utf-8")
        self.packets("--brief", brief)
        self.assertEqual([read_json(p)["brief"] for p in sorted(self.packets_dir.glob("*.packet.json"))], [text] * 3)

    def test_refusals_a_used_directory_and_an_image_changed_since_render(self):
        self.packets()
        self.assertIn("not an empty directory", self.packets(code=2))
        (self.dir / "pages/page-2.png").write_bytes(png(200))
        error = self.packets(out=self.dir / "second", code=2)
        self.assertIn("no longer describes these files", error)
        self.assertIn("page-2.png", error)


class CheckerCase(PacketCase):
    """Packets, the stub endpoint, and the two steps that follow: running commands.txt and collect."""

    def setUp(self):
        super().setUp()
        self.endpoint = CheckerEndpoint()
        self.addCleanup(self.endpoint.close)
        self.config = self.dir / "llm.json"
        self.config.write_text(json.dumps({"base_url": self.endpoint.base_url, "model": "fake-llm",
                                           "timeout_seconds": 30, "retry_backoff_seconds": 0.01}))
        self.observations_path = self.dir / "review/observations.json"
        self.receipts = self.dir / "review/receipts"

    def dispatch(self, only=None):
        """Run the lines of commands.txt as written, with the runtime options in place of the placeholder."""
        for words in self.commands():
            if only is not None and self.option(words, "--label")[0] not in only:
                continue
            self.assertEqual((words[0], words[-1]), ("python3", "RUNTIME_AND_MODEL"))
            self.run_script(words[1], *words[2:-1], "--runtime", "http", "--config", self.config)

    def collect(self, code=0):
        return self.page_check("collect", "--pages", self.pages_json, "--packets", self.packets_dir,
                               "--events", self.packets_dir / "events", *MAKER,
                               "--out-observations", self.observations_path, "--out-receipts", self.receipts, code=code)

    def receipt(self, packet_id):
        return read_json(self.receipts / (packet_id + ".receipt.json"))

    def validate(self, packet_id, *gates):
        """The suite's validator on one written receipt, as a subprocess: (exit code, its JSON answer)."""
        done = subprocess.run([sys.executable, "-B", str(VALIDATE_RECEIPT), str(self.receipts / (packet_id + ".receipt.json")),
                               "--json", *gates], capture_output=True, text=True, timeout=60)
        return done.returncode, json.loads(done.stdout)

    def assert_valid(self, packet_id):
        """Exit 0 on its own, and again when held to the visual checker's role and the receipt's own target and revision."""
        receipt = self.receipt(packet_id)
        for gates in ((), ("--role", "visual_checker", "--target", receipt["target"], "--input-revision", receipt["input_revision"])):
            code, answer = self.validate(packet_id, *gates)
            self.assertEqual((code, answer["accepted"], answer["errors"], answer["gate_errors"]), (0, True, [], []), answer)
        return answer

    def image_sha(self, page):
        return self.pages["pages"][page - 1]["sha256"]


class EndToEndTests(CheckerCase):
    def test_packets_through_the_dispatcher_to_records_the_receipt_validator_accepts(self):
        self.endpoint.answers = {2: {"observations": [observation(2), observation(2, "overlap", severity="minor", confidence="low")]}}
        self.packets()
        self.dispatch()
        summary = self.collect()

        for page in (1, 2, 3):
            self.assertEqual([hashlib.sha256(data).hexdigest() for data in self.endpoint.images[page]], [self.image_sha(page)],
                             "the endpoint received this page's image as a PNG data URL")
        self.assertIn("2 observation(s) from 3 of 3 packet(s)", summary)

        rows = read_json(self.observations_path)
        self.assertEqual([row["id"] for row in rows], ["PG-2-1", "PG-2-2"])
        self.assertEqual(rows[0], dict(observation(2), id="PG-2-1", pdf_sha256=sha256(self.pdf),
                                       image_sha256=self.image_sha(2), packet_id="P002"))
        self.assertEqual((rows[1]["kind"], rows[1]["image_sha256"]), ("overlap", sha256(self.dir / "pages/page-2.png")))

        self.assertEqual(self.receipt("P001"), {
            "schema_version": 1, "target": "relay.pdf: page 1", "input_revision": "sha256:" + sha256(self.pdf),
            "role": "visual_checker", "maker_tool": "claude_code", "maker_model": "claude-fixture-1", "maker_family": "claude",
            "requested_tool": "http_chat_completions", "requested_model": "fake-llm",
            "actual_tool": "http_chat_completions", "actual_model": "gemini-fixture-1", "reviewer_family": "gemini",
            "first_pass": "isolated", "run_status": "completed",
            "evidence_checked": [{
                "kind": "render_read",
                "locator": "page 1 of relay.pdf, image page-1.png sha256:" + self.image_sha(1),
                "result": "Checker saw: \"%s\" Observations on this page: 0." % SAW}],
            "verdict": "supported"})
        raised = self.receipt("P002")
        self.assertEqual((raised["verdict"], raised["scope_limit"]),
                         ("bounded", "The checker reported nothing on page 2 except PG-2-1, PG-2-2."))
        self.assertTrue(raised["evidence_checked"][0]["result"].endswith("Observations on this page: 2."))
        for packet_id in ("P001", "P002", "P003"):
            answer = self.assert_valid(packet_id)
            self.assertTrue(answer["independent_check"], "a gemini checker of a claude-made page, recorded as such")
        self.assertEqual(self.validate("P001", "--require-independent", "--require-supported")[0], 0)
        code, answer = self.validate("P002", "--require-supported")
        self.assertEqual((code, answer["gate_errors"]), (1, ["target lacks an unqualified supported verdict"]))

    def test_two_pages_in_one_call_give_one_receipt_with_a_render_row_per_page(self):
        self.endpoint.answers = {1: {"observations": [observation(2, "overflow"), observation(1, "large_gap"), observation(2, "other")]}}
        self.packets("--pages-per-call", "2")
        self.dispatch()
        self.collect()
        self.assertEqual([hashlib.sha256(data).hexdigest() for data in self.endpoint.images[1]], [self.image_sha(1), self.image_sha(2)])
        self.assertEqual([(row["id"], row["image_sha256"]) for row in read_json(self.observations_path)],
                         [("PG-2-1", self.image_sha(2)), ("PG-1-1", self.image_sha(1)), ("PG-2-2", self.image_sha(2))])
        receipt = self.receipt("P001-002")
        self.assertEqual(receipt["target"], "relay.pdf: pages 1, 2")
        self.assertEqual([row["locator"] for row in receipt["evidence_checked"]],
                         ["page %d of relay.pdf, image page-%d.png sha256:%s" % (n, n, self.image_sha(n)) for n in (1, 2)])
        self.assertEqual([row["result"].rsplit("\" ", 1)[1] for row in receipt["evidence_checked"]],
                         ["Observations on this page: 1.", "Observations on this page: 2."])
        self.assertEqual(receipt["scope_limit"], "The checker reported nothing on pages 1, 2 except PG-1-1, PG-2-1, PG-2-2.")
        self.assert_valid("P001-002")
        self.assert_valid("P003")

    def test_existing_outputs_are_kept(self):
        self.packets()
        self.dispatch()
        self.collect()
        before = self.observations_path.read_bytes()
        self.assertIn("already exists", self.collect(code=2))
        self.assertEqual(self.observations_path.read_bytes(), before)


class FailedPacketTests(CheckerCase):
    def assert_not_assessed(self, packet_id, run_status, reason):
        receipt = self.receipt(packet_id)
        self.assertEqual((receipt["run_status"], receipt["verdict"], receipt["evidence_checked"]), (run_status, "not_assessed", []))
        self.assertIn(reason, receipt["reason"])
        self.assertIn("page_check.py packets", receipt["next_action"])
        self.assert_valid(packet_id)
        self.assertEqual(self.validate(packet_id, "--require-independent")[0], 1)
        return receipt

    def test_a_wrong_page_an_unknown_kind_and_a_bare_saw_each_fail_their_packet_and_are_not_repaired(self):
        self.endpoint.answers = {1: {"observations": [observation(7)]},
                                 2: {"observations": [observation(2, "ugly_layout")]},
                                 3: {"saw": "ok"}}
        self.packets()
        self.dispatch()
        summary = self.collect()
        self.assertIn("0 observation(s) from 0 of 3 packet(s)", summary)
        self.assertEqual(summary.count("failed packet:"), 3)
        self.assertEqual(read_json(self.observations_path), [])
        for packet_id, reason in (("P001", "observation 1 is on page 7, which the packet does not hold"),
                                  ("P002", "observation 1 has the unknown kind 'ugly_layout'"),
                                  ("P003", "\"saw\" is 'ok', not a sentence about what the page shows")):
            receipt = self.assert_not_assessed(packet_id, "failed", reason)
            self.assertEqual((receipt["actual_tool"], receipt["actual_model"]), ("http_chat_completions", "gemini-fixture-1"))

    def test_the_other_ways_an_answer_is_refused(self):
        good = {"pages": [3], "saw": SAW, "observations": [observation(3)]}
        self.assertIsNone(pc.answer_error(good, [3]))
        for change, reason in (({"pages": [2]}, "names pages [2]"),
                               ({"saw": "  "}, "not a sentence"),
                               ({"saw": "Looks good."}, "not a sentence"),
                               ({"observations": None}, "not a list"),
                               ({"observations": [observation(3, where=" ")]}, "has no where"),
                               ({"observations": [observation(3, severity="critical")]}, "severity 'critical'"),
                               ({"observations": [observation(3, confidence="certain")]}, "confidence 'certain'"),
                               ({"observations": [observation(True)]}, "page True")):
            self.assertIn(reason, pc.answer_error(dict(good, **change), [3]))

    def test_an_image_swapped_before_the_call_fails_the_packet_because_the_checker_saw_another_page(self):
        self.packets()
        (self.dir / "pages/page-2.png").write_bytes(png(200))
        self.dispatch()
        self.collect()
        self.assertEqual([hashlib.sha256(data).hexdigest() for data in self.endpoint.images[2]], [hashlib.sha256(png(200)).hexdigest()])
        self.assert_not_assessed("P002", "failed", "The checker did not see these pages")
        self.assertEqual(self.receipt("P001")["verdict"], "supported")
        self.assertEqual(self.receipt("P003")["verdict"], "supported")

    def test_an_answer_that_is_not_json_and_a_packet_that_was_never_sent(self):
        self.endpoint.answers = {1: "I could not open the image."}
        self.packets()
        for words in self.commands()[:1]:
            self.run_script(words[1], *words[2:-1], "--runtime", "http", "--config", self.config, code=1)
        self.dispatch(only=["P002"])
        self.collect()
        self.assert_not_assessed("P001", "failed", "No further correction was requested")
        unsent = self.assert_not_assessed("P003", "skipped", "No call was recorded for this packet.")
        self.assertEqual((unsent["requested_tool"], unsent["actual_tool"], unsent["actual_model"], unsent["first_pass"]),
                         ("http_chat_completions", None, None, "unknown"))
        self.assertEqual(self.receipt("P002")["verdict"], "supported")

    def test_an_answer_without_a_recorded_call_is_not_used(self):
        self.packets()
        (self.packets_dir / "P001.answer.json").write_text(json.dumps({"pages": [1], "saw": SAW, "observations": [observation(1)]}))
        self.collect()
        self.assertEqual(read_json(self.observations_path), [])
        self.assert_not_assessed("P001", "skipped", "no provenance file records the call")


if __name__ == "__main__":
    unittest.main()
