#!/usr/bin/env python3
"""Offline search over 324 ML-venue AI-security and general layout exemplars (ICLR/ICML/NeurIPS 2026).

Reads ../../../resources/fig1_security_subset.jsonl relative to this script,
plus any local JSONL files passed with --corpus. Pure standard library: no
network access, no access tokens, no remote fallback.

--gallery also reads ../../../resources/figure_gallery_index.jsonl: 3,449
records of topconf-paper-figure-gallery metadata (ICLR, ICML, NeurIPS, CVPR,
ACL and AAAI, 2023 to 2026) with tier and award marks. A gallery record has no
claim, layout, or panel description, and its security flag is a title keyword
rule. Without --gallery the gallery index is not read.

Usage:
  fig1_search.py [--role ROLE] [--query TEXT] [--tags t1,t2] [--top N]
                 [--gallery] [--corpus extra.jsonl ...] [--all] [--json]
                 [--atlas-root LOCAL_CHECKOUT [--full-atlas]]
  fig1_search.py --show ID [--gallery] [--json]
  fig1_search.py --list-roles [--gallery]

Ranking: records flagged security=true come first unless --all is given;
within that, records are ordered by match score, primary-role match, tier
(oral > spotlight > poster), then year (newest first).

Exit codes: 0 results printed, 1 no match / unknown id, 2 usage or input error.
"""

import argparse
import hashlib
from io import BytesIO
import json
import os
import re
import subprocess
import sys
import textwrap
from collections import Counter

# Pin the source of metadata and the optional expanded catalog together.
ATLAS_REVISION = "81c9017ecfc898fbd98cc19e0574fa9b594656b7"
ATLAS_ID = re.compile(r"(?:iclr|icml|neurips)[0-9]{2}-[0-9]+")

ROLES = [
    "problem-setup",
    "prior-vs-ours",
    "concept",
    "overview-framework",
    "pipeline",
    "teaser-result",
    "analysis-finding",
    "before-after",
]

ROLE_HINTS = {
    "problem-setup": "the threat, failure, or gap the paper attacks",
    "prior-vs-ours": "side-by-side contrast of prior designs and the new one",
    "concept": "the one idea or insight, drawn abstractly",
    "overview-framework": "system architecture or component overview",
    "pipeline": "step-by-step data or attack/defense flow",
    "teaser-result": "the headline result shown up front",
    "analysis-finding": "a measured trend or empirical finding",
    "before-after": "the same input or scene with and without the method",
}

TIER_RANK = {"oral": 0, "spotlight": 1, "poster": 2}

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_CORPUS = os.path.normpath(
    os.path.join(SCRIPT_DIR, "..", "..", "..", "resources", "fig1_security_subset.jsonl")
)
GALLERY_CORPUS = os.path.normpath(
    os.path.join(SCRIPT_DIR, "..", "..", "..", "resources", "figure_gallery_index.jsonl")
)

# Field weights for free-text query matching.
FIELD_WEIGHTS = (
    ("title", 3.0),
    ("tags", 3.0),
    ("claim", 2.0),
    ("panel_description", 1.0),
    ("layout", 1.0),
    ("style", 0.5),
    ("venue", 0.5),
)

TOKEN_RE = re.compile(r"[a-z0-9]+")
STOPWORDS = {
    "a", "an", "and", "the", "of", "for", "in", "on", "to", "with", "by",
    "is", "are", "vs", "via", "from", "at", "as", "or",
}


def fail(msg):
    sys.stderr.write("fig1_search: error: %s\n" % msg)
    sys.exit(2)


