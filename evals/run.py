#!/usr/bin/env python3
"""Run the page check or the contract reading check on planted material and score the result.

  run.py layout    --model M [--runtime claude|codex|http] [--config FILE] [--out DIR]
                   [--repeats K] [--jobs J] [--defects all|none|L01,L03] [--dpi 110]
  run.py contracts --model M [--runtime claude|codex|http] [--config FILE] [--out DIR]
                   [--repeats K] [--jobs J] [--defects all|none|K01,K03]
  run.py rescore   DIR

layout plants the chosen defects in evals/layout/paper.tex, compiles it, and runs the
suite's page_check.py (render, packets, the dispatch lines of commands.txt, collect).
A planted defect is found when an observation is on its page, carries one of its
accepted kinds, and names one of its terms in "where" or "what". It needs pdflatex
and pdftoppm.

contracts plants the chosen defects in evals/contracts/manuscript.md and runs the
suite's first_reading.py with the Paragraph Contracts (index, plan --contracts, the
dispatcher's prefix-batch, collect). A planted defect is found when the quote of an
issue or of a cannot-place entry overlaps one of its key spans and the reader's words
match one of its asks. The keys of the defects that were not planted are matched the
same way, so a run shows how often a key matches where nothing is wrong.

rescore scores the saved answers of an earlier contracts run again with the current
defects.json and writes DIR/results.rescored.json. It calls no model.

The suite's scripts run as subprocesses of this interpreter with -I -B, as a user
would run them. --runtime, --model and --config go to the dispatcher unchanged; there
is no default model. Every file is written under --out (default evals/out/<set>-<time>,
which git ignores). DIR/results.json holds each repeat and the sums over complete
repeats; a repeat with a failed call is listed and not counted.

Exit codes: 0 scored, 1 no score (every call failed, or a step of the suite failed),
2 usage or input error.
"""

import argparse
import datetime
import json
import re
import shlex
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
REVIEW = HERE.parent / "fu-research-suite/skills/grounded-review-and-polish"
PAGE_CHECK = REVIEW / "scripts/page_check.py"
FIRST_READING = REVIEW / "scripts/first_reading.py"
DISPATCH = REVIEW / "vendor/review-academic-writing/scripts/dispatch_reader.py"
CONTRACTS_DIR = HERE / "contracts/contracts"
PROFILE = HERE / "contracts/reader-profile.json"
for folder in (HERE / "layout", HERE / "contracts"):
    sys.path.insert(0, str(folder))
import plant_contracts  # noqa: E402
import plant_layout  # noqa: E402

PYTHON = [sys.executable, "-I", "-B"]
RUNTIME_PLACEHOLDER = "RUNTIME_AND_MODEL"
# The receipts name who made the text under review; here a script did.
MAKER = ["--maker-model", "unknown", "--maker-family", "unknown"]
OBSERVATION_FIELDS = ("id", "page", "kind", "where", "what", "reader_consequence", "severity", "confidence")
LOCATION = re.compile(r"(\S+), lines? [0-9-]+(?:; reader quoted: \"(.*)\")?", re.S)
NOTE = ("Recall on planted defects and reports on controls of one invented text. It does not show that findings "
        "on a real manuscript are right.")


class EvalError(Exception):
    """A step failed after the arguments were accepted; there is no score."""


class UsageError(Exception):
    pass


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def write_json(path, value):
    with open(path, "x", encoding="utf-8") as handle:
        json.dump(value, handle, indent=2, ensure_ascii=False)
        handle.write("\n")


def suite(script, *argv, accept=(0,)):
    """Run one of the suite's scripts; return its exit code, or raise with what it printed."""
    done = subprocess.run(PYTHON + [str(script)] + [str(a) for a in argv], capture_output=True, text=True, errors="replace")
    if done.returncode not in accept:
        raise EvalError("%s %s failed (exit %d):\n%s" % (Path(script).name, argv[0], done.returncode,
                                                        (done.stderr or done.stdout).strip()[-2000:]))
    return done.returncode


def runtime_args(args):
    """The options every dispatcher call gets, as the user gave them."""
    options = ["--model", args.model]
    if args.runtime:
        options = ["--runtime", args.runtime] + options
    if args.config:
        options += ["--config", str(Path(args.config).resolve())]
    return options


