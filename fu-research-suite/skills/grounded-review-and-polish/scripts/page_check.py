#!/usr/bin/env python3
"""Prepare a whole-page visual check of a compiled PDF and turn the checker's answers into suite records.

A page checker is shown the rendered pages and reports what a reader can point at on
them: text too small to read, overlapping labels, a table past the margin, a stranded
heading. It gives no score and no opinion on whether a page is attractive. This script
renders the pages, measures what needs no model, writes one packet per page, and, after
the checker has answered, writes the observations and one review receipt per packet. It
calls no model and opens no network connection. The checker is called by the pinned
script ../vendor/review-academic-writing/scripts/dispatch_reader.py.

  page_check.py render  --pdf FILE --out-dir DIR [--dpi 110] [--pages 1-12]
  page_check.py render  --images DIR [--pdf FILE]
  page_check.py facts   --pdf FILE --out facts.json [--latex-log FILE] [--page-limit N]
  page_check.py packets --pages DIR/pages.json --out-dir DIR2 [--brief FILE] [--pages-per-call 1]
  (run each line of DIR2/commands.txt; the lines are independent and can run in parallel)
  page_check.py collect --pages DIR/pages.json --packets DIR2 --events DIR2/events
                        --maker-tool T --maker-model M --maker-family F
                        --out-observations FILE --out-receipts DIR3

render needs pdftoppm (poppler). Without it, render the pages some other way, name them
so that each file name ends in its page number (page-3.png, p003.png), and give the
directory as --images; pages.json is then written into that directory. facts uses
pdfinfo and pdffonts when they are present and says not_checked when they are not.

No command replaces an existing file.
Exit codes: 0 done, 2 input or usage error; nothing is written after an error.
"""

import argparse
import hashlib
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

sys.dont_write_bytecode = True
SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))
import first_reading as fr  # noqa: E402  (one definition of how a receipt names the reviewer)

vr = fr.vr
SUITE = SCRIPT_DIR.parents[2]
DISPATCH = SCRIPT_DIR.parent / "vendor/review-academic-writing/scripts/dispatch_reader.py"
PROMPT = SUITE / "resources/page_check_prompt.txt"
PAGES_FILE = "pages.json"
COMMANDS_FILE = "commands.txt"
RUNTIME_PLACEHOLDER = "RUNTIME_AND_MODEL"
IMAGE_SUFFIXES = (".png", ".jpg", ".jpeg", ".webp")
# The prompt names the same kinds; tests/test_page_check.py holds the two together.
KINDS = {
    "text_too_small": "text in a figure or table that cannot be read at this size",
    "overlap": "labels, legends or marks covering each other",
    "overflow": "a table, figure, equation or line running past the column or page edge",
    "color_only": "a distinction that would vanish in grayscale",
    "stranded_heading": "a heading at the bottom of a column or page with its text elsewhere",
    "large_gap": "an unusually large blank area that is not a page end",
    "inconsistent_style": "figures on this page that differ in font, line weight or palette for no visible reason",
    "other": "anything else a reader can point at on the page",
}
SEVERITIES = ("major", "minor")
CONFIDENCES = ("high", "medium", "low")
TEXT_FIELDS = ("where", "what", "reader_consequence")
ANSWER_KEYS = ("pages", "saw", "observations")
SAW_MIN_WORDS = 4
SAW_CHARS = 300
OVERFULL_LIMIT_PT = 1.0
OVERFULL_LISTED = 40
# The dispatcher's labels for a call and its two corrections; the last one written is the accepted or final one.
ATTEMPT_SUFFIXES = ("c", "b", "")
OVERFULL = re.compile(r"Overfull \\hbox \(([0-9.]+)pt too wide\)\s*(.*)")
FONT_ROW = re.compile(
    r"^(?P<name>.+?)\s+(?P<type>(?:CID )?(?:Type [0-9]C?|TrueType)(?: \(OT\))?|unknown)\s+"
    r"(?P<encoding>\S.*?)\s+(?P<emb>yes|no)\s+(?P<sub>yes|no)\s+(?P<uni>yes|no)\s+[0-9]+\s+[0-9]+\s*$")