def load_jsonl(path, seen, strict=False):
    records = []
    skipped = 0
    try:
        with open(path, "rb") as fh:
            for lineno, line in enumerate(fh, 1):
                if not line.strip():
                    continue
                try:
                    rec = json.loads(line.decode("utf-8"))
                    if not isinstance(rec, dict) or not isinstance(rec.get("id"), str) or not rec["id"].strip():
                        raise ValueError("missing record ID")
                    if rec["id"] in seen:
                        raise ValueError("duplicate ID")
                    if not isinstance(rec.get("tags", []), list) or not all(isinstance(t, str) for t in rec.get("tags", [])):
                        raise ValueError("invalid tags")
                    if not isinstance(rec.get("links", {}), dict) or not isinstance(rec.get("security", False), bool):
                        raise ValueError("invalid links or security flag")
                    for key in ("role", "role2", "title", "claim", "layout"):
                        if rec.get(key) is not None and not isinstance(rec[key], str):
                            raise ValueError("invalid " + key)
                except ValueError as exc:
                    if strict:
                        fail("%s:%d: %s" % (path, lineno, exc))
                    skipped += 1
                    continue
                seen.add(rec["id"])
                rec.setdefault("security", False)
                records.append(rec)
    except OSError as exc:
        fail("cannot read corpus %s (%s)" % (path, exc))
    if skipped:
        print("warning: skipped %d malformed or duplicate records in %s" % (skipped, path), file=sys.stderr)
    return records


def atlas_blobs(root, paths):
    """Read committed blobs in one local Git batch, ignoring working-tree edits."""
    expressions = [ATLAS_REVISION] + [ATLAS_REVISION + ":" + p for p in paths]
    # Partial clones must also remain offline. cat-file does not execute filters.
    env = dict(os.environ, GIT_NO_LAZY_FETCH="1", GIT_ALLOW_PROTOCOL="",
               GIT_NO_REPLACE_OBJECTS="1", GIT_TERMINAL_PROMPT="0")
    for key in ("GIT_DIR", "GIT_COMMON_DIR", "GIT_WORK_TREE", "GIT_OBJECT_DIRECTORY",
                "GIT_ALTERNATE_OBJECT_DIRECTORIES"):
        env.pop(key, None)
    try:
        cmd = subprocess.run(["git", "-C", root, "cat-file", "--batch"],
                             input=("\n".join(expressions) + "\n").encode("ascii"),
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env)
    except OSError as exc:
        fail("cannot read local Atlas checkout: %s" % exc)
    if cmd.returncode:
        fail("cannot read the pinned Atlas snapshot from %s" % root)
    stream = BytesIO(cmd.stdout)
    output = []
    for i, expr in enumerate(expressions):
        header = stream.readline().rstrip(b"\n")
        if header == expr.encode("ascii") + b" missing":
            if i == 0:
                fail("local checkout lacks pinned Atlas commit " + ATLAS_REVISION)
            output.append(None)
            continue
        parts = header.split()
        expected_type = b"blob" if i else b"commit"
        if (len(parts) != 3 or parts[1] != expected_type or not parts[2].isdigit()
                or (i == 0 and parts[0].decode("ascii") != ATLAS_REVISION)):
            fail("unexpected Git object in Atlas snapshot: " + expr)
        data = stream.read(int(parts[2]))
        if len(data) != int(parts[2]) or stream.read(1) != b"\n":
            fail("incomplete Git object in Atlas snapshot: " + expr)
        if i:
            output.append(data)
    return output


def expand_catalog(root, records, seen):
    index, = atlas_blobs(root, ["data/index.jsonl"])
    if index is None:
        fail("local checkout lacks the pinned catalog index")
    for line in index.splitlines():
        row = json.loads(line)
        if row["id"] not in seen:
            seen.add(row["id"])
            row["security"] = False
            records.append(row)


def atlas_metadata(records, root):
    """A missing, unrelated, or unassessed record supplies no clearance to reuse artwork."""
    selected = [r for r in records if ATLAS_ID.fullmatch(r["id"])]
    paths = ["data/papers/" + r["id"] + "/meta.json" for r in selected]
    blobs = dict(zip((r["id"] for r in selected), atlas_blobs(root, paths)))
    for rec in records:
        item = {"revision": ATLAS_REVISION, "status": "missing", "caption": None,
                "source_url": None, "license": None, "qc_flags": None, "metadata_sha256": None}
        rec["atlas"] = item
        blob = blobs.get(rec["id"])
        if blob is None:
            continue
        data = json.loads(blob)
        if data.get("id") != rec["id"] or data.get("title") != rec.get("title"):
            item["status"] = "identity_mismatch"
            continue
        source = data.get("links") or {}
        flags = data.get("qc_flags")
        item.update(status="matched", caption=data.get("caption") or None,
                    source_url=source.get("proceedings") or source.get("openreview") or source.get("arxiv"),
                    license=data.get("license") or None, qc_flags=flags if isinstance(flags, list) else None,
                    metadata_sha256=hashlib.sha256(blob).hexdigest())