def out_dir(args, name):
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    path = Path(args.out).resolve() if args.out else HERE / "out" / ("%s-%s" % (name, stamp))
    if path.exists() and (not path.is_dir() or any(path.iterdir())):
        raise UsageError("--out %s is not an empty directory; choose a new one." % path)
    path.mkdir(parents=True, exist_ok=True)
    return path


def dispatcher_totals(summaries):
    """Calls, seconds and cost summed over the dispatcher's summary files."""
    totals = [read_json(path)["totals"] for path in summaries]
    return {"calls": sum(t["calls"] for t in totals), "seconds": round(sum(t["seconds"] for t in totals), 1),
            "cost_usd": round(sum(t["cost_usd"] for t in totals), 5)}


def sum_repeats(repeats, planted_ids, listed):
    """Sums over the complete repeats. `listed` names the per-repeat lists whose lengths are added up."""
    complete = [repeat for repeat in repeats if repeat["complete"]]
    summed = {"repeats": len(repeats), "complete_repeats": len(complete),
              "incomplete_repeats": [repeat["repeat"] for repeat in repeats if not repeat["complete"]],
              "planted": len(planted_ids),
              "found_in_repeats": {name: sum(1 for repeat in complete if name in repeat["found"]) for name in planted_ids}}
    summed["found"] = sum(summed["found_in_repeats"].values())
    summed["possible"] = len(planted_ids) * len(complete)
    for field in listed:
        summed[field] = sum(repeat[field] if isinstance(repeat[field], int) else len(repeat[field]) for repeat in complete)
    # A failed call was still made and paid for, so these three cover every repeat.
    for field in ("calls", "seconds", "cost_usd"):
        summed[field] = round(sum(repeat[field] for repeat in repeats), 5)
    return summed


def print_table(name, args, rows, summed, lines, results_file):
    print("%s: %d planted defect(s), %d of %d repeat(s) complete, model %s"
          % (name, summed["planted"], summed["complete_repeats"], summed["repeats"], args.model))
    for row in rows:
        print("  " + row)
    for label, field in lines:
        print("  %s: %d" % (label, summed[field]))
    if summed["incomplete_repeats"]:
        print("  not counted, a call failed: repeat %s" % ", ".join(str(n) for n in summed["incomplete_repeats"]))
    print("  %d call(s), %s s, %s USD" % (summed["calls"], summed["seconds"], summed["cost_usd"]))
    print("  %s" % NOTE)
    print("results -> %s" % results_file)


def finish(name, args, out, key, repeats, listed, rows_of, lines, results_name="results.json", extra=None):
    """Write the results file and print the table; refuse when no call of any repeat gave an answer."""
    if not any(repeat["answered"] for repeat in repeats):
        raise EvalError("Every call failed, so there is no score. First failure: %s\nThe calls' files are under %s."
                        % (repeats[0]["first_failure"], out))
    planted_ids = [row["id"] for row in key["planted"]]
    summed = sum_repeats(repeats, planted_ids, listed)
    summed.update(extra(repeats) if extra else {})
    results = {"set": name, "model": args.model, "runtime": args.runtime, "defects": args.defects, "key": key,
               "repeats": repeats, "summed": summed, "note": NOTE}
    write_json(out / results_name, results)
    print_table(name, args, rows_of(summed), summed, lines, out / results_name)
    return 0


# ---------------------------------------------------------------------------
# layout
# ---------------------------------------------------------------------------

def observation_finds(defect, row):
    """True when a page observation is on the defect's page, of an accepted kind, and names one of its terms."""
    text = ("%s %s" % (row["where"], row["what"])).lower()
    return (row["page"] == defect["page"] and row["kind"] in defect["accept_kinds"]
            and any(term in text for term in defect["terms"]))


