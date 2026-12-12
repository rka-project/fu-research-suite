#!/usr/bin/env python3
"""Plan a first-reading check and turn the readers' answers into suite records.

A first-reading reader is shown the manuscript only up to a chosen point and reports
what it cannot follow there. This script prepares the checkpoints and, after the
readers have answered, writes typed findings and review receipts. It calls no model
and opens no network connection. The readers are called by the pinned script
../vendor/review-academic-writing/scripts/dispatch_reader.py.

  first_reading.py index   --manuscript FILE --out index.json
  first_reading.py plan    --index index.json --out plan.json
                           (--section-ends [--max-level N] | --after-words N [N ...] |
                            --through-block B0007 [B0012 ...] |
                            --contracts PATH --map MAP.json [--include-unapproved])
  dispatch_reader.py prefix-batch --plan plan.json --profile PROFILE --index index.json
                           --events DIR --runtime ... --model ...
  first_reading.py collect --index index.json --events DIR --manuscript FILE
                           --maker-tool T --maker-model M --maker-family F
                           --out-findings findings.json --out-receipts DIR
                           [--plan plan.json --contracts PATH]

A block is a run of nonblank lines. Section ends are found from Markdown headings.
A LaTeX \\section is not a Markdown heading, so on LaTeX source --section-ends gives
one checkpoint at the end of the text; use --after-words or --through-block there.

--contracts plans from the Authoring IR's Paragraph Contracts: one reader stops just
before each contract's paragraph and one at its end. PATH is a contracts directory or
a bundle.json whose "contracts" is a list of contract records. MAP.json names the
index block of each contract's paragraph: {"<contract id>": "<block id>"}. With
--plan and --contracts, collect also writes <findings stem>.contract-sheet.json, which
lays each contract beside what the readers understood at its entry and exit. The
comparison is left to the coordinator: the script fills no verdict.

No command replaces an existing file.
Exit codes: 0 done, 2 input or usage error; nothing is written after an error.
"""

import argparse
import json
import os
import re
import sys
from pathlib import Path

sys.dont_write_bytecode = True
SCRIPT_DIR = Path(__file__).resolve().parent
SUITE = SCRIPT_DIR.parents[2]
for folder in (SCRIPT_DIR, SCRIPT_DIR.parent / "vendor/review-academic-writing/scripts",
               SUITE / "skills/research-orchestrator/scripts"):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))
import review_packets as rp  # noqa: E402
import validate_findings as vf  # noqa: E402
import validate_review_receipt as vr  # noqa: E402
import verify_prose_fidelity as prose  # noqa: E402

FINDING_SCHEMA = SUITE / "resources/finding_schema.json"
PLAN_MODE = "bounded-request"
# Reader category -> (finding category, the layer the coordinator starts routing from).
READER_CATEGORY = {
    "unavailable_prerequisite": ("EXPR-E7", "discourse"),
    "retrieval_burden": ("EXPR-E7", "discourse"),
    "missing_relation": ("OTHER", "discourse"),
    "ambiguous_reference": ("EXPR-E4", "expression"),
    "scope_ambiguity": ("OTHER", "expression"),
    "other": ("OTHER", "expression"),
}
# CRITICAL means a scientific claim is changed or misstated. A reader of a prefix cannot establish that.
SEVERITY = {"critical": "MAJOR", "major": "MAJOR", "minor": "MINOR", "optional": "MINOR"}
UNCERTAINTY = {"high": "low", "medium": "medium", "low": "high"}
NO_REPAIR = ("Unassessed: a first-reading reader proposes no repair. "
             "The coordinator adds the smallest repair, or records No change.")
TOOL_NAMES = {"claude": "claude_code", "codex": "codex", "http": "http_chat_completions"}
UNDERSTANDING_CHARS = 300
CONTRACT_FIELDS = ("entry_knowledge", "reader_question", "takeaway", "hand_off")
CONTRACT_SUFFIXES = (".json", ".yaml", ".yml")
# The rule of the dispatcher's FILE_LABEL for a plan id. Importing dispatch_reader would load its network modules.
PLAN_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]*$")
ROLE_SUFFIX = {"entry": "-in", "exit": "-out"}
UNASSESSED = {"entry_knowledge_held": "unassessed", "takeaway_reached": "unassessed", "note": ""}


class FirstReadingError(Exception):
    pass


def read_text(path):
    with open(path, "r", encoding="utf-8", newline="") as handle:
        return handle.read()


def load_index(path):
    return rp.validate_index(rp.load_json(path))


def word_count(text):
    return len(text.split())


# ---------------------------------------------------------------------------
# plan
# ---------------------------------------------------------------------------