def load_all(extra_paths, atlas_root=None, full_atlas=False, gallery=False):
    seen = set()
    records = load_jsonl(DEFAULT_CORPUS, seen, strict=True)
    if full_atlas:
        expand_catalog(atlas_root, records, seen)
    if gallery:
        records.extend(load_jsonl(GALLERY_CORPUS, seen, strict=True))
    for path in extra_paths:
        records.extend(load_jsonl(path, seen))
    return records


def year_rank(record):
    try:
        return int(record.get("year"))
    except (TypeError, ValueError, OverflowError):
        return 0


def as_text(value):
    if value is None:
        return ""
    if isinstance(value, (list, tuple)):
        return " ".join(as_text(v) for v in value)
    if isinstance(value, dict):
        return " ".join(as_text(v) for v in value.values())
    return str(value)


def tokens(text):
    return [t for t in TOKEN_RE.findall(text.lower()) if t not in STOPWORDS]


def norm_tag(tag):
    return re.sub(r"[^a-z0-9]+", "-", tag.lower()).strip("-")


def score_record(rec, q_tokens, q_phrase, want_tags):
    score = 0.0
    for field, weight in FIELD_WEIGHTS:
        text = as_text(rec.get(field)).lower()
        if not text:
            continue
        field_tokens = set(tokens(text))
        for tok in q_tokens:
            if tok in field_tokens:
                score += weight
            elif len(tok) >= 4 and tok in text:
                score += weight * 0.5
        if q_phrase and len(q_tokens) > 1 and q_phrase in text:
            score += weight * 2
    tag_hits = 0
    if want_tags:
        rec_tags = [norm_tag(t) for t in rec.get("tags") or []]
        blob = as_text([rec.get("title"), rec.get("claim"), rec.get("panel_description")]).lower()
        for wt in want_tags:
            if any(wt == rt for rt in rec_tags):
                score += 4.0
                tag_hits += 1
            elif any(wt in rt for rt in rec_tags):
                score += 2.5
                tag_hits += 1
            elif re.search(r"\b%s\b" % re.escape(wt.replace("-", " ")), blob):
                score += 1.0
                tag_hits += 1
    return score, tag_hits


def search(records, role, query, tags, top, prefer_security):
    q_tokens = tokens(query or "")
    q_phrase = " ".join(q_tokens)
    want_tags = [norm_tag(t) for t in (tags or []) if norm_tag(t)]
    results = []
    for rec in records:
        primary = rec.get("role") == role
        secondary = rec.get("role2") == role
        if role and not (primary or secondary):
            continue
        score, tag_hits = score_record(rec, q_tokens, q_phrase, want_tags)
        if (q_tokens or want_tags) and score <= 0:
            continue
        if role and primary:
            score += 1.0
        results.append((rec, score, primary or not role))
    results.sort(
        key=lambda item: (
            0 if (item[0].get("security") or not prefer_security) else 1,
            -item[1],
            0 if item[2] else 1,
            TIER_RANK.get(str(item[0].get("tier", "")).lower(), 3),
            -year_rank(item[0]),
            str(item[0].get("id")),
        )
    )
    return results[:top] if top > 0 else results


def public(rec):
    return {k: v for k, v in rec.items() if not k.startswith("_")}


def lacks_layout_note(rec):
    return rec.get("annotation") == "none"


def links_line(rec):
    links = rec.get("links") or {}
    parts = ["%s: %s" % (k, v) for k, v in links.items() if v]
    return "  ".join(parts) if parts else "(no links)"


