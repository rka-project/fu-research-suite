#!/usr/bin/env python3
"""Build the gallery exemplar index from topconf-paper-figure-gallery metadata.

Reads a local copy of the gallery's data/figures.json and writes one JSON
record per line for fig1_search.py --gallery. Metadata only: no image is read,
copied, or fetched, and no claim, layout, or panel description is written.
Pure standard library: no network access.

Usage:
  build_gallery_index.py --figures-json PATH --source-commit SHA --out PATH

The output depends only on the input file and the commit. Records are sorted
by id and serialized with sorted keys, so the same input gives the same bytes.

Exit codes: 0 index written, 2 usage or input error.
"""

import argparse
import ast
import json
import re
import sys

COLLECTION = "topconf-paper-figure-gallery"
IMAGE_URL = "https://github.com/qwdwqfwq/" + COLLECTION + "/blob/%s/%s"
# The prefix keeps a gallery id from matching the Atlas id pattern in fig1_search.py.
ID_PREFIX = "tcfg-"

VENUE_NAMES = {
    "aaai": "AAAI",
    "acl": "ACL",
    "cvpr": "CVPR",
    "iclr": "ICLR",
    "icml": "ICML",
    "neurips": "NeurIPS",
}

# A pattern gets a role only where the two mean the same thing. "teaser" names a
# placement and "taxonomy" is not one of the eight roles, so neither is mapped.
ROLE_BY_PATTERN = {
    "pipeline": "pipeline",
    "architecture": "overview-framework",
    "framework": "overview-framework",
    "conceptual": "concept",
    "comparison": "prior-vs-ours",
    "results": "analysis-finding",
}

SECURITY_TITLE = re.compile(
    r"\b(?:adversar|attack|backdoor|deepfake|defen[cs]e|differential privacy|jailbreak"
    r"|malicious|malware|membership inference|poison|privacy|private|prompt injection"
    r"|red[- ]team|robust|safety|secure|security|threat|trojan|unlearn|watermark)",
    re.IGNORECASE,
)

WIDE_AT = 2.0
TALL_AT = 0.8

COMMIT = re.compile(r"[0-9a-f]{40}")
SOURCE_ID = re.compile(r"[A-Za-z0-9._-]+")
IMAGE_PATH = re.compile(r"[A-Za-z0-9._-]+(?:/[A-Za-z0-9._-]+)*")
WEB_URL = re.compile(r"https?://\S+")
# The index is printed to terminals and read by agents, so text that could
# redraw a terminal line or reorder what a reader sees is refused.
UNPRINTABLE = re.compile(r"[\x00-\x1f\x7f-\x9f\u2028\u2029\u202a-\u202e\u2066-\u2069\ud800-\udfff]")


def fail(msg):
    sys.stderr.write("build_gallery_index: error: %s\n" % msg)
    sys.exit(2)


def required_text(raw, key):
    value = raw.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ValueError("missing " + key)
    return value


def optional_text(raw, key):
    value = raw.get(key)
    if value is None or value == "":
        return None
    if not isinstance(value, str):
        raise ValueError(key + " must be text")
    return value


def positive_int(raw, key):
    value = raw.get(key)
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise ValueError(key + " must be a positive integer")
    return value


def parse_authors(value):
    if value is None or value == "":
        return []
    if isinstance(value, list) and all(isinstance(name, str) for name in value):
        return value
    if isinstance(value, str):
        if value.lstrip().startswith("["):
            try:
                parsed = ast.literal_eval(value)
            except (ValueError, SyntaxError, RecursionError, MemoryError):
                parsed = None
            if isinstance(parsed, list) and all(isinstance(name, str) for name in parsed):
                return parsed
        return [value]
    raise ValueError("authors must be a list of strings or one string")


def web_link(raw, key):
    value = optional_text(raw, key)
    if value is not None and not WEB_URL.fullmatch(value):
        raise ValueError(key + " must be an http or https URL")
    return value


def image_link(raw, commit):
    path = optional_text(raw, "image")
    if path is None:
        return None
    if not IMAGE_PATH.fullmatch(path) or any(part in (".", "..") for part in path.split("/")):
        raise ValueError("image must be a plain relative path")
    return IMAGE_URL % (commit, path)


def strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, list):
        for item in value:
            yield from strings(item)
    elif isinstance(value, dict):
        for item in value.values():
            yield from strings(item)