def score_layout(key, observations):
    """One repeat's score: each planted defect found or missed, and where the other observations fell."""
    shown = [{field: row[field] for field in OBSERVATION_FIELDS} for row in observations]
    defects = [{"id": defect["id"], "kind": defect["kind"], "page": defect["page"],
                "by": [row["id"] for row in shown if observation_finds(defect, row)]} for defect in key["planted"]]
    counted = {name for defect in defects for name in defect["by"]}
    clean = set(key["clean_pages"])
    controls = []
    for control in key.get("controls", []):
        for row in shown:
            if any(term in ("%s %s" % (row["where"], row["what"])).lower() for term in control["terms"]):
                controls.append({"control": control["id"], "observation": row["id"]})
    return {"found": [defect["id"] for defect in defects if defect["by"]],
            "missed": [defect["id"] for defect in defects if not defect["by"]],
            "defects": defects,
            "reported_on_clean_pages": [row for row in shown if row["page"] in clean],
            "other_on_planted_pages": [row for row in shown if row["page"] not in clean and row["id"] not in counted],
            "naming_a_control": controls}


def dispatch_line(line, options):
    """Run one line of commands.txt with the placeholder replaced; return (exit code, what it printed last)."""
    parts = shlex.split(line)
    if parts[0] != "python3" or parts[-1] != RUNTIME_PLACEHOLDER:
        raise EvalError("commands.txt has a line this harness does not know how to run: %s" % line[:200])
    done = subprocess.run(PYTHON + parts[1:-1] + options, capture_output=True, text=True, errors="replace")
    return done.returncode, (done.stderr or done.stdout).strip()[-600:]


def layout_repeat(number, out, key, pages_file, args):
    rep = out / ("repeat-%02d" % number)
    packets = rep / "packets"
    suite(PAGE_CHECK, "packets", "--pages", pages_file, "--out-dir", packets)
    lines = (packets / "commands.txt").read_text(encoding="utf-8").splitlines()
    options = runtime_args(args)
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        outcomes = list(pool.map(lambda line: dispatch_line(line, options), lines))
    suite(PAGE_CHECK, "collect", "--pages", pages_file, "--packets", packets, "--events", packets / "events",
          "--maker-tool", "pdflatex", *MAKER, "--out-observations", rep / "observations.json", "--out-receipts", rep / "receipts")
    receipts = {path.name.split(".")[0]: read_json(path) for path in sorted((rep / "receipts").glob("*.receipt.json"))}
    failed = [name for name, receipt in receipts.items() if receipt["run_status"] != "completed"]
    result = {"repeat": number, "dir": str(rep), "complete": not failed, "packets": len(receipts), "failed_packets": failed,
              "answered": len(receipts) - len(failed),
              "first_failure": next((receipts[name]["reason"] for name in failed), None)
                               or next((text for code, text in outcomes if code != 0), None)}
    result.update(dispatcher_totals(sorted((packets / "events").glob("*/summary*.json"))))
    result.update(score_layout(key, read_json(rep / "observations.json")))
    return result


def run_layout(args):
    for program in ("pdflatex", "pdftoppm"):
        if shutil.which(program) is None:
            raise UsageError("The layout set needs %s on PATH; it was not found." % program)
    out = out_dir(args, "layout")
    key = plant_layout.plant(args.defects, out / "build")
    suite(PAGE_CHECK, "render", "--pdf", out / "build/paper.pdf", "--out-dir", out / "pages", "--dpi", args.dpi)
    repeats = [layout_repeat(number, out, key, out / "pages/pages.json", args) for number in range(1, args.repeats + 1)]

    def rows(summed):
        return ["%-4s %-19s page %-2d found in %d of %d" % (d["id"], d["kind"], d["page"], summed["found_in_repeats"][d["id"]],
                                                           summed["complete_repeats"]) for d in key["planted"]]
    return finish("layout", args, out, key, repeats,
                  ("reported_on_clean_pages", "other_on_planted_pages", "naming_a_control"), rows,
                  (("observations reported on clean pages", "reported_on_clean_pages"),
                   ("other observations on planted pages", "other_on_planted_pages"),
                   ("observations that name a control", "naming_a_control")))


# ---------------------------------------------------------------------------
# contracts
# ---------------------------------------------------------------------------

