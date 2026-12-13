#!/usr/bin/env python3
"""Plant defects that break Paragraph Contracts of the invented manuscript, and write the answer key.

  plant_contracts.py --defects all|none|K01,K03 --out DIR

Writes DIR/manuscript.md: manuscript.md with the chosen edits of defects.json applied.
Each edit replaces a string that occurs exactly once. An edit deletes, moves, or
rewrites an earlier sentence that supplies what one contract's entry_knowledge names,
so the contract, which is left as it is, is no longer true of the text. DIR/key.json is

  {"planted": [{"id", "contract", "spans", "asks"}], "not_planted": [the same, for the other defects],
   "controls": [contract ids no planted defect breaks],
   "contracts": {contract id: the opening words of its paragraph}}

A span is an exact string inside the contract's paragraph where the thing that is no
longer supplied is used. An ask is a regular expression for what a reader who lacks
that thing says about the span. The openings come from map.json; block ids are left to
the harness, because they change when an edit removes a block.

Exit codes: 0 done, 2 input error.
"""

import argparse
import json
import re
import sys
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
DEFECTS_FILE = HERE / "defects.json"
OPENING_WORDS = 8


class PlantError(Exception):
    pass


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def steps(defect):
    """The replacements of one defect, in order: its own find and replace, then those under "more"."""
    return [defect] + list(defect.get("more", []))


def load_spec(path=DEFECTS_FILE):
    """defects.json with the map and the contract ids it names: (spec, {contract id: opening}, [contract ids])."""
    path = Path(path)
    spec = read_json(path)
    if not all(isinstance(spec.get(key), str) for key in ("manuscript", "map", "contracts")):
        raise PlantError("%s needs manuscript, map and contracts (paths beside it)." % path)
    mapping = read_json(path.parent / spec["map"])
    contracts = sorted(read_json(file)["id"] for file in (path.parent / spec["contracts"]).glob("*.json"))
    if sorted(mapping) != contracts:
        raise PlantError("%s and the contracts directory do not name the same contracts." % spec["map"])
    short = [name for name, opening in mapping.items() if not isinstance(opening, str) or len(opening.split()) < OPENING_WORDS]
    if short:
        raise PlantError("map.json: the opening of %s has fewer than %d words." % (", ".join(short), OPENING_WORDS))
    seen = set()
    for defect in spec.get("defects") or [None]:
        name = defect.get("id") if isinstance(defect, dict) else None
        if not isinstance(name, str) or not re.fullmatch(r"K[0-9]{2}", name) or name in seen:
            raise PlantError("%s: every defect needs its own id of the form K01." % path)
        seen.add(name)
        if defect.get("contract") not in mapping:
            raise PlantError("%s: contract %r is not in map.json." % (name, defect.get("contract")))
        for step in steps(defect):
            if not (isinstance(step, dict) and isinstance(step.get("find"), str) and step["find"]
                    and isinstance(step.get("replace"), str)):
                raise PlantError("%s: every edit needs a nonempty find and a replace string." % name)
        spans = defect.get("spans")
        if not isinstance(spans, list) or not spans or not all(isinstance(span, str) and span for span in spans):
            raise PlantError("%s: spans must be a nonempty list of strings." % name)
        asks = defect.get("asks")
        if not isinstance(asks, list) or not asks or not all(isinstance(ask, str) and ask for ask in asks):
            raise PlantError("%s: asks must be a nonempty list of regular expressions." % name)
        for ask in asks:
            try:
                re.compile(ask)
            except re.error as exc:
                raise PlantError("%s: asks holds a pattern that does not compile: %r (%s)" % (name, ask, exc))
    return spec, mapping, contracts


