#!/usr/bin/env python3
"""Plant layout defects in the invented paper, compile it, and write the answer key.

  plant_layout.py --defects all|none|L01,L03 --out DIR

Writes DIR/paper.tex: paper.tex with the chosen edits of defects.json applied. Each
edit replaces a string that occurs exactly once and leaves an invisible \\label named
after the defect. The source is then compiled twice with pdflatex (no shell escape),
the page of each label is read from paper.aux, and DIR/key.json is written:

  {"planted": [{"id", "kind", "accept_kinds", "terms", "page"}], "pages": N,
   "clean_pages": [pages without a planted defect], "controls": [{"id", "terms"}]}

The page of a defect is not fixed in defects.json, because the edits move text.
Without pdflatex only DIR/paper.tex is written, and the command stops with exit 2.

Exit codes: 0 done, 2 input error or no pdflatex.
"""

import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
DEFECTS_FILE = HERE / "defects.json"
# The kinds of page_check.py; evals/tests holds the two together.
KINDS = ("text_too_small", "overlap", "overflow", "color_only", "stranded_heading", "large_gap",
         "inconsistent_style", "other")
LABEL = "plant:"
PDFLATEX = ["pdflatex", "-interaction=nonstopmode", "-halt-on-error", "-no-shell-escape", "paper.tex"]
COMPILE_SECONDS = 300


class PlantError(Exception):
    pass


def words(value):
    return isinstance(value, list) and bool(value) and all(isinstance(w, str) and w and w == w.lower() for w in value)


def load_spec(path=DEFECTS_FILE):
    spec = json.loads(Path(path).read_text(encoding="utf-8"))
    marker = spec.get("marker")
    if not isinstance(marker, str) or not marker or not isinstance(spec.get("paper"), str):
        raise PlantError("%s needs paper (a file name) and marker (the text that stands for a defect's label)." % path)
    seen = set()
    for defect in spec.get("defects") or [None]:
        name = defect.get("id") if isinstance(defect, dict) else None
        if not isinstance(name, str) or not re.fullmatch(r"L[0-9]{2}", name) or name in seen:
            raise PlantError("%s: every defect needs its own id of the form L01." % path)
        seen.add(name)
        if defect.get("kind") not in KINDS[:-1]:
            raise PlantError("%s: kind must be one of %s." % (name, ", ".join(KINDS[:-1])))
        if not all(isinstance(defect.get(key), str) and defect[key] for key in ("find", "replace", "note")):
            raise PlantError("%s: find, replace and note must be nonempty strings." % name)
        if defect["replace"].count(marker) != 1 or marker in defect["find"]:
            raise PlantError("%s: replace must hold %s exactly once, and find must not hold it." % (name, marker))
        accept = defect.get("accept_kinds")
        if not isinstance(accept, list) or defect["kind"] not in accept or any(kind not in KINDS for kind in accept):
            raise PlantError("%s: accept_kinds must be kinds of the page check and include %s." % (name, defect["kind"]))
        if not words(defect.get("terms")):
            raise PlantError("%s: terms must be a nonempty list of lowercase strings." % name)
    for control in spec.get("controls") or [None]:
        if not isinstance(control, dict) or not isinstance(control.get("id"), str) or not words(control.get("terms")):
            raise PlantError("%s: every control needs an id and a nonempty list of lowercase terms." % path)
    return spec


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


def plant_text(clean, spec, planted):
    """The paper with the chosen edits, applied in the order of defects.json."""
    text = clean
    for defect in planted:
        count = text.count(defect["find"])
        if count != 1:
            raise PlantError("%s: its find string occurs %d times in the paper, not once." % (defect["id"], count))
        label = "\\label{%s%s}" % (LABEL, defect["id"])
        text = text.replace(defect["find"], defect["replace"].replace(spec["marker"], label))
    return text