def block_of_word(index, number):
    """The block that holds the `number`th whitespace-separated word of the text."""
    words = list(re.finditer(r"\S+", index["text"]))
    if not 1 <= number <= len(words):
        raise FirstReadingError("--after-words %d: the text has %d words." % (number, len(words)))
    offset = words[number - 1].start()
    return next(b for b in index["blocks"] if b["start_offset"] <= offset < b["end_offset"])


def plan_entry(index, plan_id, block, reason):
    return {
        "id": plan_id,
        "anchor": {"block_id": block["block_id"], "quote": rp.closing_quote(block["text"])},
        "mode": PLAN_MODE,
        "reason": reason,
        "words_seen": word_count(index["text"][:block["end_offset"]]),
    }


def plan_entries(index, prefix, stops):
    """Plan entries for (block, reason) pairs, in the order given."""
    entries = []
    seen = {}
    for number, (block, reason) in enumerate(stops, 1):
        block_id = block["block_id"]
        if block_id in seen:
            raise FirstReadingError(
                "Two checkpoints stop at %s (%s; %s). They would send the same prefix to two readers; give one of them."
                % (block_id, seen[block_id], reason))
        seen[block_id] = reason
        entries.append(plan_entry(index, "%s%02d" % (prefix, number), block, reason))
    return entries


def build_plan(index, section_ends=False, max_level=None, after_words=None, through_blocks=None):
    blocks = {b["block_id"]: b for b in index["blocks"]}
    if section_ends:
        rows = rp.section_ends(index, max_level=max_level)
        if not rows:
            raise FirstReadingError("The text has no body block, so there is no section end to stop at.")
        return plan_entries(index, "S", [
            (blocks[row["block_id"]],
             "end of the text before the first heading" if row["heading"] is None
             else "end of section \"%s\"" % row["heading"])
            for row in rows])
    if after_words:
        return plan_entries(index, "W", [
            (block_of_word(index, number), "end of the block that holds word %d" % number)
            for number in after_words])
    unknown = [name for name in through_blocks if name not in blocks]
    if unknown:
        raise FirstReadingError("--through-block: %s is not a block of the index (%s to %s)."
                                % (", ".join(unknown), index["blocks"][0]["block_id"], index["blocks"][-1]["block_id"]))
    return plan_entries(index, "B", [(blocks[name], "through block %s, named by the caller" % name)
                                     for name in through_blocks])


# ---------------------------------------------------------------------------
# paragraph contracts
# ---------------------------------------------------------------------------

def read_record(path):
    try:
        return json.loads(read_text(path))
    except ValueError:
        raise FirstReadingError("%s is not JSON. Machine-read records are JSON, whatever the extension." % path)


def contract_record(value, source):
    """One Paragraph Contract record of the Authoring IR: id, version, status, and its contract object."""
    if isinstance(value, dict):
        name, version, status, body = (value.get(key) for key in ("id", "version", "status", "contract"))
        if (isinstance(name, str) and name and isinstance(version, int) and not isinstance(version, bool)
                and isinstance(status, str) and isinstance(body, dict)):
            return {"id": name, "version": version, "status": status,
                    "fields": {field: body.get(field) for field in CONTRACT_FIELDS}}
    raise FirstReadingError("%s: a contract record needs a string id, an integer version, a string status, "
                            "and a contract object." % source)


def load_contracts(path):
    """{contract id: record} from a contracts directory (one record per file) or from a bundle.json."""
    path = Path(path)
    if path.is_dir():
        files = sorted(p for p in path.iterdir() if p.is_file() and p.suffix in CONTRACT_SUFFIXES)
        if not files:
            raise FirstReadingError("%s holds no .json, .yaml, or .yml contract file." % path)
        records = [contract_record(read_record(file), str(file)) for file in files]
    else:
        bundle = read_record(path)
        rows = bundle.get("contracts") if isinstance(bundle, dict) else None
        if not isinstance(rows, list) or not rows:
            raise FirstReadingError("%s: a bundle is one JSON object whose \"contracts\" is a list of contract records." % path)
        records = [contract_record(row, "%s: contracts[%d]" % (path, number)) for number, row in enumerate(rows)]
    contracts = {record["id"]: record for record in records}
    if len(contracts) != len(records):
        raise FirstReadingError("%s names one contract id more than once." % path)
    return contracts