def choose(spec, wanted):
    if wanted == "all":
        return list(spec["defects"])
    if wanted == "none":
        return []
    names = [part.strip() for part in wanted.split(",")]
    by_id = {defect["id"]: defect for defect in spec["defects"]}
    unknown = [name for name in names if name not in by_id]
    if unknown or len(set(names)) != len(names):
        raise PlantError("--defects takes all, none, or distinct ids of defects.json separated by commas; not usable: %s."
                         % (", ".join(unknown) or wanted))
    return [defect for defect in spec["defects"] if defect["id"] in names]


def plant_text(clean, planted):
    """The manuscript with the chosen edits, applied in the order of defects.json."""
    text = clean
    for defect in planted:
        for step in steps(defect):
            count = text.count(step["find"])
            if count != 1:
                raise PlantError("%s: a find string occurs %d times in the manuscript, not once: %r"
                                 % (defect["id"], count, step["find"][:60]))
            text = text.replace(step["find"], step["replace"])
    return text


def paragraph_of(text, opening):
    """The one block (a run of nonblank lines) that starts with `opening`."""
    blocks = [block for block in re.split(r"\n[ \t]*\n", text.strip("\n")) if block.startswith(opening)]
    if len(blocks) != 1:
        raise PlantError("%d paragraphs start with %r; a map opening must name exactly one." % (len(blocks), opening))
    return blocks[0]


def key_row(text, defect, mapping):
    paragraph = paragraph_of(text, mapping[defect["contract"]])
    outside = [span for span in defect["spans"] if span not in paragraph]
    if outside:
        raise PlantError("%s: the span %r is not in the paragraph of contract %s."
                         % (defect["id"], outside[0], defect["contract"]))
    return {"id": defect["id"], "contract": defect["contract"], "spans": defect["spans"], "asks": defect["asks"]}


def build_key(text, planted, mapping, defects):
    rows = [key_row(text, defect, mapping) for defect in planted]
    names = {row["id"] for row in rows}
    for opening in mapping.values():
        paragraph_of(text, opening)
    broken = {row["contract"] for row in rows}
    return {"planted": rows, "not_planted": [key_row(text, defect, mapping) for defect in defects if defect["id"] not in names],
            "controls": [name for name in mapping if name not in broken], "contracts": mapping}


def planted_text(wanted, defects_file=DEFECTS_FILE):
    """(manuscript text, key) for the chosen defects, with nothing written."""
    spec, mapping, _ = load_spec(defects_file)
    planted = choose(spec, wanted)
    with open(Path(defects_file).parent / spec["manuscript"], "r", encoding="utf-8", newline="") as handle:
        clean = handle.read()
    text = plant_text(clean, planted)
    return text, build_key(text, planted, mapping, spec["defects"])


def plant(wanted, out_dir, defects_file=DEFECTS_FILE):
    text, key = planted_text(wanted, defects_file)
    out_dir = Path(out_dir)
    if out_dir.exists() and (not out_dir.is_dir() or any(out_dir.iterdir())):
        raise PlantError("--out %s is not an empty directory; choose a new one." % out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    with open(out_dir / "manuscript.md", "w", encoding="utf-8", newline="") as handle:
        handle.write(text)
    with open(out_dir / "key.json", "w", encoding="utf-8") as handle:
        json.dump(key, handle, indent=2, ensure_ascii=False)
        handle.write("\n")
    return key


def main(argv=None):
    parser = argparse.ArgumentParser(prog="plant_contracts.py", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--defects", required=True, metavar="all|none|K01,K03",
                        help="Which defects of defects.json to plant.")
    parser.add_argument("--out", required=True, metavar="DIR", help="Empty or new directory for manuscript.md and key.json.")
    args = parser.parse_args(argv)
    try:
        key = plant(args.defects, args.out)
    except (PlantError, OSError, UnicodeError, ValueError, KeyError) as exc:
        sys.stderr.write("plant_contracts: error: %s\n" % exc)
        return 2
    print("planted %s; control contracts: %s -> %s"
          % (", ".join("%s (breaks %s)" % (row["id"], row["contract"]) for row in key["planted"]) or "nothing",
             ", ".join(key["controls"]), Path(args.out) / "key.json"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