def block_map(index, openings):
    """{contract id: block id} for first_reading.py plan --map, from each contract paragraph's opening words."""
    mapping = {}
    for name, opening in openings.items():
        blocks = [block["block_id"] for block in index["blocks"] if block["text"].startswith(opening)]
        if len(blocks) != 1:
            raise EvalError("%d blocks of the index start with the opening of %s; it must name exactly one."
                            % (len(blocks), name))
        mapping[name] = blocks[0]
    return mapping


def overlaps(block_text, quote, span):
    """The rule of the reader engine's planted.py: the first occurrences of the two strings in the block share a character."""
    start, wanted = block_text.find(quote), block_text.find(span)
    return start >= 0 and wanted >= 0 and start < wanted + len(span) and wanted < start + len(quote)


def raised_rows(findings, leads):
    """What the readers raised, in one shape: id, source, plan_id, block_id, quote, text."""
    rows = []
    for finding in findings:
        place = LOCATION.fullmatch(finding["location"])
        plan = re.fullmatch(r"FR-(.+)-[0-9]+", finding["id"])
        if place is None or plan is None:
            raise EvalError("Finding %s has an id or a location this harness cannot read: %r"
                            % (finding.get("id"), finding.get("location")))
        rows.append({"id": finding["id"], "source": "issue", "plan_id": plan.group(1), "block_id": place.group(1),
                     "quote": place.group(2) or finding["exact_quote"], "text": finding["researcher_question"]})
    counts = {}
    for lead in leads:
        counts[lead["plan_id"]] = counts.get(lead["plan_id"], 0) + 1
        rows.append({"id": "CP-%s-%d" % (lead["plan_id"], counts[lead["plan_id"]]), "source": "cannot_place",
                     "plan_id": lead["plan_id"], "block_id": lead["anchor"]["block_id"], "quote": lead["anchor"]["quote"],
                     "text": lead["note"]})
    return rows


def key_matches(defect, block_id, block_text, rows):
    """The rows that quote one of the defect's spans in its paragraph and say one of its asks."""
    asks = [re.compile(ask, re.I) for ask in defect["asks"]]
    return [row for row in rows if row["block_id"] == block_id
            and any(overlaps(block_text, row["quote"], span) for span in defect["spans"])
            and any(ask.search(row["text"]) for ask in asks)]


def score_contracts(key, index, mapping, plan, findings, leads):
    """One repeat's score: each planted defect found or missed and at which checkpoint, and what else was raised.

    A checkpoint is "exit" when it is the exit of the broken contract's own paragraph, "entry" when it is
    its entry, and "later" for any other checkpoint, which saw the paragraph on the way to a later stop.
    The key of a defect that was not planted is matched the same way; its rows stay in the control lists.
    """
    blocks = {block["block_id"]: block["text"] for block in index["blocks"]}
    roles = {entry["id"]: {role["id"]: role["at"] for role in entry.get("contract", [])} for entry in plan}
    paragraph_of = {block_id: name for name, block_id in mapping.items()}
    rows = raised_rows(findings, leads)
    counted, defects = set(), []
    for defect in key["planted"]:
        block_id = mapping[defect["contract"]]
        hits = key_matches(defect, block_id, blocks[block_id], rows)
        counted.update(row["id"] for row in hits)
        by = [{"id": row["id"], "source": row["source"], "plan_id": row["plan_id"],
               "checkpoint": roles.get(row["plan_id"], {}).get(defect["contract"], "later")} for row in hits]
        defects.append({"id": defect["id"], "contract": defect["contract"], "block_id": block_id, "by": by,
                        "found_at": sorted({hit["checkpoint"] for hit in by})})
    rest = [dict(row, contract=paragraph_of.get(row["block_id"])) for row in rows if row["id"] not in counted]
    controls = set(key["controls"])
    on_control = [row for row in rest if row["contract"] in controls]
    elsewhere = [row for row in rest if row["contract"] not in controls]
    return {"found": [defect["id"] for defect in defects if defect["by"]],
            "missed": [defect["id"] for defect in defects if not defect["by"]],
            "defects": defects,
            "matched_where_not_planted": {
                defect["id"]: [row["id"] for row in key_matches(defect, mapping[defect["contract"]],
                                                                blocks[mapping[defect["contract"]]], rows)]
                for defect in key.get("not_planted", [])},
            "raised_on_control": on_control, "raised_elsewhere": elsewhere,
            "issues": sum(1 for row in rows if row["source"] == "issue"),
            "cannot_place": sum(1 for row in rows if row["source"] == "cannot_place")}