def build_contract_plan(index, contracts, mapping, include_unapproved=False):
    """Checkpoints at the entry and the exit of each mapped contract's paragraph.

    Returns (entries, used, skipped): `used` is (record, block id, entry plan id or None,
    exit plan id) per contract in text order, `skipped` is (contract id, why).
    """
    position = {block["block_id"]: number for number, block in enumerate(index["blocks"])}
    if not isinstance(mapping, dict) or not all(isinstance(value, str) for value in mapping.values()):
        raise FirstReadingError("--map must hold one JSON object: {\"<contract id>\": \"<block id>\"}.")
    unknown = [name for name in mapping if name not in contracts]
    if unknown:
        raise FirstReadingError("--map names %s, which --contracts does not hold." % ", ".join(unknown))
    unknown = ["%s (for %s)" % (block_id, name) for name, block_id in mapping.items() if block_id not in position]
    if unknown:
        raise FirstReadingError("--map: %s is not a block of the index (%s to %s)."
                                % (", ".join(unknown), index["blocks"][0]["block_id"], index["blocks"][-1]["block_id"]))
    chosen, skipped = [], []
    for name, record in contracts.items():
        if record["status"] != "approved" and not include_unapproved:
            skipped.append((name, "status %s" % record["status"]))
        elif name not in mapping:
            skipped.append((name, "no entry in the map"))
        else:
            chosen.append(record)
    if not chosen:
        raise FirstReadingError("No contract is both approved and in the map, so there is no checkpoint to plan.")
    unfit = [record["id"] for record in chosen if PLAN_ID.fullmatch(record["id"]) is None]
    if unfit:
        raise FirstReadingError("Contract id %s cannot label a reader's files: a plan id is letters, digits, '_' or '-' only."
                                % ", ".join(repr(name) for name in unfit))
    chosen.sort(key=lambda record: position[mapping[record["id"]]])
    stops = {}
    used = []
    for record in chosen:
        block_id = mapping[record["id"]]
        here = position[block_id]
        roles = stops.setdefault(here, [])
        if any(role["at"] == "exit" for role in roles):
            raise FirstReadingError("The map gives %s to two contracts (%s and %s); one paragraph has one contract."
                                    % (block_id, next(r["id"] for r in roles if r["at"] == "exit"), record["id"]))
        # An exit goes first: it names the entry that a following paragraph's entry shares.
        roles.insert(0, {"id": record["id"], "version": record["version"], "at": "exit"})
        if here > 0:
            stops.setdefault(here - 1, []).append({"id": record["id"], "version": record["version"], "at": "entry"})
        used.append(record)
    entries, plan_ids = [], {}
    for here in sorted(stops):
        roles = stops[here]
        plan_id = roles[0]["id"] + ROLE_SUFFIX[roles[0]["at"]]
        reason = "; ".join("%s the paragraph of contract %s v%d"
                           % ("before" if role["at"] == "entry" else "end of", role["id"], role["version"]) for role in roles)
        entry = plan_entry(index, plan_id, index["blocks"][here], reason)
        entry["contract"] = roles
        entries.append(entry)
        plan_ids.update({(role["id"], role["at"]): plan_id for role in roles})
    return entries, [(record, mapping[record["id"]], plan_ids.get((record["id"], "entry")), plan_ids[(record["id"], "exit")])
                     for record in used], skipped


def contract_checkpoints(plan, contracts, batch_ids):
    """What a contract plan adds to collect: ({plan id: roles}, [(record, block id, entry plan id, exit plan id)]).

    The plan names each contract by id and version; a contract edited since the plan was written is refused.
    """
    if not isinstance(plan, list) or not all(isinstance(e, dict) and isinstance(e.get("id"), str) for e in plan):
        raise FirstReadingError("--plan must hold the JSON array that the plan command wrote.")
    planned = [entry["id"] for entry in plan]
    if sorted(planned) != sorted(batch_ids):
        only_plan = sorted(set(planned) - set(batch_ids))
        only_batch = sorted(set(batch_ids) - set(planned))
        raise FirstReadingError("--plan and prefix-batch.json do not name the same plan ids (only in the plan: %s; only in "
                                "prefix-batch.json: %s). Give the plan that was dispatched."
                                % (", ".join(only_plan) or "none", ", ".join(only_batch) or "none"))
    roles_at, places = {}, {}
    for entry in plan:
        roles = entry.get("contract", [])
        anchor = entry.get("anchor")
        if not isinstance(roles, list) or not isinstance(anchor, dict) or not isinstance(anchor.get("block_id"), str):
            raise FirstReadingError("--plan entry %s: its contract roles or its anchor are malformed." % entry["id"])
        for role in roles:
            if not isinstance(role, dict) or role.get("at") not in ROLE_SUFFIX or (role.get("id"), role["at"]) in places:
                raise FirstReadingError("--plan entry %s: a contract role is malformed or repeated." % entry["id"])
            record = contracts.get(role["id"])
            if record is None or record["version"] != role.get("version"):
                raise FirstReadingError("--plan entry %s tests contract %s v%s, which --contracts does not hold at that "
                                        "version. Plan again from the current contracts."
                                        % (entry["id"], role.get("id"), role.get("version")))
            places[(role["id"], role["at"])] = (entry["id"], anchor["block_id"])
        if roles:
            roles_at[entry["id"]] = roles
    exits = {name: place for (name, at), place in places.items() if at == "exit"}
    missing = sorted({name for name, _ in places} - set(exits))
    if not exits or missing:
        raise FirstReadingError("--plan has no exit checkpoint for %s; it is not a plan written with --contracts."
                                % (", ".join(missing) or "any contract"))
    return roles_at, [(contracts[name], block_id, places.get((name, "entry"), (None,))[0], plan_id)
                      for name, (plan_id, block_id) in exits.items()]


