#!/usr/bin/env python3
"""Check a local JSON review receipt and optionally gate its use on the current target."""
import argparse
import json
from pathlib import Path
import re
import sys

SUITE = Path(__file__).resolve().parents[3]
sys.dont_write_bytecode = True
sys.path.insert(0, str(SUITE / "skills/grounded-review-and-polish/scripts"))
from validate_findings import collect  # Use the suite's existing stdlib JSON Schema checks.

SCHEMA = SUITE / "resources/review_receipt_v1.json"
DECISIVE = {"supported", "bounded", "contradicted"}
FAMILY_PREFIXES = {
    "gpt": ("gpt", "o1", "o3", "o4", "codex", "astra", "chatgpt"),
    "claude": ("claude", "opus", "sonnet", "haiku", "fable"),
    "gemini": ("gemini",),
}
KNOWN_FAMILIES = set(FAMILY_PREFIXES)
RENDER_LOCATOR_RE = re.compile(
    r"(?:\.(?:png|jpe?g|webp|pdf)\b|sha256:|page\s+\d|\bp\.\s*\d|\bpanel\b|\bf\d+-r\d+\b)",
    re.IGNORECASE,
)
BARE_VERDICT_RESULTS = {
    "looks good", "good", "ok", "okay", "pass", "passed", "lgtm", "fine", "checked", "verified",
}
ROLE_EVIDENCE = {
    "citation_checker": {"source_read"},
    "scientific_reviewer": {"source_read", "recomputed"},
    "panel_reader": {"document_read"},
    "consistency_checker": {"document_read", "source_read", "recomputed"},
    "numeric_checker": {"recomputed"},
    "visual_checker": {"render_read"},
}


def known(model):
    return bool(model and model.strip().casefold() not in {"unknown", "unspecified", "none", "n/a"})


def unique_fields(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError(f"duplicate JSON field: {key}")
        obj[key] = value
    return obj


def observed_family(model):
    """Catch inconsistent metadata for unambiguous provider IDs. Other IDs stay opaque."""
    if not known(model):
        return None
    name = model.strip().lower().split("/")[-1]
    for family, prefixes in sorted(FAMILY_PREFIXES.items()):
        for prefix in prefixes:
            if name == prefix or name.startswith(prefix + "-") or name.startswith(prefix + "."):
                return family
    return None


def check_semantics(r):
    errors = []
    ran = r["actual_tool"] is not None
    if ran != (r["actual_model"] is not None):
        errors.append("actual_tool and actual_model must both be null when no reviewer ran")
    if r["run_status"] in {"completed", "partial"} and not ran:
        errors.append("completed or partial requires an actual reviewer tool")
    if not ran and (r["evidence_checked"] or r["first_pass"] != "unknown" or r["reviewer_family"] != "unknown"):
        errors.append("an unstarted review cannot record firsthand evidence, isolation or reviewer family")
    for model_key, family_key in [("maker_model", "maker_family"), ("actual_model", "reviewer_family")]:
        inferred = observed_family(r.get(model_key))
        if inferred and r[family_key] not in {inferred, "unknown"}:
            errors.append(f"{family_key} conflicts with {model_key}")
    if r["verdict"] == "bounded" and not known(r["scope_limit"]):
        errors.append("a bounded verdict must name its supported scope")
    if r["verdict"] in DECISIVE:
        kinds = {item["kind"] for item in r["evidence_checked"]}
        needed = ROLE_EVIDENCE.get(r["role"])
        if needed and not kinds.intersection(needed):
            errors.append(f"{r['role']} requires firsthand evidence of type " + " or ".join(sorted(needed)))
        if any(not known(item["locator"]) or not known(item["result"]) for item in r["evidence_checked"]):
            errors.append("a decisive verdict needs concrete evidence locators and results")
        for item in r["evidence_checked"]:
            if item["kind"] == "render_read":
                if not RENDER_LOCATOR_RE.search(item["locator"]):
                    errors.append("render_read requires a render artifact locator (file extension, sha256, page, or panel)")
                cleaned_result = re.sub(r"[.!?\s]+$", "", item["result"].strip().lower())
                if cleaned_result in BARE_VERDICT_RESULTS:
                    errors.append("render_read result cannot be a bare rubber-stamp; record concrete pixel/legend/value observations")
    return errors


def review_route(r):
    if r["actual_tool"] is None:
        return "not_run"
    if r["actual_tool"] != r["requested_tool"]:
        return "tool_changed"
    desired, actual = r["requested_model"], r["actual_model"]
    if not known(actual):
        return "model_unobserved"
    if desired is None:
        return "tool_matched_model_unpinned"
    return "matched" if desired == actual else "model_differs_from_request"


def check(r, schema, args):
    errors = [f"{p}: {msg}" for p, msg in collect(r, schema, schema, "$")]
    if not errors:
        errors = check_semantics(r)
    answer = {"valid": not errors, "errors": errors, "route": None, "run_status": None, "verdict": None,
              "target_matches": None, "revision_matches": None, "role_matches": None,
              "independent_check": False, "accepted": False, "gate_errors": []}
    if errors:
        return answer

    answer.update(route=review_route(r), run_status=r["run_status"], verdict=r["verdict"])
    answer["independent_check"] = (
        r["run_status"] == "completed" and r["verdict"] in DECISIVE and
        r["first_pass"] == "isolated" and known(r["actual_tool"]) and known(r["actual_model"]) and
        r["maker_family"] in KNOWN_FAMILIES and r["reviewer_family"] in KNOWN_FAMILIES and
        r["maker_family"] != r["reviewer_family"] and
        (not known(r.get("maker_model")) or r["maker_model"].strip().casefold() != r["actual_model"].strip().casefold())
    )
    for expected, field, flag in [(args.target, "target", "target_matches"),
                                  (args.input_revision, "input_revision", "revision_matches"),
                                  (args.role, "role", "role_matches")]:
        if expected is not None:
            answer[flag] = expected == r[field]
            if not answer[flag]:
                answer["gate_errors"].append(f"{field} mismatch")
    if args.require_independent and not answer["independent_check"]:
        answer["gate_errors"].append("no completed, evidenced, isolated cross-family check")
    if args.require_supported and r["verdict"] != "supported":
        answer["gate_errors"].append("target lacks an unqualified supported verdict")
    answer["accepted"] = not answer["gate_errors"]
    return answer


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("receipt", type=Path)
    parser.add_argument("--target", help="exact target identifier to which the receipt will be applied")
    parser.add_argument("--input-revision", help="exact version or digest of the complete frozen input")
    parser.add_argument("--role", help="require the named role for this review")
    parser.add_argument("--require-independent", action="store_true", help="require a recorded independent evidence check")
    parser.add_argument("--require-supported", action="store_true", help="require an unqualified supported verdict")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    try:
        r = json.loads(args.receipt.read_text(encoding="utf-8"), object_pairs_hook=unique_fields)
        schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
        answer = check(r, schema, args)
    except (OSError, UnicodeError, ValueError) as exc:
        print(f"Cannot read review receipt or schema: {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(answer, ensure_ascii=False))
    elif answer["accepted"]:
        print(f"Valid receipt: {answer['run_status']}, verdict={answer['verdict']}, route={answer['route']}")
    else:
        for message in answer["errors"] + answer["gate_errors"]:
            print(message, file=sys.stderr)
    return 0 if answer["accepted"] else 1


if __name__ == "__main__":
    sys.exit(main())