def contracts_repeat(number, out, key, index, mapping, plan, args):
    rep = out / ("repeat-%02d" % number)
    events = rep / "events"
    rep.mkdir()
    done = subprocess.run(PYTHON + [str(DISPATCH), "prefix-batch", "--plan", str(out / "plan.json"), "--profile", str(PROFILE),
                                    "--index", str(out / "index.json"), "--events", str(events), "--jobs", str(args.jobs)]
                          + runtime_args(args), capture_output=True, text=True, errors="replace")
    batch_file = events / "prefix-batch.json"
    result = {"repeat": number, "dir": str(rep), "complete": False, "checkpoints": len(plan), "failed_checkpoints": [],
              "answered": 0, "first_failure": (done.stderr or done.stdout).strip()[-600:], "calls": 0, "seconds": 0, "cost_usd": 0,
              "found": [], "missed": [], "defects": [], "matched_where_not_planted": {}, "raised_on_control": [],
              "raised_elsewhere": [], "issues": 0, "cannot_place": 0}
    if not batch_file.is_file():
        result["failed_checkpoints"] = [entry["id"] for entry in plan]
        return result
    entries = read_json(batch_file)["entries"]
    failed = [entry["plan_id"] for entry in entries if entry["status"] not in ("ok", "kept")]
    suite(FIRST_READING, "collect", "--index", out / "index.json", "--events", events,
          "--manuscript", out / "build/manuscript.md", "--maker-tool", "plant_contracts.py", *MAKER,
          "--out-findings", rep / "findings.json", "--out-receipts", rep / "receipts",
          "--plan", out / "plan.json", "--contracts", CONTRACTS_DIR)
    result.update({"complete": not failed, "failed_checkpoints": failed, "answered": len(entries) - len(failed),
                   "first_failure": next((entry["outcome"] for entry in entries if entry["plan_id"] in failed), None)})
    result.update(dispatcher_totals(sorted(events.glob("summary*.json"))))
    result.update(score_contracts(key, index, mapping, plan, read_json(rep / "findings.json"),
                                  read_json(rep / "findings.cannot-place.json")))
    return result


def finish_contracts(args, out, key, mapping, repeats, results_name="results.json"):
    def not_planted(repeats):
        complete = [repeat for repeat in repeats if repeat["complete"]]
        return {"matched_where_not_planted_in_repeats": {
            defect["id"]: sum(1 for repeat in complete if repeat["matched_where_not_planted"].get(defect["id"]))
            for defect in key["not_planted"]}}

    def rows(summed):
        complete = [repeat for repeat in repeats if repeat["complete"]]
        table = []
        for defect in key["planted"]:
            places = sorted({place for repeat in complete for row in repeat["defects"] if row["id"] == defect["id"]
                             for place in row["found_at"]})
            table.append("%-4s breaks %-10s found in %d of %d%s"
                         % (defect["id"], defect["contract"], summed["found_in_repeats"][defect["id"]],
                            summed["complete_repeats"], "  at: " + ", ".join(places) if places else ""))
        for defect in key["not_planted"]:
            table.append("%-4s not planted       its key matched in %d of %d"
                         % (defect["id"], summed["matched_where_not_planted_in_repeats"][defect["id"]],
                            summed["complete_repeats"]))
        return table
    return finish("contracts", args, out, dict(key, blocks=mapping), repeats,
                  ("raised_on_control", "raised_elsewhere", "issues", "cannot_place"), rows,
                  (("issues raised, in all", "issues"), ("cannot-place entries, in all", "cannot_place"),
                   ("of both, inside a control contract's paragraph and matching no planted key", "raised_on_control"),
                   ("of both, elsewhere and matching no planted key", "raised_elsewhere")),
                  results_name, not_planted)