def print_brief(rank, rec, score):
    flag = "SEC" if rec.get("security") else "   "
    role = rec.get("role") or "?"
    if rec.get("role2"):
        role += " / " + rec["role2"]
    print("%2d. [%s] %s  (%s, %s, %s)  score=%.1f%s" % (
        rank, flag, rec.get("id"), rec.get("venue", "?"), rec.get("tier", "?"), role, score,
        "  [no layout note]" if lacks_layout_note(rec) else ""))
    print("    %s" % rec.get("title", ""))
    if rec.get("claim"):
        print(textwrap.fill(rec["claim"], width=96, initial_indent="    claim:  ",
                            subsequent_indent="            "))
    if rec.get("layout"):
        print(textwrap.fill(rec["layout"], width=96, initial_indent="    layout: ",
                            subsequent_indent="            "))
    if rec.get("tags"):
        print("    tags:   %s" % ", ".join(rec["tags"]))
    if "atlas" in rec:
        print("    atlas:  " + json.dumps(rec["atlas"], ensure_ascii=False))


def print_full(rec):
    order = ["id", "title", "venue", "year", "tier", "role", "role2", "security",
             "claim", "layout", "tags", "style", "panel_description"]
    for key in order:
        if key not in rec:
            continue
        val = rec[key]
        if isinstance(val, list):
            val = ", ".join(str(v) for v in val)
        text = "%s" % val
        label = "%-18s" % (key + ":")
        if len(text) > 76:
            print(textwrap.fill(text, width=96, initial_indent=label,
                                subsequent_indent=" " * 18))
        else:
            print(label + text)
    print("%-18s%s" % ("links:", links_line(rec)))
    extra = [k for k in rec if k not in order and k != "links" and not k.startswith("_")]
    for key in extra:
        if key == "atlas":
            value = json.dumps(rec[key], ensure_ascii=False)
        elif isinstance(rec[key], list):
            value = ", ".join(str(v) for v in rec[key])
        else:
            value = as_text(rec[key])
        print("%-18s%s" % (key + ":", value))
    if rec.get("role") in ROLE_HINTS:
        print("%-18s%s" % ("role means:", ROLE_HINTS[rec["role"]]))