def contract_basis(roles, contract_blocks, anchor_block):
    """basis_id of a finding raised at a contract checkpoint. Of two contracts, the one whose paragraph holds the anchor."""
    in_paragraph = [r for r in roles if contract_blocks[r["id"]] == anchor_block]
    role = (in_paragraph or [r for r in roles if r["at"] == "exit"] or roles)[0]
    return "contract:%s@v%d:%s" % (role["id"], role["version"], role["at"])


def reader_state(plan_id, entry, finding_ids, no_checkpoint):
    """(state, reason): what the reader held at one checkpoint, or None and why there is nothing."""
    if plan_id is None:
        return None, no_checkpoint
    if entry["observation"] is None:
        outcome = entry["outcome"] if isinstance(entry["outcome"], str) and entry["outcome"].strip() else "no accepted answer"
        return None, "The reader at %s gave no accepted answer (%s): %s" % (plan_id, entry["status"], outcome)
    return {"plan_id": plan_id, "understanding": entry["observation"]["understanding"],
            "cannot_place": entry["observation"].get("cannot_place", []), "finding_ids": finding_ids[plan_id]}, None


def contract_sheet(used, entries, finding_ids):
    """One row per contract: its own four fields, and the reader's state at its entry and exit, unjudged."""
    by_plan = {entry["plan_id"]: entry for entry in entries}
    rows = []
    for record, block_id, entry_id, exit_id in used:
        row = {"contract_id": record["id"], "version": record["version"], "block_id": block_id}
        row.update(record["fields"])
        for key, plan_id in (("at_entry", entry_id), ("at_exit", exit_id)):
            row[key], row[key + "_reason"] = reader_state(
                plan_id, by_plan.get(plan_id), finding_ids,
                "The paragraph is the first block of the text, so no reader stops before it.")
        row["comparison"] = dict(UNASSESSED)
        rows.append(row)
    return rows


# ---------------------------------------------------------------------------
# collect: findings
# ---------------------------------------------------------------------------

def widen_quote(block_text, quote, occurrences):
    """The reader's quote, or the shortest whole-word span around it that names one place.

    `occurrences(span)` counts the span in the whole manuscript. A quote that occurs once
    is returned unchanged. Otherwise the span starts at the words the quote's first
    occurrence in its block touches and grows by one word, left and right in turn, until
    it occurs once or covers the block.
    """
    if occurrences(quote) == 1:
        return quote
    start = block_text.find(quote)
    words = [match.span() for match in re.finditer(r"\S+", block_text)]
    touched = [i for i, (begin, end) in enumerate(words) if end > start and begin < start + len(quote)]
    if start < 0 or not touched:
        raise FirstReadingError("The anchor quote %r is not text of its block." % quote)
    first, last = touched[0], touched[-1]
    leftward = True
    while True:
        span = block_text[words[first][0]:words[last][1]]
        if occurrences(span) == 1 or (first == 0 and last == len(words) - 1):
            return span
        if last == len(words) - 1 or (leftward and first > 0):
            first -= 1
        else:
            last += 1
        leftward = not leftward


def place(block, quote, occurrences):
    """exact_quote and location for a reader's anchor in an index block."""
    span = widen_quote(block["text"], quote, occurrences)
    lines = ("line %d" % block["start_line"] if block["start_line"] == block["end_line"]
             else "lines %d-%d" % (block["start_line"], block["end_line"]))
    location = "%s, %s" % (block["block_id"], lines)
    if span != quote:
        location += "; reader quoted: \"%s\"" % quote
    return span, location


def draft_finding(plan_id, number, issue, packet, blocks, occurrences, basis_id):
    category, layer = READER_CATEGORY[issue["category"]]
    span, location = place(blocks[issue["anchor"]["block_id"]], issue["anchor"]["quote"], occurrences)
    return {
        "id": "FR-%s-%d" % (plan_id, number),
        "severity": SEVERITY[issue["severity"]],
        "responsible_layer": layer,
        "category": category,
        "exact_quote": span,
        "location": location,
        "basis_id": basis_id,
        "reader_consequence": issue["consequence"],
        "uncertainty": UNCERTAINTY[issue["confidence"]],
        "protected_meaning": "",
        "repair_options": [NO_REPAIR],
        "rka_refs": [],
        "persona": "first-reading reader, prefix to %s" % packet["blocks"][-1]["block_id"],
        "document_revision": packet["snapshot_id"],
        "researcher_question": issue["reader_question"],
    }