def run_contracts(args):
    out = out_dir(args, "contracts")
    key = plant_contracts.plant(args.defects, out / "build")
    suite(FIRST_READING, "index", "--manuscript", out / "build/manuscript.md", "--out", out / "index.json")
    index = read_json(out / "index.json")
    mapping = block_map(index, key["contracts"])
    write_json(out / "map.json", mapping)
    suite(FIRST_READING, "plan", "--index", out / "index.json", "--out", out / "plan.json",
          "--contracts", CONTRACTS_DIR, "--map", out / "map.json")
    plan = read_json(out / "plan.json")
    repeats = [contracts_repeat(number, out, key, index, mapping, plan, args) for number in range(1, args.repeats + 1)]
    return finish_contracts(args, out, key, mapping, repeats)


def run_rescore(args):
    """Score the saved answers of a contracts run again with the current defects.json; no call is made."""
    out = Path(args.dir).resolve()
    try:
        old = read_json(out / "results.json")
        built = (out / "build/manuscript.md").read_bytes()
        index, mapping, plan = (read_json(out / name) for name in ("index.json", "map.json", "plan.json"))
    except (OSError, ValueError) as exc:
        raise UsageError("%s is not the directory of a finished run: %s" % (out, exc))
    if old.get("set") != "contracts":
        raise UsageError("%s holds a %s run; only a contracts run can be scored again." % (out, old.get("set")))
    text, key = plant_contracts.planted_text(old["defects"])
    if text.encode("utf-8") != built:
        raise EvalError("The manuscript of this run is not what the current defects.json and manuscript.md give for "
                        "--defects %s, so the current key does not describe it." % old["defects"])
    repeats = []
    for repeat in old["repeats"]:
        rep = out / ("repeat-%02d" % repeat["repeat"])
        if (rep / "findings.json").is_file():
            repeat = dict(repeat, **score_contracts(key, index, mapping, plan, read_json(rep / "findings.json"),
                                                    read_json(rep / "findings.cannot-place.json")))
        repeats.append(repeat)
    target = out / "results.rescored.json"
    if target.exists():
        target.unlink()
    return finish_contracts(argparse.Namespace(model=old["model"], runtime=old["runtime"], defects=old["defects"]),
                            out, key, mapping, repeats, target.name)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def positive(text):
    value = int(text)
    if value < 1:
        raise argparse.ArgumentTypeError("must be 1 or more")
    return value


def build_parser():
    parser = argparse.ArgumentParser(prog="run.py", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    for name, ids, summary in (("layout", "L01,L03", "Plant layout defects, run the page check, and score its observations."),
                               ("contracts", "K01,K03", "Plant contract defects, run the contract reading check, and score it.")):
        command = commands.add_parser(name, help=summary, description=summary)
        command.add_argument("--model", required=True, help="Model name for the dispatcher. There is no default.")
        command.add_argument("--runtime", choices=("claude", "codex", "http"),
                             help="Passed to the dispatcher; without it the dispatcher uses claude.")
        command.add_argument("--config", metavar="FILE", help="With --runtime http: the dispatcher's endpoint config.")
        command.add_argument("--out", metavar="DIR", help="Empty or new directory (default evals/out/%s-<time>)." % name)
        command.add_argument("--repeats", type=positive, default=1, metavar="K", help="Runs of the whole check (default 1).")
        command.add_argument("--jobs", type=positive, default=4, metavar="J", help="Calls at the same time (default 4).")
        command.add_argument("--defects", default="all", metavar="all|none|%s" % ids,
                             help="Which defects to plant (default all). none runs the check on the clean text.")
        if name == "layout":
            command.add_argument("--dpi", type=positive, default=110, help="Resolution of the page images (default 110).")
    summary = "Score the saved answers of a contracts run again with the current defects.json. Calls no model."
    rescore = commands.add_parser("rescore", help=summary, description=summary)
    rescore.add_argument("dir", metavar="DIR", help="The --out directory of a finished contracts run.")
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        return {"layout": run_layout, "contracts": run_contracts, "rescore": run_rescore}[args.command](args)
    except (UsageError, plant_layout.PlantError, plant_contracts.PlantError) as exc:
        sys.stderr.write("run: error: %s\n" % exc)
        return 2
    except EvalError as exc:
        sys.stderr.write("run: no score: %s\n" % exc)
        return 1


if __name__ == "__main__":
    sys.exit(main())