def build_parser():
    parser = argparse.ArgumentParser(
        prog="fig1_search.py",
        description=(
            "Offline search over Figure 1 exemplar metadata. Security-flagged records "
            "rank first unless --all is given. --gallery adds the gallery index, whose "
            "records have no layout description. No network access."
        ),
        epilog=(
            "Examples:\n"
            "  fig1_search.py --list-roles\n"
            "  fig1_search.py --role problem-setup --query \"prompt injection\" --top 5\n"
            "  fig1_search.py --role pipeline --tags jailbreak,threat-model --json\n"
            "  fig1_search.py --show iclr26-0022\n"
            "  fig1_search.py --gallery --role pipeline --query diffusion --all\n"
            "  fig1_search.py --gallery --show tcfg-iclr2023-03"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--role", choices=ROLES, help="figure role to filter on (matches role or role2)")
    parser.add_argument("--query", help="free-text query over title, tags, claim, layout, panel description")
    parser.add_argument("--tags", help="comma-separated tags; exact or partial tag matches boost ranking")
    parser.add_argument("--top", type=int, default=10, help="number of results (default 10; 0 = all)")
    parser.add_argument("--gallery", action="store_true",
                        help="also search the shipped gallery index: 3,449 metadata-only records from six "
                             "venues, 2023 to 2026, with tier and award marks and no layout descriptions")
    parser.add_argument("--corpus", nargs="+", metavar="JSONL", default=[],
                        help="extra local JSONL corpora (records without 'security' count as non-security)")
    parser.add_argument("--atlas-root", metavar="LOCAL_CHECKOUT",
                        help="join selected IDs to metadata from the pinned local Fig1-Atlas commit")
    parser.add_argument("--full-atlas", action="store_true",
                        help="also search the full frozen index from --atlas-root")
    parser.add_argument("--allow-role-fallback", action="store_true", help="allow unmatched exemplars of the selected role")
    parser.add_argument("--all", action="store_true", help="do not rank security-flagged records first")
    parser.add_argument("--json", action="store_true", help="emit JSON")
    parser.add_argument("--show", metavar="ID",
                        help="show one record in full (a tcfg- gallery ID needs --gallery)")
    parser.add_argument("--list-roles", action="store_true",
                        help="list roles with record counts (gallery records count only with --gallery)")
    return parser


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.top < 0:
        parser.error("--top must be >= 0")

    if args.full_atlas and not args.atlas_root:
        parser.error("--full-atlas requires --atlas-root LOCAL_CHECKOUT")
    if args.atlas_root and not os.path.exists(os.path.join(args.atlas_root, ".git")):
        parser.error("--atlas-root must be a local Git checkout directory")
    records = load_all(args.corpus, args.atlas_root, args.full_atlas, args.gallery)

    if args.list_roles:
        counts = Counter(r.get("role") for r in records)
        sec_counts = Counter(r.get("role") for r in records if r.get("security"))
        if args.json:
            print(json.dumps([
                {"role": r, "count": counts.get(r, 0), "security_count": sec_counts.get(r, 0),
                 "meaning": ROLE_HINTS[r]} for r in ROLES], indent=2))
        else:
            for r in ROLES:
                print("%-20s %4d records (%d security)  %s" % (
                    r, counts.get(r, 0), sec_counts.get(r, 0), ROLE_HINTS[r]))
        return 0

    if args.show:
        for rec in records:
            if str(rec.get("id")) == args.show:
                if args.atlas_root:
                    atlas_metadata([rec], args.atlas_root)
                if args.json:
                    print(json.dumps(public(rec), indent=2, ensure_ascii=False))
                else:
                    print_full(rec)
                return 0
        sys.stderr.write("fig1_search: no record with id %r%s\n" % (
            args.show, "" if args.gallery else " (gallery records need --gallery)"))
        return 1

    tags = [t.strip() for t in args.tags.split(",")] if args.tags else []
    results = search(records, args.role, args.query, tags, args.top, not args.all)
    fallback = False
    empty_query = args.query is not None and not tokens(args.query)
    empty_tags = args.tags is not None and not any(norm_tag(t) for t in tags)
    if empty_query or empty_tags:
        print("warning: query or tags contain no searchable terms; try English keywords", file=sys.stderr)
        if not tokens(args.query or "") and not any(norm_tag(t) for t in tags):
            results = []
    if not results and args.allow_role_fallback and args.role:
        fallback = True
        sys.stderr.write(
            "fig1_search: no %s record matched the query/tags; showing top %s exemplars "
            "without text matching.\n" % (args.role, args.role))
        results = search(records, args.role, None, None, args.top, not args.all)

    if args.atlas_root:
        atlas_metadata([rec for rec, _, _ in results], args.atlas_root)
    if args.json:
        out = []
        for rec, score, _ in results:
            item = public(rec)
            item["score"] = round(score, 2)
            out.append(item)
        envelope = {"results": out, "fallback": bool(results and fallback),
                    "match_mode": ("role_fallback" if fallback else "scored") if results else "empty"}
        if args.atlas_root:
            if not results:
                basis = "no_match"
            elif fallback:
                basis = "role_fallback"
            elif tokens(args.query or "") and any(norm_tag(tag) for tag in tags):
                basis = "query_or_tags"
            elif tokens(args.query or ""):
                basis = "query_terms"
            elif any(norm_tag(tag) for tag in tags):
                basis = "tags"
            else:
                basis = "role_only" if args.role else "catalog_browse"
            envelope["search_request"] = {"query": args.query, "tags": args.tags, "role": args.role,
                                          "match_basis": basis, "atlas_revision": ATLAS_REVISION}
        print(json.dumps(envelope, indent=2, ensure_ascii=False))
        return 0 if results else 1

    if not results:
        print("No matching records. Try fewer tags, a broader --query, or --all.")
        return 1
    for i, (rec, score, _) in enumerate(results, 1):
        print_brief(i, rec, score)
    print("\n%d result(s). Use --show ID for layout and panel details." % len(results))
    if any(lacks_layout_note(rec) for rec, _, _ in results):
        print("[no layout note] marks a metadata-only record. --show ID with the same corpus options "
              "prints its links; open the figure to study its layout.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
