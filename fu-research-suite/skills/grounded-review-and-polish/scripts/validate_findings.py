#!/usr/bin/env python3
"""Validate typed review findings, optionally against the manuscript text.

  validate_findings.py findings.json [--manuscript draft.tex] [--schema PATH] [--json]

The findings file is a JSON array of findings or an object {"findings": [...]}.
Validation uses ../../../resources/finding_schema.json (relative to this script)
unless --schema is given, through a small standard-library validator that
implements the JSON Schema keywords the schema uses: type, required, enum,
const, pattern, minLength, maxLength, minItems, maxItems, items, properties,
additionalProperties, uniqueItems, anyOf, allOf, if/then, and local $ref.

With --manuscript, compare visible text in the selected revision and its includes.
Unresolved quotes remain available for manual verification in the quarantine bucket.
--change-report validates a seven-axis report against the companion schema.

Exit codes: 0 valid, 1 invalid, 2 input error (unreadable or non-JSON input).
"""

import argparse
import json
import os
import re
import sys
from functools import partial
from pathlib import Path

sys.dont_write_bytecode = True
import verify_prose_fidelity as prose

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_SCHEMA = os.path.normpath(
    os.path.join(SCRIPT_DIR, "..", "..", "..", "resources", "finding_schema.json"))


class InputError(Exception):
    pass


def load_json(path, what):
    try:
        with open(path, "r", encoding="utf-8") as fh:
            return json.load(fh)
    except OSError as exc:
        raise InputError("cannot read %s %s (%s)" % (what, path, exc))
    except ValueError as exc:
        raise InputError("%s %s is not valid JSON (%s)" % (what, path, exc))


# ---------------------------------------------------------------------------
# Minimal JSON Schema validator
# ---------------------------------------------------------------------------

TYPE_CHECKS = {
    "object": lambda v: isinstance(v, dict),
    "array": lambda v: isinstance(v, list),
    "string": lambda v: isinstance(v, str),
    "integer": lambda v: isinstance(v, int) and not isinstance(v, bool),
    "number": lambda v: isinstance(v, (int, float)) and not isinstance(v, bool),
    "boolean": lambda v: isinstance(v, bool),
    "null": lambda v: v is None,
}


def resolve_ref(ref, root):
    if not ref.startswith("#"):
        raise InputError("only local $ref values are supported (got %r)" % ref)
    node = root
    for part in ref.lstrip("#").split("/"):
        if not part:
            continue
        part = part.replace("~1", "/").replace("~0", "~")
        if not isinstance(node, dict) or part not in node:
            raise InputError("unresolvable $ref %r" % ref)
        node = node[part]
    return node