def manuscript_view(manuscript):
    """The manuscript as validate_findings.py reads it: its files, and a counter of a span in their text."""
    issues = []
    files = prose.collect_files(manuscript, issues)
    haystack = vf.normalize(" ".join(chunk for _, chunk, _ in files))
    return files, issues, lambda span: haystack.count(vf.normalize(span))


def check_findings(findings, manuscript, files, issues):
    """Schema errors and the anchor status of every finding, from the suite's validator."""
    schema = vf.load_json(str(FINDING_SCHEMA), "schema")
    errors = ["%s: %s" % pair for pair in vf.collect(findings, schema, schema, "$")]
    errors += ["%s: %s: %s" % (item["file"], item["check"], item["after"]) for item in issues]
    statuses = {}
    if not errors:
        root = os.path.dirname(os.path.abspath(manuscript))
        numbers = vf.reference_numbers(manuscript, files)
        statuses = {f["id"]: vf.anchor(f, files, root, numbers) for f in findings}
    return errors, statuses


# ---------------------------------------------------------------------------
# collect: receipts
# ---------------------------------------------------------------------------

def reviewer_identity(provenance):
    """(tool, requested model, actual model) as one call's provenance file records them.

    The actual model is one the runtime reported back, never the request: the http
    runtime records the endpoint's `response_model`, the claude runtime the models of
    the envelope's usage, and the codex runtime records only the request.
    """
    if not isinstance(provenance, dict):
        raise FirstReadingError("A provenance file does not hold a JSON object.")
    runtime = provenance.get("runtime")
    tool = TOOL_NAMES.get(runtime, runtime if isinstance(runtime, str) and runtime.strip() else "unknown")
    requested, actual = None, None
    if runtime == "claude":
        command = provenance.get("command")
        if isinstance(command, list) and "--model" in command[:-1]:
            requested = command[command.index("--model") + 1]
        used = [name for name in provenance.get("model_usage") or [] if isinstance(name, str) and name.strip()]
        if len(used) == 1:
            actual = used[0]
        elif requested in used:
            actual = requested
    else:
        requested = provenance.get("model")
        if runtime == "http":
            actual = provenance.get("response_model")
    if not (isinstance(requested, str) and requested.strip()):
        requested = None
    if not (isinstance(actual, str) and vr.known(actual)):
        actual = "unknown"
    return tool, requested, actual


def base_receipt(target, snapshot_id, maker):
    return {"schema_version": 1, "target": target, "input_revision": snapshot_id, "role": "panel_reader",
            "maker_tool": maker["tool"], "maker_model": maker["model"], "maker_family": maker["family"]}


def ran_fields(provenance):
    tool, requested, actual = reviewer_identity(provenance)
    return {"requested_tool": tool, "requested_model": requested, "actual_tool": tool, "actual_model": actual,
            "reviewer_family": vr.observed_family(actual) or "unknown", "first_pass": "isolated"}


def not_ran_fields(requested_tool):
    return {"requested_tool": requested_tool, "requested_model": None, "actual_tool": None, "actual_model": None,
            "reviewer_family": "unknown", "first_pass": "unknown"}


def completed_receipt(receipt, provenance, packet, observation, finding_ids):
    understanding = " ".join(observation["understanding"].split())
    if len(understanding) > UNDERSTANDING_CHARS:
        understanding = understanding[:UNDERSTANDING_CHARS].rstrip() + " [...]"
    receipt.update(ran_fields(provenance))
    receipt.update({
        "run_status": "completed",
        "evidence_checked": [{
            "kind": "document_read",
            "locator": "snapshot %s, characters 0-%d" % (packet["snapshot_id"], packet["stop_offset"]),
            "result": "Reader's understanding: \"%s\" Questions raised: %d." % (understanding, len(finding_ids)),
        }],
        "verdict": "bounded" if finding_ids else "supported",
        "finding_ids": finding_ids,
    })
    if finding_ids:
        receipt["scope_limit"] = ("The reader followed the prefix except where it raised %s."
                                  % ", ".join(finding_ids))
    return receipt


def unassessed_receipt(receipt, provenance, status, outcome, requested_tool):
    receipt.update(ran_fields(provenance) if provenance is not None else not_ran_fields(requested_tool))
    receipt.update({
        "run_status": "failed" if status == "failed" else "skipped",
        "evidence_checked": [],
        "verdict": "not_assessed",
        "reason": outcome if isinstance(outcome, str) and outcome.strip() else "The reader left no accepted answer.",
        "next_action": "Dispatch this checkpoint again with dispatch_reader.py prefix-batch --only, then collect into new files.",
        "finding_ids": [],
    })
    return receipt