NO_POPPLER = ("%s is not on PATH (it is part of poppler). Install poppler, or render the pages some other way, "
              "name the files so that each ends in its page number (page-1.png, page-2.png, ...), and run: "
              "page_check.py render --images DIR")


class PageCheckError(Exception):
    pass


def sha256_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load_json(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except ValueError:
        raise PageCheckError("%s is not JSON." % path)


def write_json_new(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with open(path, "x", encoding="utf-8") as handle:
            json.dump(value, handle, indent=2, ensure_ascii=False)
            handle.write("\n")
    except FileExistsError:
        raise PageCheckError("Output already exists; choose a new path: %s" % path)


def refuse_existing(paths):
    existing = [str(p) for p in paths if os.path.lexists(p)]
    if existing:
        raise PageCheckError("Output already exists; choose new paths: " + ", ".join(existing))


def empty_dir(path, option):
    """Create the directory; refuse one that already holds something."""
    path = Path(path)
    if path.exists() and (not path.is_dir() or any(path.iterdir())):
        raise PageCheckError("%s %s is not an empty directory; choose a new one." % (option, path))
    path.mkdir(parents=True, exist_ok=True)
    return path


def run_tool(command):
    done = subprocess.run([str(part) for part in command], capture_output=True, text=True, errors="replace")
    return done.returncode, done.stdout, done.stderr.strip()


# ---------------------------------------------------------------------------
# render
# ---------------------------------------------------------------------------

def page_range(text):
    match = re.fullmatch(r"([0-9]+)(?:-([0-9]+))?", text)
    first, last = (int(match.group(1)), int(match.group(2) or match.group(1))) if match else (0, 0)
    if not 1 <= first <= last:
        raise PageCheckError("--pages takes one page or a range such as 1-12; got %r." % text)
    return first, last


def page_rows(directory, numbered):
    """pages.json rows for {page number: file name} in a directory, in page order."""
    return [{"page": page, "file": name, "sha256": sha256_file(directory / name),
             "bytes": (directory / name).stat().st_size} for page, name in sorted(numbered.items())]


def render_pdf(pdf, out_dir, dpi, pages):
    if not pdf.is_file():
        raise PageCheckError("--pdf %s is not a file." % pdf)
    if shutil.which("pdftoppm") is None:
        raise PageCheckError(NO_POPPLER % "pdftoppm")
    span = page_range(pages) if pages else None
    out_dir = empty_dir(out_dir, "--out-dir")
    command = ["pdftoppm", "-png", "-r", str(dpi)]
    if span:
        command += ["-f", str(span[0]), "-l", str(span[1])]
    code, _, stderr = run_tool(command + [pdf, out_dir / "page"])
    # pdftoppm pads the page number to the width of the document's last page, so the width is read, not assumed.
    numbered = {int(m.group(1)): m.group(0) for m in (re.fullmatch(r"page-([0-9]+)\.png", p.name)
                                                      for p in out_dir.iterdir()) if m}
    if code != 0 or not numbered:
        raise PageCheckError("pdftoppm wrote no usable pages (exit %d): %s" % (code, stderr or "no message"))
    return {"pdf": pdf.name, "pdf_sha256": sha256_file(pdf), "dpi": dpi, "pages": page_rows(out_dir, numbered)}


def index_images(directory, pdf):
    if not directory.is_dir():
        raise PageCheckError("--images %s is not a directory." % directory)
    if pdf is not None and not pdf.is_file():
        raise PageCheckError("--pdf %s is not a file." % pdf)
    numbered = {}
    for path in sorted(directory.iterdir()):
        if not path.is_file() or path.suffix.lower() not in IMAGE_SUFFIXES:
            continue
        match = re.search(r"([0-9]+)$", path.stem)
        if match is None or int(match.group(1)) < 1:
            raise PageCheckError("%s: the file name does not end in a page number (page-3.png, p003.png)." % path)
        page = int(match.group(1))
        if page in numbered:
            raise PageCheckError("%s and %s both name page %d." % (numbered[page], path.name, page))
        numbered[page] = path.name
    if not numbered:
        raise PageCheckError("%s holds no page image (%s)." % (directory, ", ".join(IMAGE_SUFFIXES)))
    return {"pdf": pdf.name if pdf else None, "pdf_sha256": sha256_file(pdf) if pdf else None, "dpi": None,
            "pages": page_rows(directory, numbered)}


def render(args):
    if args.images is not None:
        if args.out_dir is not None or args.pages is not None or args.dpi is not None:
            raise PageCheckError("--images takes pages that are already rendered: leave out --out-dir, --dpi and --pages.")
        directory = Path(args.images)
        refuse_existing([directory / PAGES_FILE])
        record = index_images(directory, Path(args.pdf) if args.pdf else None)
    else:
        if args.pdf is None or args.out_dir is None:
            raise PageCheckError("Give --pdf FILE with --out-dir DIR, or --images DIR.")
        directory = Path(args.out_dir)
        record = render_pdf(Path(args.pdf), directory, 110 if args.dpi is None else args.dpi, args.pages)
    write_json_new(directory / PAGES_FILE, record)
    print("%d page image(s), pages %s -> %s"
          % (len(record["pages"]), ", ".join(str(row["page"]) for row in record["pages"]), directory / PAGES_FILE))
    return 0


# ---------------------------------------------------------------------------
# facts
# ---------------------------------------------------------------------------

def fact(check, status, detail):
    return {"check": check, "status": status, "detail": detail}


def pdfinfo_facts(pdf, page_limit):
    checks = ("page_count", "page_size")
    if shutil.which("pdfinfo") is None:
        return [fact(check, "not_checked", "pdfinfo is not on PATH (it is part of poppler).") for check in checks]
    code, stdout, stderr = run_tool(["pdfinfo", pdf])
    fields = dict(re.findall(r"^([^:\n]+):[ \t]*(.*)$", stdout, re.M))
    if code != 0 or not fields.get("Pages", "").strip().isdigit():
        return [fact(check, "not_checked", "pdfinfo gave no page count (exit %d): %s" % (code, stderr or "no message"))
                for check in checks]
    count = int(fields["Pages"])
    if page_limit is None:
        pages = fact("page_count", "ok", "%d page(s); no --page-limit given." % count)
    elif count > page_limit:
        pages = fact("page_count", "flag", "%d page(s), %d over the limit of %d." % (count, count - page_limit, page_limit))
    else:
        pages = fact("page_count", "ok", "%d page(s), within the limit of %d." % (count, page_limit))
    size = fields.get("Page size", "").strip()
    return [pages, fact("page_size", "ok", "First page: %s." % size) if size
            else fact("page_size", "not_checked", "pdfinfo printed no page size.")]


def font_facts(pdf):
    checks = ("fonts_embedded", "fonts_type3")
    if shutil.which("pdffonts") is None:
        return [fact(check, "not_checked", "pdffonts is not on PATH (it is part of poppler).") for check in checks]
    code, stdout, stderr = run_tool(["pdffonts", pdf])
    lines = stdout.splitlines()
    rule = next((n for n, line in enumerate(lines) if line.startswith("---")), None)
    rows = [line for line in lines[rule + 1:] if line.strip()] if rule is not None else []
    fonts = [FONT_ROW.match(line) for line in rows]
    if code != 0 or rule is None or None in fonts:
        why = ("pdffonts failed (exit %d): %s" % (code, stderr or "no message") if code != 0 or rule is None
               else "pdffonts printed a line this script cannot read: %r" % rows[fonts.index(None)])
        return [fact(check, "not_checked", why) for check in checks]
    loose = [m.group("name") for m in fonts if m.group("emb") == "no"]
    type3 = [m.group("name") for m in fonts if m.group("type") == "Type 3"]
    return [
        fact("fonts_embedded", "flag", "%d of %d font(s) not embedded: %s." % (len(loose), len(fonts), ", ".join(loose)))
        if loose else fact("fonts_embedded", "ok", "All %d font(s) are embedded." % len(fonts)),
        fact("fonts_type3", "flag", "%d Type 3 font(s): %s." % (len(type3), ", ".join(type3)))
        if type3 else fact("fonts_type3", "ok", "No Type 3 font among %d font(s)." % len(fonts)),
    ]


def overfull_fact(log):
    if log is None:
        return fact("overfull_hbox", "not_checked", "No --latex-log given.")
    # A LaTeX log has no declared encoding.
    text = Path(log).read_text(encoding="utf-8", errors="replace")
    boxes = sorted(((float(m.group(1)), m.group(2).strip() or "no line reference") for m in OVERFULL.finditer(text)),
                   key=lambda box: -box[0])
    wide = [box for box in boxes if box[0] > OVERFULL_LIMIT_PT]
    if not wide:
        return fact("overfull_hbox", "ok", "%d overfull hbox(es), none over %gpt." % (len(boxes), OVERFULL_LIMIT_PT))
    listed = "; ".join("%gpt %s" % box for box in wide[:OVERFULL_LISTED])
    more = "" if len(wide) <= OVERFULL_LISTED else " (the largest %d are listed)" % OVERFULL_LISTED
    return fact("overfull_hbox", "flag", "%d of %d overfull hbox(es) exceed %gpt%s: %s."
                % (len(wide), len(boxes), OVERFULL_LIMIT_PT, more, listed))


def facts(args):
    pdf, out = Path(args.pdf), Path(args.out)
    if not pdf.is_file():
        raise PageCheckError("--pdf %s is not a file." % pdf)
    if args.latex_log is not None and not Path(args.latex_log).is_file():
        raise PageCheckError("--latex-log %s is not a file." % args.latex_log)
    refuse_existing([out])
    rows = pdfinfo_facts(pdf, args.page_limit) + font_facts(pdf) + [overfull_fact(args.latex_log)]
    write_json_new(out, {"pdf": pdf.name, "pdf_sha256": sha256_file(pdf), "facts": rows})
    for row in rows:
        print("%-11s %-15s %s" % (row["status"], row["check"], row["detail"]))
    print("%d fact(s) -> %s" % (len(rows), out))
    return 0


# ---------------------------------------------------------------------------
# packets
# ---------------------------------------------------------------------------

def load_pages(path):
    """pages.json with each row's image path resolved beside it: (record, {page: row})."""
    path = Path(path)
    record = load_json(path)
    rows = record.get("pages") if isinstance(record, dict) else None
    good = isinstance(rows, list) and rows and all(
        isinstance(row, dict) and isinstance(row.get("page"), int) and isinstance(row.get("file"), str)
        and isinstance(row.get("sha256"), str) for row in rows)
    if not good or len({row["page"] for row in rows}) != len(rows):
        raise PageCheckError("%s is not a pages.json written by page_check.py render." % path)
    return record, {row["page"]: dict(row, path=path.resolve().parent / row["file"]) for row in rows}


def input_revision(record):
    """The frozen input of a receipt: the PDF, or the page images when no PDF was given to render --images."""
    if record.get("pdf_sha256"):
        return "sha256:" + record["pdf_sha256"]
    joined = "\n".join("%d %s" % (row["page"], row["sha256"]) for row in record["pages"])
    return "page-images-sha256:" + hashlib.sha256(joined.encode("ascii")).hexdigest()


def page_groups(numbers, size):
    """Runs of at most `size` consecutive page numbers."""
    groups = []
    for number in numbers:
        if groups and len(groups[-1]) < size and groups[-1][-1] == number - 1:
            groups[-1].append(number)
        else:
            groups.append([number])
    return groups


def packets(args):
    record, pages = load_pages(args.pages)
    stale = [str(row["path"]) for row in pages.values() if not row["path"].is_file() or sha256_file(row["path"]) != row["sha256"]]
    if stale:
        raise PageCheckError("%s no longer describes these files; render again: %s" % (args.pages, ", ".join(stale)))
    for needed in (DISPATCH, PROMPT):
        if not needed.is_file():
            raise PageCheckError("The suite file %s is missing." % needed)
    brief = Path(args.brief).read_text(encoding="utf-8") if args.brief else None
    out_dir = empty_dir(args.out_dir, "--out-dir").resolve()
    lines = []
    for group in page_groups(sorted(pages), args.pages_per_call):
        packet_id = "P" + "-".join("%03d" % number for number in group)
        packet_file = out_dir / (packet_id + ".packet.json")
        write_json_new(packet_file, {
            "task": "page check", "pdf_sha256": record.get("pdf_sha256"), "pages": group, "of": len(pages),
            "checks": [{"kind": kind, "meaning": meaning} for kind, meaning in KINDS.items()], "brief": brief})
        command = ["python3", DISPATCH, "visual", "--prompt-file", PROMPT, "--packet", packet_file,
                   "--image", *[pages[number]["path"] for number in group],
                   "--out", out_dir / (packet_id + ".answer.json"), "--require", *ANSWER_KEYS,
                   "--events", out_dir / "events" / packet_id, "--label", packet_id]
        lines.append(" ".join(shlex.quote(str(part)) for part in command) + " " + RUNTIME_PLACEHOLDER)
    with open(out_dir / COMMANDS_FILE, "x", encoding="utf-8") as handle:
        handle.write("\n".join(lines) + "\n")
    print("%d packet(s) for %d page(s) -> %s" % (len(lines), len(pages), out_dir))
    print("Replace %s in each line of %s with --runtime ... --model ... (or --runtime http --config FILE), then run "
          "the lines; they are independent and can run in parallel." % (RUNTIME_PLACEHOLDER, out_dir / COMMANDS_FILE))
    return 0


# ---------------------------------------------------------------------------
# collect
# ---------------------------------------------------------------------------

def is_text(value):
    return isinstance(value, str) and bool(value.strip())


def answer_error(answer, pages):
    """Why the checker's answer cannot be used, or None. The answer is never repaired."""
    if not isinstance(answer, dict):
        return "the answer is not a JSON object"
    if answer.get("pages") != pages:
        return "the answer names pages %r, and the packet holds pages %r" % (answer.get("pages"), pages)
    saw = answer.get("saw")
    bare = is_text(saw) and re.sub(r"[.!?\s]+$", "", saw.strip().lower()) in vr.BARE_VERDICT_RESULTS
    if not is_text(saw) or bare or len(saw.split()) < SAW_MIN_WORDS:
        return "\"saw\" is %r, not a sentence about what the page shows" % (saw,)
    if not isinstance(answer.get("observations"), list):
        return "\"observations\" is not a list"
    for number, row in enumerate(answer["observations"], 1):
        if not isinstance(row, dict):
            return "observation %d is not an object" % number
        if row.get("kind") not in KINDS:
            return "observation %d has the unknown kind %r" % (number, row.get("kind"))
        if type(row.get("page")) is not int or row["page"] not in pages:
            return "observation %d is on page %r, which the packet does not hold" % (number, row.get("page"))
        blank = [field for field in TEXT_FIELDS if not is_text(row.get(field))]
        if blank:
            return "observation %d has no %s" % (number, ", ".join(blank))
        if row.get("severity") not in SEVERITIES or row.get("confidence") not in CONFIDENCES:
            return ("observation %d has severity %r and confidence %r; the sets are %s and %s"
                    % (number, row.get("severity"), row.get("confidence"), "/".join(SEVERITIES), "/".join(CONFIDENCES)))
    return None


def last_call(events_dir, packet_id):
    """(provenance, the dispatcher's stop reason) of the last call recorded for a packet; (None, None) without a call."""
    for suffix in ATTEMPT_SUFFIXES:
        provenance_file = events_dir / packet_id / (packet_id + suffix + ".provenance.json")
        if provenance_file.is_file():
            reason_file = provenance_file.with_name(packet_id + suffix + ".invalid-reason.txt")
            reason = " ".join(reason_file.read_text(encoding="utf-8").split()) if reason_file.is_file() else None
            return load_json(provenance_file), reason
    return None, None


def read_packet(packet_file, pages, events_dir):
    """One packet with what the checker left: id, pages, answer, provenance, and `failure` when it cannot be used."""
    packet_id = packet_file.name[:-len(".packet.json")]
    packet = load_json(packet_file)
    numbers = packet.get("pages") if isinstance(packet, dict) else None
    if not isinstance(numbers, list) or not numbers or any(number not in pages for number in numbers):
        raise PageCheckError("%s holds pages that --pages does not." % packet_file)
    provenance, stopped = last_call(events_dir, packet_id)
    entry = {"id": packet_id, "pages": numbers, "answer": None, "provenance": provenance, "failure": None}
    answer_file = packet_file.with_name(packet_id + ".answer.json")
    if not answer_file.is_file():
        entry["failure"] = ("No call was recorded for this packet." if provenance is None
                            else stopped or "The checker's call left no accepted answer.")
        return entry
    if provenance is None:
        entry["failure"] = ("An answer file exists, but no provenance file records the call, so nothing shows which "
                            "images the checker was sent.")
        return entry
    sent = [image.get("sha256") for image in provenance.get("images") or [] if isinstance(image, dict)]
    if provenance.get("packet_sha256") != sha256_file(packet_file):
        entry["failure"] = "The recorded call was made with another packet than %s." % packet_file.name
    elif sent != [pages[number]["sha256"] for number in numbers]:
        entry["failure"] = ("The checker did not see these pages: the images sent with the call are not the page images "
                            "of pages.json (sent sha256: %s)." % (", ".join(str(digest)[:12] for digest in sent) or "none"))
    else:
        answer = load_json(answer_file)
        problem = answer_error(answer, numbers)
        if problem:
            entry["failure"] = "The checker's answer was not accepted: %s." % problem
        else:
            entry["answer"] = answer
    return entry


def page_words(numbers):
    return ("page %d" % numbers[0] if len(numbers) == 1 else "pages " + ", ".join(str(number) for number in numbers))


def packet_receipt(entry, record, pages, source, maker, batch_tool, observation_ids):
    """The review receipt of one packet. `observation_ids` is {page: [ids]} for an accepted answer."""
    receipt = {"schema_version": 1, "target": "%s: %s" % (source, page_words(entry["pages"])),
               "input_revision": input_revision(record), "role": "visual_checker",
               "maker_tool": maker["tool"], "maker_model": maker["model"], "maker_family": maker["family"]}
    if entry["failure"] is not None:
        ran = entry["provenance"] is not None
        receipt.update(fr.ran_fields(entry["provenance"]) if ran else fr.not_ran_fields(batch_tool))
        receipt.update({
            "run_status": "failed" if ran else "skipped", "evidence_checked": [], "verdict": "not_assessed",
            "reason": entry["failure"],
            "next_action": "Write the packets again into a new directory with page_check.py packets, run this packet's "
                           "line of commands.txt, then collect into new files."})
        return receipt
    saw = " ".join(entry["answer"]["saw"].split())
    if len(saw) > SAW_CHARS:
        saw = saw[:SAW_CHARS].rstrip() + " [...]"
    raised = [name for number in entry["pages"] for name in observation_ids[number]]
    receipt.update(fr.ran_fields(entry["provenance"]))
    receipt.update({
        "run_status": "completed",
        "evidence_checked": [{
            "kind": "render_read",
            "locator": "page %d of %s, image %s sha256:%s" % (number, source, pages[number]["file"], pages[number]["sha256"]),
            "result": "Checker saw: \"%s\" Observations on this page: %d." % (saw, len(observation_ids[number])),
        } for number in entry["pages"]],
        "verdict": "bounded" if raised else "supported"})
    if raised:
        receipt["scope_limit"] = "The checker reported nothing on %s except %s." % (page_words(entry["pages"]), ", ".join(raised))
    return receipt


def collect(args):
    record, pages = load_pages(args.pages)
    packets_dir, events_dir = Path(args.packets), Path(args.events)
    packet_files = sorted(packets_dir.glob("*.packet.json"))
    if not packet_files:
        raise PageCheckError("%s holds no *.packet.json; it is not a directory written by page_check.py packets." % packets_dir)
    entries = [read_packet(packet_file, pages, events_dir) for packet_file in packet_files]
    observations_file = Path(args.out_observations)
    receipt_files = {entry["id"]: Path(args.out_receipts) / (entry["id"] + ".receipt.json") for entry in entries}
    refuse_existing([observations_file, *receipt_files.values()])

    source = record.get("pdf") or "page images in %s" % Path(args.pages).resolve().parent.name
    maker = {"tool": args.maker_tool, "model": args.maker_model, "family": args.maker_family}
    tools = {fr.reviewer_identity(entry["provenance"])[0] for entry in entries if entry["provenance"] is not None}
    batch_tool = tools.pop() if len(tools) == 1 else "unknown"
    observations, receipts = [], {}
    for entry in entries:
        ids = {number: [] for number in entry["pages"]}
        for row in (entry["answer"] or {}).get("observations", []):
            name = "PG-%d-%d" % (row["page"], len(ids[row["page"]]) + 1)
            ids[row["page"]].append(name)
            observations.append(dict(row, id=name, pdf_sha256=record.get("pdf_sha256"),
                                     image_sha256=pages[row["page"]]["sha256"], packet_id=entry["id"]))
        receipts[entry["id"]] = packet_receipt(entry, record, pages, source, maker, batch_tool, ids)

    schema = json.loads(vr.SCHEMA.read_text(encoding="utf-8"))
    errors = []
    for packet_id, receipt in receipts.items():
        gate = argparse.Namespace(target=receipt["target"], input_revision=receipt["input_revision"], role="visual_checker",
                                  require_independent=False, require_supported=False)
        answer = vr.check(receipt, schema, gate)
        errors += ["receipt %s: %s" % (packet_id, message) for message in answer["errors"] + answer["gate_errors"]]
    if errors:
        raise PageCheckError("Nothing was written; the receipt validator rejects the records:\n  " + "\n  ".join(errors))

    write_json_new(observations_file, observations)
    for packet_id, receipt in receipts.items():
        write_json_new(receipt_files[packet_id], receipt)
    failed = [entry for entry in entries if entry["failure"] is not None]
    print("%d observation(s) from %d of %d packet(s) -> %s"
          % (len(observations), len(entries) - len(failed), len(entries), observations_file))
    for entry in entries:
        receipt = receipts[entry["id"]]
        print("  %s  %s  verdict=%s  %s" % (entry["id"], receipt["run_status"], receipt["verdict"], receipt_files[entry["id"]]))
        if entry["failure"] is not None:
            print("    failed packet: %s" % entry["failure"])
    return 0


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def build_parser():
    parser = fr.Parser(prog="page_check.py", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True, parser_class=fr.Parser)

    render_cmd = commands.add_parser(
        "render", help="Render the pages of a PDF to PNG files and write pages.json.",
        description="Run pdftoppm into an empty --out-dir and write DIR/pages.json: the PDF's name and sha256, and each "
                    "page's number, file, sha256 and size. With --images, index page images rendered some other way.")
    render_cmd.add_argument("--pdf", help="The compiled PDF. With --images it is only hashed, so that receipts can name it.")
    render_cmd.add_argument("--out-dir", metavar="DIR", help="Empty or new directory for the page images and pages.json.")
    render_cmd.add_argument("--dpi", type=int, help="Resolution passed to pdftoppm (default 110).")
    render_cmd.add_argument("--pages", metavar="1-12", help="One page or a range; default every page.")
    render_cmd.add_argument("--images", metavar="DIR",
                            help="Instead of rendering: a directory of page images (%s) whose names end in the page "
                                 "number. pages.json is written into it." % ", ".join(IMAGE_SUFFIXES))

    facts_cmd = commands.add_parser(
        "facts", help="Measure what needs no model: page count, fonts, overfull boxes.",
        description="Write a facts file: one {check, status, detail} row per measured item, with status ok, flag, or "
                    "not_checked. A program that is absent gives not_checked with the reason.")
    facts_cmd.add_argument("--pdf", required=True)
    facts_cmd.add_argument("--out", required=True, help="facts.json to write.")
    facts_cmd.add_argument("--latex-log", metavar="FILE", help="The LaTeX log of the build, read for overfull hboxes.")
    facts_cmd.add_argument("--page-limit", type=int, metavar="N", help="Flag a PDF with more than N pages.")

    packets_cmd = commands.add_parser(
        "packets", help="Write one packet per page and the dispatch commands.",
        description="Write <id>.packet.json per page (or per run of consecutive pages) and commands.txt: one "
                    "dispatch_reader.py visual line per packet. Replace %s in each line with the runtime and model "
                    "options. The lines are independent and can run in parallel." % RUNTIME_PLACEHOLDER)
    packets_cmd.add_argument("--pages", required=True, metavar="DIR/pages.json")
    packets_cmd.add_argument("--out-dir", required=True, metavar="DIR2", help="Empty or new directory.")
    packets_cmd.add_argument("--brief", metavar="FILE",
                             help="Text for the checker, copied into every packet as given: the approved reader question, "
                                  "the target column width, fixed terms, or an exemplar's layout notes.")
    packets_cmd.add_argument("--pages-per-call", type=int, choices=(1, 2), default=1)

    collect_cmd = commands.add_parser(
        "collect", help="Write the observations and one review receipt per packet from the checker's answers.",
        description="Read each packet's answer and the provenance of its call. An answer is used only when it has the "
                    "fixed shape and the call's provenance shows that the packet's page images were sent. Any other "
                    "packet is reported as failed and gets a not_assessed receipt. The receipts are checked with the "
                    "suite's validator first; nothing is written if it rejects one.")
    collect_cmd.add_argument("--pages", required=True, metavar="DIR/pages.json")
    collect_cmd.add_argument("--packets", required=True, metavar="DIR2", help="The directory packets wrote.")
    collect_cmd.add_argument("--events", required=True, metavar="DIR",
                             help="The events directory of the commands: DIR2/events unless the lines were edited.")
    collect_cmd.add_argument("--maker-tool", required=True, help="Tool that produced the PDF's content, for the receipts.")
    collect_cmd.add_argument("--maker-model", required=True, help="Model that produced it, or 'unknown'.")
    collect_cmd.add_argument("--maker-family", required=True, choices=("gpt", "claude", "gemini", "other", "unknown"))
    collect_cmd.add_argument("--out-observations", required=True, metavar="FILE", help="observations.json to write.")
    collect_cmd.add_argument("--out-receipts", required=True, metavar="DIR", help="Directory for the receipt files.")
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        return {"render": render, "facts": facts, "packets": packets, "collect": collect}[args.command](args)
    except (PageCheckError, fr.FirstReadingError) as exc:
        sys.stderr.write("page_check: error: %s\n" % exc)
    except (OSError, UnicodeError, ValueError) as exc:
        sys.stderr.write("page_check: error: %s: %s\n" % (type(exc).__name__, exc))
    return 2


if __name__ == "__main__":
    sys.exit(main())