def validate(value, schema, root, path, errors):
    if schema is True or schema is None:
        return
    if schema is False:
        errors.append((path, "no value is allowed here"))
        return
    if "$ref" in schema:
        validate(value, resolve_ref(schema["$ref"], root), root, path, errors)

    if "type" in schema:
        types = schema["type"] if isinstance(schema["type"], list) else [schema["type"]]
        if not any(TYPE_CHECKS.get(t, lambda v: False)(value) for t in types):
            errors.append((path, "expected %s, got %s" % (" or ".join(types), type_name(value))))
            return

    if "enum" in schema and value not in schema["enum"]:
        errors.append((path, "%r is not one of %s" % (value, ", ".join(map(str, schema["enum"])))))
    if "const" in schema and value != schema["const"]:
        errors.append((path, "must equal %r" % (schema["const"],)))

    for sub in schema.get("allOf", []):
        validate(value, sub, root, path, errors)
    if "if" in schema and not collect(value, schema["if"], root, path):
        validate(value, schema.get("then", True), root, path, errors)

    if "anyOf" in schema:
        if not any(not collect(value, sub, root, path) for sub in schema["anyOf"]):
            errors.append((path, "does not match any allowed alternative"))

    if isinstance(value, str):
        if "minLength" in schema and len(value) < schema["minLength"]:
            errors.append((path, "string shorter than %d" % schema["minLength"]))
        if "maxLength" in schema and len(value) > schema["maxLength"]:
            errors.append((path, "string longer than %d" % schema["maxLength"]))
        if "pattern" in schema and not re.search(schema["pattern"], value):
            errors.append((path, "%r does not match pattern %s" % (value, schema["pattern"])))

    if isinstance(value, list):
        if "minItems" in schema and len(value) < schema["minItems"]:
            errors.append((path, "needs at least %d item(s)" % schema["minItems"]))
        if "maxItems" in schema and len(value) > schema["maxItems"]:
            errors.append((path, "allows at most %d item(s)" % schema["maxItems"]))
        if schema.get("uniqueItems"):
            seen = []
            for item in value:
                if item in seen:
                    errors.append((path, "items must be unique (duplicate %r)" % (item,)))
                    break
                seen.append(item)
        if "items" in schema:
            for i, item in enumerate(value):
                validate(item, schema["items"], root, "%s[%d]" % (path, i), errors)

    if isinstance(value, dict):
        for key in schema.get("required", []):
            if key not in value:
                errors.append((path, "missing required field '%s'" % key))
        props = schema.get("properties", {})
        for key, sub in props.items():
            if key in value:
                validate(value[key], sub, root, "%s.%s" % (path, key), errors)
        extra = schema.get("additionalProperties", True)
        for key in value:
            if key in props:
                continue
            if extra is False:
                errors.append((path, "unexpected field '%s'" % key))
            elif isinstance(extra, dict):
                validate(value[key], extra, root, "%s.%s" % (path, key), errors)


def collect(value, schema, root, path):
    errs = []
    validate(value, schema, root, path, errs)
    return errs


def type_name(v):
    for name in ("null", "boolean", "integer", "number", "string", "array", "object"):
        if TYPE_CHECKS[name](v):
            return name
    return type(v).__name__


# ---------------------------------------------------------------------------
# Manuscript anchoring
# ---------------------------------------------------------------------------

QUOTE_MAP = {
    "\u2018": "'", "\u2019": "'", "\u201c": '"', "\u201d": '"',
    "\u00a0": " ", "\u2009": " ", "\u202f": " ",
}


def normalize(text):
    for k, v in QUOTE_MAP.items():
        text = text.replace(k, v)
    text = text.replace("``", '"').replace("''", '"')
    text = re.sub(r"\\\\(?:\*)?(?:\[[^\]]*\])?", " ", text)          # \\ and \\[2pt]
    text = re.sub(r"\\(?:newline|linebreak|break)\b(?:\[[^\]]*\])?", " ", text)
    text = re.sub(r"(?<!\\)~", " ", text)                            # LaTeX tie
    text = re.sub(r"\s+", " ", text)
    return text.strip()


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

class Parser(argparse.ArgumentParser):
    def error(self, message):
        self.print_usage(sys.stderr)
        sys.stderr.write("%s: error: %s\n" % (self.prog, message))
        sys.exit(2)