def check_receipt(receipt, schema):
    gate = argparse.Namespace(target=receipt["target"], input_revision=receipt["input_revision"], role="panel_reader",
                              require_independent=False, require_supported=False)
    answer = vr.check(receipt, schema, gate)
    return answer["errors"] + answer["gate_errors"]


# ---------------------------------------------------------------------------
# collect
# ---------------------------------------------------------------------------

def events_file(events_dir, recorded):
    """A call file by the name prefix-batch.json records; the events directory may have moved since."""
    return events_dir / Path(recorded).name


def read_entry(row, events_dir, index_blocks, snapshot_id):
    """One row of prefix-batch.json with the files it names: plan_id, status, packet, observation, provenance."""
    plan_id, status = row.get("plan_id"), row.get("status")
    if not isinstance(plan_id, str) or status not in ("ok", "kept", "failed", "not_run"):
        raise FirstReadingError("prefix-batch.json has a row without a plan_id or with an unknown status: %r" % (row,))
    entry = {"plan_id": plan_id, "status": status, "outcome": row.get("outcome"),
             "packet": None, "observation": None, "provenance": None}
    if row.get("packet_path"):
        packet_file = events_file(events_dir, row["packet_path"])
        if packet_file.is_file():
            entry["packet"] = rp.validate_packet(rp.load_json(packet_file))
            if entry["packet"]["snapshot_id"] != snapshot_id:
                raise FirstReadingError("%s: its packet was built from another text than the index." % plan_id)
    if isinstance(row.get("label"), str):
        provenance_file = events_dir / (row["label"] + ".provenance.json")
        if provenance_file.is_file():
            entry["provenance"] = rp.load_json(provenance_file)
    if status in ("ok", "kept"):
        if entry["packet"] is None or entry["provenance"] is None or not row.get("observation_path"):
            raise FirstReadingError("%s: its packet, observation, or provenance file is missing from %s."
                                    % (plan_id, events_dir))
        entry["observation"] = rp.load_json(events_file(events_dir, row["observation_path"]))
        rp.check_observation(entry["packet"], entry["observation"])
        if not entry["packet"]["blocks"] or entry["packet"]["blocks"][-1]["block_id"] not in index_blocks:
            raise FirstReadingError("%s: its packet ends in a block the index does not have." % plan_id)
    return entry