def compile_paper(directory):
    """Run pdflatex twice in `directory`; return the number of pages of paper.pdf."""
    for _ in range(2):
        try:
            done = subprocess.run(PDFLATEX, cwd=str(directory), capture_output=True, text=True, errors="replace",
                                  timeout=COMPILE_SECONDS)
        except subprocess.TimeoutExpired:
            raise PlantError("pdflatex did not finish within %d seconds in %s." % (COMPILE_SECONDS, directory))
        if done.returncode != 0:
            raise PlantError("pdflatex failed in %s (exit %d):\n%s"
                             % (directory, done.returncode, "\n".join(done.stdout.splitlines()[-15:])))
    log = (directory / "paper.log").read_text(encoding="utf-8", errors="replace")
    match = re.search(r"Output written on paper\.pdf \(([0-9]+) pages?", log)
    if match is None:
        raise PlantError("%s does not say how many pages were written." % (directory / "paper.log"))
    return int(match.group(1))


def label_pages(aux_text):
    """{defect id: page} from the \\newlabel lines that the planted labels leave in paper.aux."""
    return {name: int(page) for name, page in
            re.findall(r"\\newlabel\{%s(L[0-9]{2})\}\{\{[^{}]*\}\{([0-9]+)\}" % re.escape(LABEL), aux_text)}


def build_key(spec, planted, pages_of, page_count):
    missing = [defect["id"] for defect in planted if defect["id"] not in pages_of]
    if missing:
        raise PlantError("paper.aux has no page for %s; the label of that edit was not typeset." % ", ".join(missing))
    rows = [{"id": defect["id"], "kind": defect["kind"], "accept_kinds": defect["accept_kinds"],
             "terms": defect["terms"], "page": pages_of[defect["id"]]} for defect in planted]
    taken = {row["page"] for row in rows}
    return {"planted": rows, "pages": page_count,
            "clean_pages": [page for page in range(1, page_count + 1) if page not in taken],
            "controls": [{"id": control["id"], "terms": control["terms"]} for control in spec["controls"]]}


def plant(wanted, out_dir, defects_file=DEFECTS_FILE):
    """Write out_dir/paper.tex; with pdflatex also compile it and write out_dir/key.json. Returns the key or None."""
    spec = load_spec(defects_file)
    planted = choose(spec, wanted)
    clean = (Path(defects_file).parent / spec["paper"]).read_text(encoding="utf-8")
    text = plant_text(clean, spec, planted)
    out_dir = Path(out_dir)
    if out_dir.exists() and (not out_dir.is_dir() or any(out_dir.iterdir())):
        raise PlantError("--out %s is not an empty directory; choose a new one." % out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    with open(out_dir / "paper.tex", "w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)
    if shutil.which("pdflatex") is None:
        return None
    page_count = compile_paper(out_dir)
    key = build_key(spec, planted, label_pages((out_dir / "paper.aux").read_text(encoding="utf-8", errors="replace")),
                    page_count)
    with open(out_dir / "key.json", "x", encoding="utf-8") as handle:
        json.dump(key, handle, indent=2)
        handle.write("\n")
    return key


def main(argv=None):
    parser = argparse.ArgumentParser(prog="plant_layout.py", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--defects", required=True, metavar="all|none|L01,L03",
                        help="Which defects of defects.json to plant.")
    parser.add_argument("--out", required=True, metavar="DIR", help="Empty or new directory for paper.tex, the build and key.json.")
    args = parser.parse_args(argv)
    try:
        key = plant(args.defects, args.out)
    except (PlantError, OSError, UnicodeError, ValueError) as exc:
        sys.stderr.write("plant_layout: error: %s\n" % exc)
        return 2
    if key is None:
        sys.stderr.write("plant_layout: error: pdflatex is not on PATH. %s was written and not compiled, so there is "
                         "no key.json. Install a TeX distribution and run again into a new directory.\n"
                         % (Path(args.out) / "paper.tex"))
        return 2
    print("%d page(s); planted %s; pages without a planted defect: %s -> %s"
          % (key["pages"], ", ".join("%s on page %d" % (row["id"], row["page"]) for row in key["planted"]) or "nothing",
             ", ".join(str(page) for page in key["clean_pages"]) or "none", Path(args.out) / "key.json"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