def build_parser():
    p = Parser(
        prog="validate_findings.py",
        description="Validate review findings against finding_schema.json and, with --manuscript, "
                    "check that every exact_quote occurs in the manuscript. "
                    "Exit 0 = valid, 1 = invalid, 2 = input error.",
        epilog="Example:\n  validate_findings.py review/round2_findings.json "
               "--manuscript paper/main.tex --json",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    p.add_argument("findings", help="JSON array of findings, or {\"findings\": [...]}")
    p.add_argument("--manuscript", help="manuscript file the exact_quote values must come from")
    p.add_argument("--change-report", action="store_true", help="validate a seven-axis report")
    p.add_argument("--quarantine-unanchored", action="store_true", help="emit JSON quarantine buckets")
    p.add_argument("--document-revision", help="expected manuscript revision for anchored findings or patches")
    p.add_argument("--schema",
                   help="JSON Schema to validate against (default: resources/finding_schema.json)")
    p.add_argument("--json", action="store_true", help="emit JSON")
    return p


def reference_numbers(manuscript, files):
    """Read simple numeric figure/table labels from a current local LaTeX build."""
    numbers = {}
    if not manuscript.lower().endswith((".tex", ".ltx", ".latex")):
        return numbers
    paths = {Path(path) for path, _, _ in files}
    newest_source = max((p.stat().st_mtime_ns for p in paths), default=0)
    for aux in sorted({p.with_suffix(".aux") for p in paths}):
        if aux.is_file() and aux.stat().st_mtime_ns >= newest_source:
            try:
                lines = aux.read_text(encoding="utf-8").splitlines()
            except (OSError, UnicodeError):
                continue
            for line in lines:
                match = re.match(r"\\newlabel\{([^{}]+)\}\{\{(\d+(?:\.\d+)*)\}", line)
                if match:
                    numbers[match[1]] = match[2]
    return numbers


def rendered(text, omit_cites, omit_refs, ref_numbers):
    if omit_cites:
        text = prose.CITE_RE.sub("", text)
    if omit_refs:
        def reference(match):
            if match.group().startswith((r"\ref{", r"\ref*{")):
                return ref_numbers.get(match[1], "")
            return ""
        text = prose.REF_RE.sub(reference, text)
    while True:
        clean = re.sub(r"\\(?:emph|textbf|textit|textrm)\{([^{}]*)\}", r"\1", text)
        if text == clean:
            break
        text = clean
    text = text.replace(r"\%", "%").replace("---", "—").replace("--", "–")
    text = re.sub(r"\s+([.,;:])", r"\1", text)
    return normalize(text)


def anchor(finding, files, root_dir, numbers):
    quote = finding["exact_quote"]
    structural = re.fullmatch(r"\[STRUCTURAL:\s*missing section\s+(\S[^]]*)\]", quote, re.I)
    if structural or finding.get("anchor_status") == "structural":
        if not structural or finding.get("anchor_status") != "structural":
            return "quarantined"
        expected = normalize(structural[1]).casefold()
        for path, chunk, _ in files:
            if expected in prose.headings(chunk, prose.is_latex(path, chunk)):
                return "quarantined"
        return "structural"
    location = re.fullmatch(r"(.+\.[a-zA-Z0-9]+):(\d+)(?:[-–](\d+))?", finding["location"])
    candidates = []
    if not location:
        # A rendered quotation can continue across an inline input directive.
        candidates.append((" ".join(chunk for _, chunk, _ in files), None))
    for path, chunk, offset in files:
        if not location:
            break
        name = location[1]
        # Accept manuscript-relative names and unambiguous basenames.
        if os.path.realpath(os.path.join(root_dir, name)) != os.path.realpath(path):
            if os.path.dirname(name) or os.path.basename(path) != name:
                continue
            if len({p for p, _, _ in files if os.path.basename(p) == name}) != 1:
                continue
        lines = chunk.splitlines()
        start_line = int(location[2])
        if start_line < 1 or location[3] and int(location[3]) < start_line:
            continue
        start = start_line - 1 - offset
        stop = int(location[3]) - offset if location[3] else len(lines)
        if location[3]:
            start = max(0, start)
        if start < 0 or start >= min(stop, len(lines)):
            continue
        # For a single-line anchor a wrapped quote may continue below it.
        candidates.append(("\n".join(lines[start:stop]), lines[start] if not location[3] else None))
    # Never erase an explicit reference key in the reviewer's own quotation.
    # Unresolved rendered numbers stay in quarantine without matching build labels.
    as_rendered = partial(rendered, omit_cites=not prose.CITE_RE.search(quote),
                          omit_refs=not prose.REF_RE.search(quote), ref_numbers=numbers)
    for status, transform in (("exact", normalize), ("normalized", as_rendered)):
        needle = transform(quote)
        if not needle:
            continue
        occurrences = 0
        for body, first in candidates:
            source = transform(body)
            limit = len(source) if first is None else len(transform(first))
            occurrences += source.count(needle, 0, limit + len(needle) - 1)
        if occurrences:
            return status if occurrences == 1 else "quarantined"
    return "quarantined"


def run(args):
    data = load_json(args.findings, "input")
    report = args.change_report or isinstance(data, dict) and "axes" in data
    schema_path = args.schema or (DEFAULT_SCHEMA.replace("finding_schema", "change_report_7axis") if report else DEFAULT_SCHEMA)
    schema = load_json(schema_path, "schema")
    if not isinstance(schema, dict):
        raise InputError("expected a JSON schema object")
    out = {"valid_anchored": [], "quarantined_unanchored": [], "schema_errors": []}
    errors = out["schema_errors"]
    if report:
        errors.extend(collect(data, schema, schema, "$"))
        if args.document_revision and isinstance(data, dict) and data.get("base_revision") != args.document_revision:
            errors.append(("$", "base revision changed; refresh the patch preview"))
    else:
        if isinstance(data, dict):
            if (data.get("is_error") or data.get("error") or
                    str(data.get("status", "")).lower() in
                    ("failed", "error", "incomplete", "partial", "blocked", "cancelled", "canceled")):
                errors.append(("$", "unsuccessful findings envelope"))
            data = data.get("findings", data)
        if not isinstance(data, list):
            errors.append(("$", "expected a JSON array or an object containing a findings array"))
            data = []
        items_schema = schema.get("properties", {}).get("findings", schema)
        errors.extend(collect(data, items_schema, schema, "$"))
        files = []
        numbers = {}
        if args.manuscript:
            issues = []
            files = prose.collect_files(args.manuscript, issues)
            numbers = reference_numbers(args.manuscript, files)
            errors.extend((f["file"], f["check"] + ": " + str(f["after"])) for f in issues)
        seen = set()
        unanchored = []
        for i, finding in enumerate(data if isinstance(data, list) else []):
            path = "$[%d]" % i
            if any(p == path or p.startswith(path + ".") for p, _ in errors):
                continue
            if not isinstance(finding, dict):
                continue
            fid = finding.get("id")
            if isinstance(fid, str) and fid in seen:
                errors.append((path, "duplicate finding id"))
                continue
            if isinstance(fid, str):
                seen.add(fid)
            if args.document_revision and finding.get("document_revision") != args.document_revision:
                status = "quarantined"
            elif args.manuscript:
                if not all(isinstance(finding.get(k), str) and finding[k].strip()
                           for k in ("exact_quote", "location")):
                    errors.append((path, "manuscript anchoring requires exact_quote and location"))
                    continue
                status = anchor(finding, files, os.path.dirname(os.path.abspath(args.manuscript)), numbers)
            else:
                out.setdefault("valid_schema_only", []).append(finding)
                continue
            record = dict(finding, anchor_status=status)
            if status == "quarantined":
                out["quarantined_unanchored"].append(record)
                unanchored.append((path, "unverified anchor or revision; verify manually"))
            else:
                out["valid_anchored"].append(record)
        # Preserve the original --json diagnostics alongside the explicit buckets.
        out.update(count=len(data), manuscript=args.manuscript, schema=schema_path, errors=[])
        for path, msg in errors + unanchored:
            match = re.match(r"\$\[(\d+)\]", path)
            i = int(match[1]) if match else None
            fid = data[i].get("id") if i is not None and isinstance(data[i], dict) else None
            out["errors"].append(dict(index=i, id=fid, path=path, message=msg))
    out["valid"] = not errors and not out["quarantined_unanchored"]
    if args.json or args.quarantine_unanchored:
        print(json.dumps(out, indent=2, ensure_ascii=False))
    else:
        for path, msg in errors:
            print("%s: %s" % (path, msg))
        for f in out["quarantined_unanchored"]:
            print("Quarantined %s: verify manually: %s" % (f.get("id", "?"), f.get("exact_quote", "")))
        print("OK" if out["valid"] else "Review required")
    return 0 if out["valid"] else 1


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        return run(args)
    except (InputError, prose.InputError) as exc:
        sys.stderr.write("validate_findings: error: %s\n" % exc)
        return 2


if __name__ == "__main__":
    sys.exit(main())