def collect(args):
    index = load_index(args.index)
    snapshot_id = index["snapshot_id"]
    if rp.build_index(read_text(args.manuscript))["snapshot_id"] != snapshot_id:
        raise FirstReadingError("--manuscript %s is not the text of --index %s; build the index again from the current file."
                                % (args.manuscript, args.index))
    events_dir = Path(args.events)
    batch = rp.load_json(events_dir / rp.PREFIX_BATCH_FILE)
    if not isinstance(batch, dict) or not isinstance(batch.get("entries"), list):
        raise FirstReadingError("%s is not a prefix-batch index." % (events_dir / rp.PREFIX_BATCH_FILE))
    if batch.get("snapshot_id") != snapshot_id:
        raise FirstReadingError("%s was written for another text than the index." % (events_dir / rp.PREFIX_BATCH_FILE))

    blocks = {b["block_id"]: b for b in index["blocks"]}
    entries = [read_entry(row, events_dir, blocks, snapshot_id) for row in batch["entries"]]
    findings_file = Path(args.out_findings)
    leads_file = findings_file.with_name(findings_file.stem + ".cannot-place.json")
    receipt_files = {e["plan_id"]: Path(args.out_receipts) / (e["plan_id"] + ".receipt.json") for e in entries}
    if len(receipt_files) != len(entries):
        raise FirstReadingError("prefix-batch.json names one plan id more than once.")
    roles_at, used, sheet_file = {}, [], None
    if args.plan is not None:
        roles_at, used = contract_checkpoints(rp.load_json(args.plan), load_contracts(args.contracts), list(receipt_files))
        sheet_file = findings_file.with_name(findings_file.stem + ".contract-sheet.json")
    contract_blocks = {record["id"]: block_id for record, block_id, _, _ in used}
    outputs = [findings_file, leads_file, *receipt_files.values()] + ([sheet_file] if sheet_file else [])
    existing = [str(p) for p in outputs if os.path.lexists(p)]
    if existing:
        raise FirstReadingError("Output already exists; choose new paths: " + ", ".join(existing))

    files, issues, occurrences = manuscript_view(args.manuscript)
    maker = {"tool": args.maker_tool, "model": args.maker_model, "family": args.maker_family}
    name = Path(args.manuscript).name
    tools = {reviewer_identity(e["provenance"])[0] for e in entries if e["provenance"] is not None}
    batch_tool = tools.pop() if len(tools) == 1 else "unknown"
    findings, leads, receipts = [], [], {}
    for entry in entries:
        plan_id, packet = entry["plan_id"], entry["packet"]
        target = ("%s: prefix through %s" % (name, packet["blocks"][-1]["block_id"]) if packet and packet["blocks"]
                  else "%s: prefix checkpoint %s" % (name, plan_id))
        receipt = base_receipt(target, snapshot_id, maker)
        if entry["observation"] is None:
            receipts[plan_id] = unassessed_receipt(receipt, entry["provenance"], entry["status"], entry["outcome"], batch_tool)
            continue
        raised = [draft_finding(plan_id, number, issue, packet, blocks, occurrences,
                                contract_basis(roles_at[plan_id], contract_blocks, issue["anchor"]["block_id"])
                                if plan_id in roles_at else "first-reading:%s:%s" % (plan_id, packet["checkpoint_id"]))
                  for number, issue in enumerate(entry["observation"]["issues"], 1)]
        findings += raised
        for item in entry["observation"].get("cannot_place", []):
            span, location = place(blocks[item["anchor"]["block_id"]], item["anchor"]["quote"], occurrences)
            leads.append({"plan_id": plan_id, "checkpoint_id": packet["checkpoint_id"], "anchor": item["anchor"],
                          "exact_quote": span, "location": location, "note": item["note"]})
        receipts[plan_id] = completed_receipt(receipt, entry["provenance"], packet, entry["observation"],
                                              [f["id"] for f in raised])

    errors, statuses = check_findings(findings, args.manuscript, files, issues)
    receipt_schema = json.loads(vr.SCHEMA.read_text(encoding="utf-8"))
    for plan_id, receipt in receipts.items():
        errors += ["receipt %s: %s" % (plan_id, message) for message in check_receipt(receipt, receipt_schema)]
    if errors:
        raise FirstReadingError("Nothing was written; the suite's validators reject the records:\n  " + "\n  ".join(errors))

    rp.write_json_atomic(findings_file, findings)
    rp.write_json_atomic(leads_file, leads)
    for plan_id, receipt in receipts.items():
        rp.write_json_atomic(receipt_files[plan_id], receipt)
    if sheet_file:
        rp.write_json_atomic(sheet_file, contract_sheet(
            used, entries, {plan_id: receipt["finding_ids"] for plan_id, receipt in receipts.items()}))

    counts = {status: sum(1 for value in statuses.values() if value == status)
              for status in ("exact", "normalized", "quarantined")}
    print("%d draft finding(s) in %s: %d exact, %d normalized, %d quarantined anchor(s)."
          % (len(findings), findings_file, counts["exact"], counts["normalized"], counts["quarantined"]))
    for finding in findings:
        if statuses[finding["id"]] == "quarantined":
            print("  quarantined %s: verify manually: %s" % (finding["id"], finding["exact_quote"]))
    print("%d cannot_place lead(s) in %s." % (len(leads), leads_file))
    if sheet_file:
        print("%d contract row(s) in %s; every comparison is unassessed, for the coordinator to fill." % (len(used), sheet_file))
    for plan_id, receipt in receipts.items():
        print("  %s  %s  verdict=%s  %s" % (plan_id, receipt["run_status"], receipt["verdict"], receipt_files[plan_id]))
    return 0


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

class Parser(argparse.ArgumentParser):
    def error(self, message):
        self.print_usage(sys.stderr)
        sys.stderr.write("%s: error: %s\n" % (self.prog, message))
        sys.exit(2)