def convert_record(raw, commit):
    """Map one gallery record to an index record; ValueError names what is wrong."""
    if not isinstance(raw, dict):
        raise ValueError("record must be an object")
    source_id = required_text(raw, "id")
    if not SOURCE_ID.fullmatch(source_id):
        raise ValueError("id has characters outside A-Z a-z 0-9 . _ -")
    title = required_text(raw, "title")
    venue = required_text(raw, "venue")
    pattern = required_text(raw, "pattern")
    year = positive_int(raw, "year")
    width = positive_int(raw, "w")
    height = positive_int(raw, "h")
    tier = optional_text(raw, "tier")
    award = optional_text(raw, "award")

    ratio = width / height
    tags = [pattern]
    if ratio >= WIDE_AT:
        tags.append("wide")
    elif ratio <= TALL_AT:
        tags.append("tall")
    tags.extend(mark for mark in (award, tier) if mark)

    links = {
        "paper": web_link(raw, "paper"),
        "pdf": web_link(raw, "pdf_source"),
        "gallery_image": image_link(raw, commit),
    }
    record = {
        "id": ID_PREFIX + source_id,
        "title": title,
        "venue": "%s %d" % (VENUE_NAMES.get(venue, venue), year),
        "year": year,
        "authors": parse_authors(raw.get("authors")),
        "gallery_pattern": pattern,
        "tags": tags,
        "aspect_ratio": round(ratio, 2),
        "width": width,
        "height": height,
        "security": bool(SECURITY_TITLE.search(title)),
        "security_basis": "title-keyword",
        "links": {name: url for name, url in links.items() if url},
        "license": "unknown",
        "source": {"collection": COLLECTION, "commit": commit},
        "annotation": "none",
    }
    if tier:
        record["tier"] = tier
    if award:
        record["award"] = award
    if pattern in ROLE_BY_PATTERN:
        record["role"] = ROLE_BY_PATTERN[pattern]
    if any(UNPRINTABLE.search(text) for text in strings(record)):
        raise ValueError("a text field holds a control or direction-override character")
    return record


def build_lines(rows, commit):
    """Return the index as sorted JSON lines; ValueError names the first bad record."""
    if not isinstance(rows, list) or not rows:
        raise ValueError("the source must be a non-empty JSON array of records")
    records = {}
    for position, raw in enumerate(rows, 1):
        try:
            record = convert_record(raw, commit)
            if record["id"] in records:
                raise ValueError("duplicate id")
        except ValueError as exc:
            label = raw.get("id") if isinstance(raw, dict) else None
            raise ValueError("record %d (id %r): %s" % (position, label, exc))
        records[record["id"]] = record
    return [json.dumps(records[key], ensure_ascii=False, sort_keys=True, separators=(",", ":"))
            for key in sorted(records)]


def build_parser():
    parser = argparse.ArgumentParser(
        prog="build_gallery_index.py",
        description=(
            "Convert a local copy of topconf-paper-figure-gallery data/figures.json into the "
            "metadata-only JSONL index that fig1_search.py --gallery reads. No images, no "
            "layout descriptions, no network access."
        ),
        epilog=(
            "Example:\n"
            "  build_gallery_index.py --figures-json figures.json \\\n"
            "      --source-commit bf42ab854620603a6c92f43aee032efe0f346994 \\\n"
            "      --out resources/figure_gallery_index.jsonl"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--figures-json", required=True, metavar="PATH",
                        help="local copy of the gallery's data/figures.json")
    parser.add_argument("--source-commit", required=True, metavar="SHA",
                        help="full commit id of the gallery snapshot the file came from")
    parser.add_argument("--out", required=True, metavar="PATH", help="JSONL index to write")
    return parser


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    if not COMMIT.fullmatch(args.source_commit):
        parser.error("--source-commit must be a full 40-character lowercase hex commit id")
    try:
        with open(args.figures_json, "rb") as fh:
            rows = json.loads(fh.read().decode("utf-8"))
    except (OSError, ValueError, RecursionError) as exc:
        fail("cannot read %s (%s)" % (args.figures_json, exc))
    try:
        lines = build_lines(rows, args.source_commit)
    except ValueError as exc:
        fail(str(exc))
    try:
        with open(args.out, "w", encoding="utf-8", newline="\n") as fh:
            fh.write("".join(line + "\n" for line in lines))
    except OSError as exc:
        fail("cannot write %s (%s)" % (args.out, exc))
    print("wrote %d records to %s" % (len(lines), args.out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