def build_parser():
    parser = Parser(prog="first_reading.py", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True, parser_class=Parser)

    index = commands.add_parser("index", help="Index a manuscript: its text, its blocks, and a snapshot id.")
    index.add_argument("--manuscript", required=True, help="UTF-8 .md or .tex source, or extracted text.")
    index.add_argument("--out", required=True, help="index.json to write.")

    plan = commands.add_parser(
        "plan", help="Write the checkpoints: the places where a reader stops.",
        description="Write a plan file for dispatch_reader.py prefix-batch --plan. Each entry stops at the end of one block. "
                    "Give exactly one schedule.")
    plan.add_argument("--index", required=True)
    plan.add_argument("--out", required=True, help="plan.json to write.")
    schedule = plan.add_mutually_exclusive_group(required=True)
    schedule.add_argument("--section-ends", action="store_true",
                          help="One checkpoint at the end of every section (ids S01, S02, ...). Sections are found from "
                               "Markdown headings. A LaTeX \\section is not a Markdown heading, so on LaTeX source this "
                               "gives one checkpoint at the end of the text; use --after-words or --through-block there.")
    schedule.add_argument("--after-words", type=int, nargs="+", metavar="N",
                          help="One checkpoint per N, at the end of the block that holds the Nth word of the text "
                               "(ids W01, ...). States a page boundary in words, because the source has no pages.")
    schedule.add_argument("--through-block", nargs="+", metavar="B0007",
                          help="One checkpoint at the end of each named block (ids B01, ...).")
    schedule.add_argument("--contracts", metavar="PATH",
                          help="Two checkpoints per approved Paragraph Contract: <id>-in at the end of the block before its "
                               "paragraph and <id>-out at the end of its paragraph. PATH is a contracts directory (every "
                               ".json, .yaml, .yml file, read as JSON) or a bundle.json whose \"contracts\" is a list of "
                               "contract records. Needs --map. The reader is never shown a contract.")
    plan.add_argument("--map", metavar="MAP.json",
                      help="With --contracts: {\"<contract id>\": \"<block id>\"}, the index block of each contract's "
                           "paragraph. A contract without an entry is skipped and listed.")
    plan.add_argument("--include-unapproved", action="store_true",
                      help="With --contracts: also use contracts whose status is not \"approved\".")
    plan.add_argument("--max-level", type=int, metavar="N",
                      help="With --section-ends: only headings of level 1 to N open a section.")

    collect_cmd = commands.add_parser(
        "collect", help="Write draft findings and review receipts from the readers' answers.",
        description="Read DIR/prefix-batch.json and each reader's packet, observation, and provenance files. Write draft "
                    "findings, the readers' cannot_place leads beside them (<findings stem>.cannot-place.json), and one "
                    "review receipt per checkpoint (<plan id>.receipt.json). The records are checked with the suite's "
                    "validators first; nothing is written if they are rejected.")
    collect_cmd.add_argument("--index", required=True)
    collect_cmd.add_argument("--events", required=True, metavar="DIR", help="The events directory of prefix-batch.")
    collect_cmd.add_argument("--manuscript", required=True, help="The file the index was built from.")
    collect_cmd.add_argument("--maker-tool", required=True, help="Tool that wrote the manuscript revision, for the receipts.")
    collect_cmd.add_argument("--maker-model", required=True, help="Model that wrote it, or 'unknown'.")
    collect_cmd.add_argument("--maker-family", required=True, choices=("gpt", "claude", "gemini", "other", "unknown"))
    collect_cmd.add_argument("--out-findings", required=True, help="findings.json to write.")
    collect_cmd.add_argument("--out-receipts", required=True, metavar="DIR", help="Directory for the receipt files.")
    collect_cmd.add_argument("--plan", metavar="plan.json",
                             help="With --contracts: the plan written by plan --contracts and dispatched into --events. "
                                  "Also write <findings stem>.contract-sheet.json: each contract beside the readers' "
                                  "understanding at its entry and exit, with every comparison left unassessed.")
    collect_cmd.add_argument("--contracts", metavar="PATH", help="With --plan: the contracts the plan was written from.")
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        if args.command == "index":
            index = rp.build_index(read_text(args.manuscript))
            rp.write_json_atomic(args.out, index)
            print("snapshot %s, %d blocks, %d words -> %s"
                  % (index["snapshot_id"], len(index["blocks"]), word_count(index["text"]), args.out))
        elif args.command == "plan":
            if args.max_level is not None and not args.section_ends:
                raise FirstReadingError("--max-level applies to --section-ends only.")
            if (args.contracts is None) != (args.map is None) or (args.include_unapproved and args.contracts is None):
                raise FirstReadingError("--contracts and --map are given together; --include-unapproved applies to them only.")
            index = load_index(args.index)
            used, skipped = [], []
            if args.contracts is not None:
                entries, used, skipped = build_contract_plan(index, load_contracts(args.contracts), read_record(args.map),
                                                             args.include_unapproved)
            else:
                entries = build_plan(index, args.section_ends, args.max_level, args.after_words, args.through_block)
            rp.write_json_atomic(args.out, entries)
            for record, block_id, entry_id, exit_id in used:
                print("used     %s v%d  %s  entry %s  exit %s"
                      % (record["id"], record["version"], block_id,
                         entry_id or "none (the paragraph is the first block)", exit_id))
            for name, why in skipped:
                print("skipped  %s  %s" % (name, why))
            for entry in entries:
                print("%s  %s  %d words seen  %s"
                      % (entry["id"], entry["anchor"]["block_id"], entry["words_seen"], entry["reason"]))
            print("%d checkpoint(s) -> %s" % (len(entries), args.out))
        else:
            if (args.plan is None) != (args.contracts is None):
                raise FirstReadingError("--plan and --contracts are given together.")
            return collect(args)
        return 0
    except (FirstReadingError, rp.ReviewDataError, vf.InputError, prose.InputError) as exc:
        sys.stderr.write("first_reading: error: %s\n" % exc)
    except (OSError, UnicodeError, ValueError) as exc:
        sys.stderr.write("first_reading: error: %s: %s\n" % (type(exc).__name__, exc))
    return 2


if __name__ == "__main__":
    sys.exit(main())
