#!/usr/bin/env python3
"""Verification suite for the fu-research-suite plugin (build-spec.md section 7).

Stdlib only. Run: python3 tests/test_suite.py
Exit status 0 when every check passes, 1 otherwise.
"""
import atexit
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

os.environ.setdefault("PYTHONDONTWRITEBYTECODE", "1")
sys.dont_write_bytecode = True
ROOT = Path(os.environ.get("FU_RESEARCH_SUITE_ROOT", Path(__file__).resolve().parents[1] / "fu-research-suite")).resolve()
PY = sys.executable

MANIFEST = """
plugin.json README.md NOTICE.md assets/logo.svg rules/AGENTS.md
resources/claim_ladder.yaml resources/expression_audit_e1_e7.yaml
resources/change_report_7axis.json resources/finding_schema.json
resources/executor_handoff_schema.json resources/fig1_security_subset.jsonl
resources/pitfalls/arp22_ml_sec.yaml resources/pitfalls/kouwe19_bench.yaml
resources/pitfalls/grant_antipatterns.yaml
resources/venues/sp.yaml resources/venues/usenix.yaml resources/venues/ccs.yaml
resources/venues/ndss.yaml resources/venues/iclr.yaml resources/venues/neurips.yaml
resources/venues/jae.yaml
resources/funders/nsf_pappg.yaml resources/funders/nsf_satc.yaml
resources/funders/nsf_career.yaml resources/funders/darpa.yaml
skills/research-orchestrator/SKILL.md
skills/research-orchestrator/references/executor-dispatch.md
skills/research-orchestrator/references/rka-3.1-playbook.md
skills/research-orchestrator/references/authoring-ir-guide.md
skills/research-orchestrator/references/pi-choice.md
skills/syssec-paper-guide/SKILL.md
skills/syssec-paper-guide/references/prose-craft-syssec.md
skills/syssec-paper-guide/references/threat-model-eval.md
skills/syssec-paper-guide/references/ethics-openscience.md
skills/syssec-paper-guide/references/fig1-roles-security.md
skills/syssec-paper-guide/scripts/fig1_search.py
skills/grant-proposal-guide/SKILL.md
skills/grant-proposal-guide/references/prose-craft-grants.md
skills/grant-proposal-guide/references/nsf-satc-career.md
skills/grant-proposal-guide/references/darpa-coherence.md
skills/grounded-review-and-polish/SKILL.md
skills/grounded-review-and-polish/references/term-and-style.md
skills/grounded-review-and-polish/references/panel-pc-rebuttal.md
skills/grounded-review-and-polish/scripts/verify_prose_fidelity.py
skills/grounded-review-and-polish/scripts/validate_findings.py
skills/grounded-review-and-polish/scripts/preview_revision.py
skills/grounded-review-and-polish/references/revise-existing-manuscript.md
skills/grounded-review-and-polish/references/writer-handoff.md
resources/review_receipt_v1.json
skills/research-orchestrator/references/review-receipts.md
skills/research-orchestrator/scripts/validate_review_receipt.py
skills/grant-proposal-guide/references/proposal-exchange.md
skills/grounded-review-and-polish/references/paper-rebuttal-exchange.md
skills/syssec-paper-guide/references/figure-production.md
resources/figure_gallery_index.jsonl
skills/syssec-paper-guide/scripts/build_gallery_index.py
skills/grounded-review-and-polish/vendor/review-academic-writing/VENDOR.json
skills/grounded-review-and-polish/scripts/first_reading.py
skills/grounded-review-and-polish/references/first-reading-check.md
skills/grounded-review-and-polish/scripts/page_check.py
resources/page_check_prompt.txt
""".split()

SKILLS = ["research-orchestrator", "syssec-paper-guide",
          "grant-proposal-guide", "grounded-review-and-polish"]
SCRIPTS = ["skills/grounded-review-and-polish/scripts/preview_revision.py",
           "skills/research-orchestrator/scripts/validate_review_receipt.py",
           "skills/syssec-paper-guide/scripts/fig1_search.py",
           "skills/syssec-paper-guide/scripts/build_gallery_index.py",
           "skills/grounded-review-and-polish/scripts/verify_prose_fidelity.py",
           "skills/grounded-review-and-polish/scripts/validate_findings.py",
           "skills/grounded-review-and-polish/scripts/first_reading.py",
           "skills/grounded-review-and-polish/scripts/page_check.py"]

results = []


def check(name, ok, detail=""):
    results.append((name, bool(ok), detail))
    print("[%s] %s%s" % ("PASS" if ok else "FAIL", name, (" -- " + detail) if detail and not ok else ""))


def run(args, cwd=None):
    p = subprocess.run([PY] + [str(a) for a in args], capture_output=True, text=True,
                       cwd=cwd, env={k: v for k, v in os.environ.items()}, timeout=60)
    return p.returncode, p.stdout, p.stderr


def words(text):
    return len(text.split())


def frontmatter(text):
    if not text.startswith("---\n"):
        return None, text
    end = text.find("\n---", 4)
    if end < 0:
        return None, text
    fm = {}
    for line in text[4:end].splitlines():
        if not line.strip():
            continue
        m = re.match(r"^([A-Za-z_][\w-]*):\s*(.*)$", line)
        if not m:
            fm.setdefault("__bad__", []).append(line)
            continue
        fm[m.group(1)] = m.group(2).strip().strip('"').strip("'")
    return fm, text[end + 4:]


# 0. Manifest ---------------------------------------------------------------
missing = [m for m in MANIFEST if not (ROOT / m).is_file() or (ROOT / m).stat().st_size == 0]
check("0. manifest: all %d files exist and are non-empty" % len(MANIFEST), not missing, str(missing))

# 1. plugin.json + logo -----------------------------------------------------
try:
    pj = json.loads((ROOT / "plugin.json").read_text())
    allowed = {"name", "displayName", "version", "author", "description", "logo", "suggestedPrompts"}
    check("1a. plugin.json keys are exactly the allowed set", set(pj) == allowed, str(set(pj) ^ allowed))
    check("1b. plugin.json values", pj.get("name") == "fu-research-suite" and pj.get("version") == "1.4.0"
          and pj.get("logo") == "assets/logo.svg" and isinstance(pj.get("suggestedPrompts"), list)
          and len(pj["suggestedPrompts"]) == 3, json.dumps(pj)[:200])
except Exception as e:  # noqa: BLE001
    check("1a. plugin.json parses", False, repr(e))
try:
    svg = ET.parse(str(ROOT / "assets/logo.svg")).getroot()
    check("1c. logo.svg is valid SVG with 0 0 128 128 viewBox",
          svg.tag.endswith("svg") and svg.get("viewBox") == "0 0 128 128", svg.tag)
except Exception as e:  # noqa: BLE001
    check("1c. logo.svg parses", False, repr(e))

# 2. AGENTS.md ----------------------------------------------------------------
agents = (ROOT / "rules/AGENTS.md").read_text()
check("2a. AGENTS.md has no YAML frontmatter", not agents.lstrip().startswith("---"))
check("2b. AGENTS.md <= 350 words", words(agents) <= 350, "%d words" % words(agents))
check("2c. AGENTS.md routes all 4 skills", all(s in agents for s in SKILLS))

# 3. SKILL.md frontmatter + links ---------------------------------------------
for s in SKILLS:
    p = ROOT / "skills" / s / "SKILL.md"
    if not p.is_file():
        check("3. %s SKILL.md exists" % s, False)
        continue
    fm, body = frontmatter(p.read_text())
    ok = fm is not None and set(fm) == {"name", "description"} and fm["name"] == s and len(fm["description"]) > 40
    check("3a. %s frontmatter has only valid name+description" % s, ok, str(fm))
    n = words(body)
    check("3b. %s body 600-1,200 words" % s, 600 <= n <= 1200, "%d words" % n)

link_re = re.compile(r"\[[^\]]*\]\(((?:\./|\.\./)[^)\s#]*)(?:#[^)]*)?\)")
broken = []
md_files = sorted(ROOT.rglob("*.md"))
for md in md_files:
    for target in link_re.findall(md.read_text()):
        if not (md.parent / target).resolve().exists():
            broken.append("%s -> %s" % (md.relative_to(ROOT), target))
check("3c. every relative Markdown link in %d .md files resolves" % len(md_files), not broken,
      "; ".join(broken[:10]))

# Depth requirements for the prose-craft manuals.
for rel in ["skills/syssec-paper-guide/references/prose-craft-syssec.md",
            "skills/grant-proposal-guide/references/prose-craft-grants.md"]:
    p = ROOT / rel
    n = words(p.read_text()) if p.is_file() else 0
    txt = p.read_text() if p.is_file() else ""
    check("3d. %s is 1,500-2,500 words with Before/After examples" % Path(rel).name,
          1500 <= n <= 2500 and "Before" in txt and "After" in txt, "%d words" % n)

# 4. resources parse ------------------------------------------------------------
bad = []
nres = 0
for f in sorted((ROOT / "resources").rglob("*")):
    if f.suffix in (".json", ".yaml"):
        nres += 1
        try:
            json.loads(f.read_text())  # .yaml files are JSON-compatible YAML 1.2
        except Exception as e:  # noqa: BLE001
            bad.append("%s: %s" % (f.relative_to(ROOT), e))
check("4a. all %d resources/*.json|*.yaml parse" % nres, not bad and nres >= 18, "; ".join(bad))
for f in list((ROOT / "resources/venues").glob("*.yaml")) + list((ROOT / "resources/funders").glob("*.yaml")):
    try:
        d = json.loads(f.read_text())
        ok = list(d)[0] == "cfp_override_rule" and "live call rules override" in d["cfp_override_rule"]
    except Exception:  # noqa: BLE001
        ok = False
    check("4b. %s starts with cfp_override_rule" % f.relative_to(ROOT), ok)
try:
    arp = json.dumps(json.loads((ROOT / "resources/pitfalls/arp22_ml_sec.yaml").read_text()))
    kouwe = json.dumps(json.loads((ROOT / "resources/pitfalls/kouwe19_bench.yaml").read_text()))
    ga = json.dumps(json.loads((ROOT / "resources/pitfalls/grant_antipatterns.yaml").read_text()))
    check("4c. Arp'22 lists P1-P10", all('"P%d"' % i in arp for i in range(1, 11)))
    kids = ["A1", "A2", "A3", "B1", "B2", "B3", "B4", "B5", "C1", "C2", "C3", "D1", "D2", "D3",
            "E1", "E2", "E3", "E4", "F1", "F2", "F3", "F4"]
    check("4d. Kouwe'19 lists all 22 flaws", all('"%s"' % k in kouwe for k in kids))
    check("4e. grant antipatterns GA-01..GA-10", all('"GA-%02d"' % i in ga for i in range(1, 11)))
except Exception as e:  # noqa: BLE001
    check("4c-e. pitfalls readable", False, repr(e))
nrec = sum(1 for _ in (ROOT / "resources/fig1_security_subset.jsonl").open())
size = (ROOT / "resources/fig1_security_subset.jsonl").stat().st_size
check("4f. fig1 subset has 250-400 records, <= ~350 KB", 250 <= nrec <= 400 and size <= 360000,
      "%d records, %d bytes" % (nrec, size))

# Scripts: executable + --help
for s in SCRIPTS:
    p = ROOT / s
    rc, out, err = run([p, "--help"]) if p.is_file() else (99, "", "missing")
    check("5x. %s executable and --help works" % Path(s).name,
          p.is_file() and os.access(str(p), os.X_OK) and rc == 0 and "usage" in out.lower(), err[-200:])

# 5. fig1_search ---------------------------------------------------------------------
FIG = ROOT / "skills/syssec-paper-guide/scripts/fig1_search.py"
for offline in (FIG, FIG.with_name("build_gallery_index.py")):
    src = offline.read_text() if offline.is_file() else ""
    check("5a. %s imports no network modules" % offline.name,
          not re.search(r"^\s*(import|from)\s+(urllib|http|socket|requests|ssl)\b", src, re.M))
rc, out, err = run([FIG, "--query", "attack", "--top", "5", "--json"])
try:
    hits = json.loads(out)
    hits = hits.get("results", hits) if isinstance(hits, dict) else hits
    ok = rc == 0 and 1 <= len(hits) <= 5 and all(h.get("security") for h in hits)
except Exception as e:  # noqa: BLE001
    hits, ok = [], False
    err += repr(e)
check("5b. fig1_search --query attack returns security exemplars", ok, (err or out)[-300:])
rc, out2, err = run([FIG, "--role", "teaser-result", "--top", "3"])
check("5c. fig1_search --role works", rc == 0 and out2.strip(), err[-200:])
if hits:
    rid = hits[0]["id"]
    rc, out3, err = run([FIG, "--show", rid])
    check("5d. fig1_search --show prints full record with link",
          rc == 0 and rid in out3 and ("arxiv" in out3.lower() or "openreview" in out3.lower()), err[-200:])
rc, out4, err = run([FIG, "--list-roles"])
check("5e. fig1_search --list-roles lists 8 roles",
      rc == 0 and all(r in out4 for r in ["problem-setup", "prior-vs-ours", "concept", "overview-framework",
                                         "pipeline", "teaser-result", "analysis-finding", "before-after"]))

# 6. verify_prose_fidelity -------------------------------------------------------------
VPF = ROOT / "skills/grounded-review-and-polish/scripts/verify_prose_fidelity.py"
scratch = tempfile.TemporaryDirectory(prefix="fu-suite-test-")
atexit.register(scratch.cleanup)
tmp = Path(scratch.name)
BASE = (r"Our monitor flags relay attempts in > 3,000 BLE sessions with a median latency of 12 ms "
        r"\cite{arp2022dos, kouwe2019sok}. The overhead stays below 4.2\% on the hub (Figure~\ref{fig:overview})." "\n")
(tmp / "before.tex").write_text(BASE)
(tmp / "drift.tex").write_text(BASE.replace("> 3,000", "3,000"))
(tmp / "cite.tex").write_text(BASE.replace("arp2022dos", "arp2022do"))
(tmp / "todo.tex").write_text(BASE + "\\TODO{RKA:missing}\n")
(tmp / "clean.tex").write_text(
    r"With a median latency of 12 ms, our monitor flags relay attempts in > 3,000 BLE sessions "
    r"\cite{arp2022dos, kouwe2019sok}. On the hub, its overhead stays below 4.2\% (Figure~\ref{fig:overview})." "\n")
rc, out, err = run([VPF, "diff", "--before", tmp / "before.tex", "--after", tmp / "drift.tex", "--json"])
check("6a. diff catches H1 comparator drift (> 3,000 -> 3,000)", rc == 1 and ("3,000" in out or "3000" in out),
      "rc=%d %s" % (rc, (out + err)[-300:]))
rc, out, err = run([VPF, "diff", "--before", tmp / "before.tex", "--after", tmp / "cite.tex", "--json"])
check("6b. diff catches mutated \\cite key", rc == 1 and "arp2022dos" in out, "rc=%d %s" % (rc, (out + err)[-300:]))
rc, out, err = run([VPF, "diff", "--before", tmp / "before.tex", "--after", tmp / "todo.tex"])
check("6c. diff catches new \\TODO", rc == 1 and "TODO" in out, "rc=%d %s" % (rc, (out + err)[-300:]))
rc, out, err = run([VPF, "scan", tmp / "todo.tex"])
check("6d. scan catches unresolved \\TODO{RKA:missing}", rc == 1 and "TODO" in out, "rc=%d %s" % (rc, (out + err)[-300:]))
rc, out, err = run([VPF, "diff", "--before", tmp / "before.tex", "--after", tmp / "clean.tex"])
check("6e. diff passes a clean meaning-preserving edit", rc == 0, "rc=%d %s" % (rc, (out + err)[-400:]))
locks = {"term_locks": [{"canonical": "relay attack", "allowed_forms": ["relay attack", "relay attempt"],
                         "abbreviation": None, "disallowed_equivalences": ["replay attack"],
                         "definition": "forwarding live BLE frames between a distant key and the lock",
                         "scope": "paper"}]}
(tmp / "locks.json").write_text(json.dumps(locks))
(tmp / "term.tex").write_text(BASE.replace("relay attempts", "replay attack attempts"))
rc, out, err = run([VPF, "diff", "--before", tmp / "before.tex", "--after", tmp / "term.tex",
                    "--term-locks", tmp / "locks.json"])
check("6f. diff catches Term Lock disallowed equivalence", rc == 1 and "replay attack" in out.lower(),
      "rc=%d %s" % (rc, (out + err)[-300:]))
(tmp / "chat.tex").write_text("Certainly! Here is the revised paragraph:\n```latex\n" + BASE + "```\n")
rc, out, err = run([VPF, "scan", tmp / "chat.tex"])
check("6g. scan catches E6 chat residue", rc == 1, "rc=%d %s" % (rc, (out + err)[-300:]))
(tmp / "venue.tex").write_text("\\section{Introduction}\n" + BASE + "\\section{Evaluation}\nText.\n")
rc, out, err = run([VPF, "scan", tmp / "venue.tex", "--venue", "usenix", "--json"])
check("6h. scan --venue usenix reports missing required sections", rc == 1 and "ethic" in out.lower(),
      "rc=%d %s" % (rc, (out + err)[-300:]))

# 7. validate_findings -------------------------------------------------------------
VF = ROOT / "skills/grounded-review-and-polish/scripts/validate_findings.py"
good = [{
    "id": "F-001", "severity": "MAJOR", "responsible_layer": "expression", "category": "EXPR-H1",
    "exact_quote": "flags relay attempts in > 3,000 BLE sessions",
    "location": "before.tex:1", "basis_id": "H1",
    "reader_consequence": "A reader could take the lower bound as an exact count.",
    "uncertainty": "low", "protected_meaning": "The count is a lower bound.",
    "repair_options": ["Keep the comparator: 'more than 3,000 BLE sessions'."],
    "rka_refs": ["obs_example01"]}]
bad_quote = [dict(good[0], id="F-002", exact_quote="eliminates every relay attack on all smart locks")]
bad_layer = [dict(good[0], id="F-003", responsible_layer="vibes")]
for name, data in [("good", good), ("halluc", bad_quote), ("layer", bad_layer)]:
    (tmp / ("f_%s.json" % name)).write_text(json.dumps(data))
rc, out, err = run([VF, tmp / "f_good.json", "--manuscript", tmp / "before.tex"])
check("7a. validate_findings accepts a valid anchored finding", rc == 0, "rc=%d %s" % (rc, (out + err)[-300:]))
rc, out, err = run([VF, tmp / "f_halluc.json", "--manuscript", tmp / "before.tex"])
check("7b. validate_findings rejects a hallucinated exact_quote", rc == 1, "rc=%d %s" % (rc, (out + err)[-300:]))
rc, out, err = run([VF, tmp / "f_layer.json"])
check("7c. validate_findings rejects an invalid responsible_layer", rc == 1, "rc=%d %s" % (rc, (out + err)[-300:]))

# 8. Hygiene ----------------------------------------------------------------------------
forbidden = ["HF_TOKEN", "K-Dense", "K-dense", "KDense"]
hits8 = []
broken_links = []
for f in ROOT.rglob("*"):
    if f.is_symlink() and not f.exists():
        broken_links.append(str(f.relative_to(ROOT)))
    if f.is_file():
        t = f.read_text(errors="ignore")
        for w in forbidden:
            if w in t:
                hits8.append("%s:%s" % (f.relative_to(ROOT), w))
check("8a. no HF_TOKEN / K-Dense strings anywhere in plugin", not hits8, "; ".join(hits8))
check("8b. no broken symlinks", not broken_links, "; ".join(broken_links))
# The pinned copy is listed by its own VENDOR.json; tests/test_first_reading.py checks every byte of it.
VENDOR = "skills/grounded-review-and-polish/vendor/review-academic-writing/"
pinned = {VENDOR + name for name in json.loads((ROOT / VENDOR / "VENDOR.json").read_text())["files"]}
extra = [str(f.relative_to(ROOT)) for f in ROOT.rglob("*") if f.is_file()
         and str(f.relative_to(ROOT)) not in MANIFEST and str(f.relative_to(ROOT)) not in pinned]
check("8c. no files outside the manifest", not extra, "; ".join(extra))
check("8d. tests live outside the plugin root", not (ROOT / "tests").exists())

# v1.1 public CLI regressions. Each case checks the outcome and the reason.
def cli_json(arguments, expected):
    status, out, err = run(arguments)
    try:
        payload = json.loads(out)
    except ValueError:
        return False, {}, (out + err)[-700:]
    return status == expected, payload, (out + err)[-700:]


def diff_case(name, before, after, expected, fragment="H1-", suffix=".tex"):
    a, b = tmp / ("old" + suffix), tmp / ("new" + suffix)
    a.write_text(before)
    b.write_text(after)
    ok, data, detail = cli_json([VPF, "diff", "--before", a, "--after", b, "--json"], expected)
    codes = [f["check"] for f in data.get("findings", [])]
    check("diff: " + name, ok and (any(fragment in c for c in codes) if expected else not codes), detail)


for wrapper in (r"\textcolor{red}", r"\colorbox{blue}", r"\multicolumn{2}{c}", r"\multirow{3}{*}",
                r"\href{https://example.org/404}", r"\textbf", r"\emph"):
    diff_case(wrapper + " visible quantity", wrapper + r"{\emph{95.3\%}}", wrapper + r"{\emph{99.9\%}}", 1)
diff_case("invisible layout arguments", r"\multicolumn{2}{c}{10}", r"\multicolumn{3}{l}{10}", 0)
for macro in (r"\newcommand{\countX}", r"\def\countX"):
    doc = macro + "{1284}\n" + r"\begin{document}Count \countX.\end{document}"
    diff_case("preamble " + macro, doc, doc.replace("1284", "2568"), 1)
for unit in ("KiB", "MiB", "GiB"):
    diff_case("binary vs decimal " + unit, "8 " + unit, "8 " + unit.replace("i", ""), 1)
for before, after in [
    ("12 MS", "12 milliseconds"), ("8 ms", "0.008 s"), ("5 mBpS", "5 Mbps"),
    (r"5--10\%", r"5 to 10\%"), (r"5–10\%", r"5--10\%"),
    (r"$3 \pm 1$ ms", "3 ± 1 ms"), ("over\n3", "> 3"),
    ("3 or more", "at least 3"), ("3 or less", "at most 3"), ("3+", "at least 3")
]:
    diff_case(before + " equivalent", before, after, 0)
for before, after in [
    ("10K tokens", "10M tokens"), ("1.5M devices", "1.8M devices"), ("2B flows", "2 flows"),
    ("$3 < x$", "$3 > x$"), ("$1 < x < 3$", "$1 > x < 3$"),
    (r"$5\,\mathrm{ms}$", r"$5\,\mathrm{s}$"), ("3 ± 1 ms", "3 ± 2 ms"),
    (r"TPR 90\%, FPR 10\%", r"TPR 10\%, FPR 90\%"),
    ("A required 8. B required 4.", "A required 4. B required 8."),
    ("Column A: 8, column B: 4.", "Column A: 4, column B: 8."),
    (r"\verb|%| 17 samples", r"\verb|%| 18 samples"),
    (r"\\\% 17 samples", r"\\\% 18 samples")
]:
    diff_case(before, before, after, 1)
for bound in ("over", "above", "below", "under", "within", "exceeding", "minimum of", "maximum of"):
    diff_case(bound + " dropped", bound + " 8 ms", "8 ms", 1)
diff_case("even backslashes begin comment", r"\\% 17 ignored", r"\\% 18 ignored", 0)
diff_case("citation migration", r"One \cite{a}. Two.", r"One. Two \cite{a}.", 1, "citation-context")
diff_case("duplicate citation removed", r"One \cite{a,b}. Two \cite{b}.", r"One \cite{a}. Two \cite{b}.", 1, "citation-context")
diff_case("multicite second group", r"One \cites{a}{b}.", r"One \cites{a}{c}.", 1, "citation")
diff_case("Markdown citation moved", "One [@a]. Two.", "One. Two [@a].", 1, "citation", ".md")


def scan(body, *options, expected=0):
    path = tmp / "manuscript.tex"
    path.write_text(body)
    return cli_json([VPF, "scan", path, *options, "--json"], expected)


def scan_case(name, body, expected, codes, *options):
    ok, data, detail = scan(body, *options, expected=expected)
    found = {f["check"] for f in data.get("findings", [])}
    check("scan: " + name, ok and found == set(codes), detail)


for marker in (r"\evref{clm_a}", "[CLARIFY]", "XXX", r"\fixme{source}", "[CITE]", "[citation needed]"):
    scan_case(marker, marker, 1, ["placeholder"])
for literal in ("verbatim", "lstlisting", "quote"):
    scan_case(literal, "\\begin{" + literal + "}\nSure! %\n~~~\n# A heading\n\\end{" + literal + "}", 0, [])
for body in ('Pressure! remains steady.', 'The prompt was "Sure! Here is the revised paragraph".',
             r"\verb|Sure! %|", "Sure! % fidelity-ok: quoted output"):
    scan_case(body, body, 0, [])
scan_case("unsuppressed next line", "Sure! % fidelity-ok\nCertainly!", 1, ["E6-chat-residue"])
scan_case("severity threshold default", r"\begin{abstract}ZQW operates.\end{abstract}", 0, ["acronym-undefined"])
scan_case("severity threshold MINOR", r"\begin{abstract}ZQW operates.\end{abstract}", 1, ["acronym-undefined"], "--fail-on", "MINOR")
scan_case("known acronyms", r"\begin{abstract}PLC MEMS SCADA MCC CVE IRB DMSP DoS eBPF.\end{abstract}", 0, [])
(tmp / "sections/tables").mkdir(parents=True)
(tmp / "sections/eval.tex").write_text(r"\input sections/tables/summary")
(tmp / "sections/tables/summary.tex").write_text(r"\import{}{local}")
(tmp / "sections/tables/local.tex").write_text("XXX")
scan_case("root then relative nested inputs", r"\input{sections/eval}", 1, ["placeholder"])
(tmp / "local.tex").write_text("Visible.")
scan_case("root wins over local", r"\input{sections/eval}", 0, [])
scan_case("missing include", r"\input{missing}", 1, ["input-unresolved"])
scan_case("include cycle", r"\input{manuscript}", 1, ["input-unresolved"])
for folder, contents in (("base", "15 ms"), ("edit", "25 ms")):
    parent = tmp / folder
    parent.mkdir()
    (parent / "main.tex").write_text(r"\input{result}")
    (parent / "result.tex").write_text(contents)
ok, data, detail = cli_json([VPF, "diff", "--before", tmp / "base/main.tex", "--after", tmp / "edit/main.tex",
                             "--follow-inputs", "--json"], 1)
check("diff follows include changes", ok and data["findings"][0]["check"] == "H1-number", detail)
diff_case("missing diff include", r"\input{absent}", "Clean.", 1, "input-unresolved")

for name, complete, missing, title in (
    ("usenix", r"\appendix\section{Open Science}", r"\section{Open Science}", "Open Science"),
    ("ccs", r"\appendix\section{Open Science}", r"\appendix\section{Data Availability}", "Open Science"),
    ("iclr", r"\section{AI use statement}", "", "AI use statement"),
    ("neurips", r"\section*{NeurIPS Paper Checklist}", "", "NeurIPS Paper Checklist"),
):
    for good_doc, body in ((True, complete), (False, missing)):
        ok, data, detail = scan(body, "--paper-type", "measurement", "--venue", name, expected=0 if good_doc else 1)
        major = [f["after"] for f in data.get("findings", []) if f["severity"] == "MAJOR"]
        check("venue %s %s" % (name, "satisfied" if good_doc else "missing"), ok and major == ([] if good_doc else [title]), detail)
for venue in ("sp", "ndss"):
    for paper_type in ("measurement", "sok", "defense"):
        ok, data, detail = scan("", "--venue", venue, "--paper-type", paper_type)
        findings = data.get("findings", [])
        check(venue + " applicability " + paper_type,
              ok and any(f["after"] == "Threat Model" for f in findings) == (paper_type == "defense")
              and (venue != "sp" or sum(f["severity"] == "INFO" for f in findings) == 2), detail)
ok, data, detail = scan(r"\noindent\textbf{Adversarial Model.}", "--venue", "ndss")
check("run-in heading matches", ok and all(f["after"] != "Threat Model" for f in data["findings"]), detail)
for funder in ("nsf_pappg", "nsf_satc", "nsf_career"):
    scan_case("summary headings " + funder, r"\section{Overview}\paragraph{Intellectual Merit}\noindent\textbf{Broader Impacts.}",
              0, [], "--funder", funder, "--document-type", "project_summary")
    scan_case("missing summary " + funder, r"\section{Overview}", 1, ["funder-section-missing"], "--funder", funder, "--document-type", "project_summary")
ok, data, detail = scan("", "--funder", "darpa")
check("DARPA eight advisory checks", ok and len(data["findings"]) == 8 and all(f["severity"] == "MINOR" for f in data["findings"]), detail)

# Exercise broken profiles through a copied entry point; do not mutate the distribution.
isolated = tmp / "distribution"
cp = isolated / VPF.relative_to(ROOT)
cp.parent.mkdir(parents=True)
shutil.copyfile(VPF, cp)
for group, name, option in (("venues","ccs","--venue"), ("funders","darpa","--funder")):
    directory = isolated / "resources" / group
    directory.mkdir(parents=True)
    for content in (None, "{", "{}"):
        if content is not None:
            (directory / (name + ".yaml")).write_text(content)
        ok, data, detail = cli_json([cp,"scan",tmp/"before.tex",option,name,"--json"], 1)
        check("profile error %s %r" % (group,content), ok and "profile-error" in [f["check"] for f in data["findings"]], detail)

# Real findings retain their payload across anchoring and quarantine.
main = tmp / "review.tex"
main.write_text("Preamble only.\n\\begin{document}\n% Comment only.\n\\input{child}\n\\end{document}\n")
(tmp / "child.tex").write_text(r"A~long \emph{result} on 95\% of tests---verified \cite{a} here." + "\nSecond line.\n")
def validate_case(name, overrides, expected, bucket, anchor=None, extra=()):
    entry = dict(good[0], location="child.tex:1")
    entry.update(overrides)
    path = tmp / "finding.json"
    path.write_text(json.dumps([entry]))
    ok, data, detail = cli_json([VF, path, "--manuscript", main, "--json", *extra], expected)
    items = data.get(bucket, [])
    check("anchor: " + name, ok and len(items) == 1 and (anchor is None or
          items[0] == dict(entry, anchor_status=anchor)), detail)

validate_case("included file exact", {"exact_quote":"A long"}, 0, "valid_anchored", "exact")
validate_case("rendered wrappers, percent, dash, cite", {"exact_quote":"long result on 95% of tests—verified here."},
              0, "valid_anchored", "normalized")
for quote in ("Comment only.", "Preamble only.", "Something the reviewer paraphrased."):
    validate_case(quote, {"exact_quote":quote,"location":"paragraph one"}, 1, "quarantined_unanchored", "quarantined")
for location in ("ghost.tex:1","child.tex:2","child.tex:0","child.tex:700"):
    validate_case(location, {"exact_quote":"A long","location":location}, 1, "quarantined_unanchored", "quarantined")
validate_case("blank quote", {"exact_quote":" \t "}, 1, "schema_errors")
validate_case("structural declaration", {"exact_quote":"[STRUCTURAL: missing section Ethics]", "anchor_status":"structural"}, 0, "valid_anchored", "structural")
validate_case("stale revision", {"exact_quote":"A long","document_revision":"r1"}, 1, "quarantined_unanchored", "quarantined",
              ["--document-revision","r2"])
for cat in ("E1","H1","KOUWE-A5","KOUWE-F5","ARP-P11","HEISER-HC15","GA-15","AA-7","CL-5","TM-9","EXPR-E8"):
    validate_case("reject "+cat, {"category":cat,"exact_quote":"A long"}, 1, "schema_errors")
for cat in ("EXPR-E1","KOUWE-E1","EXPR-H2","ARP-P10","HEISER-HC14","CL-4","VENUE","OTHER"):
    validate_case("accept "+cat, {"category":cat,"exact_quote":"A long"}, 0, "valid_anchored", "exact")

schema = json.loads((ROOT / "resources/change_report_7axis.json").read_text())
axes = schema["properties"]["axes"]["properties"]
report = dict(report_id="r",issue_ids=["i"],base_revision="v1",revised_revision=None,
              targets=[dict(location="p1",intent_id="legacy:p1",before="a",after="b")],
              protected_spans=["denominator"], axes={}, review_required=False, auto_apply_policy=None)
for axis, spec in axes.items():
    props = spec["properties"]
    report["axes"][axis] = dict(axis=props["axis"]["const"],status=props["status"]["enum"][0],detail="Reviewed.")
components = {k:"preserved" for k in axes["quantitative_meaning"]["properties"]["components"]["required"]}
report["axes"]["quantitative_meaning"]["components"] = components
def report_case(name, expected, *options):
    path = tmp / "report.json"
    path.write_text(json.dumps(report))
    ok, data, detail = cli_json([VF,path,"--json",*options],expected)
    check("change report: "+name, ok and data.get("valid") == (expected == 0), detail)
report_case("all seven axes and legacy target",0,"--change-report")
for axis, record in list(report["axes"].items()):
    old = record["status"]
    record["status"]="unknown"
    report_case("unknown "+axis,1)
    record["status"]=old
for component in components:
    components[component]="unknown"
    report_case("unknown "+component,1)
    report["review_required"]=True
    report_case("acknowledged "+component,0)
    report["review_required"]=False
    components[component]="preserved"
report_case("stale patch base",1,"--document-revision","v2")
del report["axes"]["scientific_record"]
report_case("missing axis",1)

# Figure lookup consumers can distinguish a role fallback from a genuine hit.
for query in ("zzzzzzzz","the and","测试",""):
    ok, data, detail = cli_json([FIG,"--role","pipeline","--query",query,"--json"],1)
    check("figure empty "+repr(query),ok and data == {"match_mode":"empty","fallback":False,"results":[]},detail)
ok,data,detail=cli_json([FIG,"--role","pipeline","--query","zzzzzz","--allow-role-fallback","--json"],0)
check("explicit figure fallback",ok and data["fallback"] and data["match_mode"]=="role_fallback" and data["results"],detail)
extra_corpus=tmp/"extra.jsonl"
entry=dict(id="local-example",title="Quokka",year="in press",role="pipeline",tags=["quokka"],security=True)
extra_corpus.write_text("\n".join(["{",json.dumps(dict(entry,tags=17)),json.dumps(entry),json.dumps(entry)]))
rc,out,err=run([FIG,"--corpus",extra_corpus,"--query","quokka","--json"])
check("extra corpus errors, duplicate and in-press year",rc==0 and "skipped 3" in err and
      [(x["id"],x["year"]) for x in json.loads(out)["results"]]==[("local-example","in press")],err)
ok,data,detail=cli_json([FIG,"--query","prompt injection","--json"],0)
check("figure scored",ok and not data["fallback"] and data["match_mode"]=="scored" and data["results"],detail)

# Related edits in one revision must not mask a moved quantity or citation.
diff_case("dataset swap within one metric", r"FPR A: 2\%, FPR B: 5\%.", r"FPR A: 5\%, FPR B: 2\%.", 1, "H1-order")
diff_case("Pandoc bare citation", "See @sample2020.", "See @other2021.", 1, "citation", ".md")
diff_case("plain citation followed by visible group", r"\cite{a} {10}", r"\cite{a} {20}", 1)
diff_case("percent-encoded URL", r"\url{https://example.org/a%20b} covers 77.", r"\url{https://example.org/a%20b} covers 78.", 1)
diff_case("extra prose before unchanged numbers", r"Latency 2 ms. FPR 3\%.", r"We describe the test. Latency 2 ms. FPR 3\%.", 0)
diff_case("bound after counted noun", "3 devices or fewer", "3 devices", 1)
diff_case("spelled number", "twelve devices", "twenty devices", 1)
diff_case("spelled bound", "at least three vendors", "three vendors", 1)
(tmp/"base/header.tex").write_text(r"\def\CountX{13}")
(tmp/"edit/header.tex").write_text(r"\def\CountX{24}")
head = "\\input{header}\n\\begin{document}\nText.\\end{document}"
for directory in ("base","edit"):
    (tmp/directory/"main.tex").write_text(head)
ok,data,detail = cli_json([VPF,"diff","--before",tmp/"base/main.tex","--after",tmp/"edit/main.tex","--json"],1)
check("included preamble macro retains source location", ok and
      any(f["file"] == str((tmp/"edit/header.tex").resolve()) and f["line"] == 1 for f in data["findings"]),detail)
scan_case("suppression does not hide missing dependency", r"\input{absent} % fidelity-ok", 1, ["input-unresolved"])

def resource(rel):
    return json.loads((ROOT/"resources"/rel).read_text())

catalog = resource("pitfalls/kouwe19_bench.yaml")
groups = {g["id"]:g for g in catalog["categories"]}
flaws = {f["id"]:f for group in groups.values() for f in group["flaws"]}
check("Kouwe B3 math and D1 slowed baseline",
      flaws["B3"]["title"] == "Bad math" and all(t in json.dumps(flaws["B3"]) for t in ("300%", "75%", "percentage points"))
      and "slowed" in json.dumps(flaws["D1"]))
check("Heiser local labels and attribution", [x["id"] for x in catalog["heiser_crimes"]["crimes"]] ==
      ["HC-%02d" % i for i in range(1,15)] and "suite-assigned" in catalog["heiser_crimes"]["source"])
ml = resource("pitfalls/arp22_ml_sec.yaml")
pit = {p["id"]:p for p in ml["pitfalls"]}
check("Arp snooping, metric selection and deployment prevalence",
      all(x in pit["P3"]["description"].lower() for x in ("test","temporal","selective")) and
      all(x in json.dumps(pit["P7"]).lower() for x in ("mcc","precision","prevalence")) and
      "deployment" in pit["P8"]["description"] and "applicability" in ml["usage"][0])
check("Arp P10 pipeline threats", all(x in pit["P10"]["description"] for x in ("poisoning","evasion","preprocessing"))
      and "model extraction" not in pit["P10"]["description"])
grant = resource("pitfalls/grant_antipatterns.yaml")
check("grant catalog GA-01 through GA-14", [item["id"] for item in grant["antipatterns"]] ==
      ["GA-%02d" % i for i in range(1,15)] and "nsf_cise_core" not in json.dumps(grant))
expected_codes = {"VENUE","OTHER","EXPR-H1","EXPR-H2"}
for prefix, count, digits in (("EXPR-E",7,1), ("HEISER-HC",14,2), ("ARP-P",10,1),
                              ("AA-",6,1), ("TM-",8,1), ("GA-",14,2), ("CL-",4,1)):
    expected_codes.update(prefix + str(i).zfill(digits) for i in range(1,count+1))
expected_codes.update("KOUWE-"+key for key in flaws)
check("exact finding category namespace", set(resource("finding_schema.json")["items"]["properties"]["category"]["enum"]) == expected_codes)

for name, limits in (("sp", ("13", "18", "SoK")), ("usenix", ("13", "20")),
                     ("ccs", ("12",)), ("ndss", ("13", "18")),
                     ("iclr", ("9", "10")), ("neurips", ("9", "10"))):
    venue = resource("venues/" + name + ".yaml")
    format_rules = venue["format"]["main_body_pages"] + " " + venue["format"]["appendices"]
    check(name + " submission and camera-ready limits", all(re.search(r"\b" + token + r"\b", format_rules) for token in limits))
for name, section in (("ccs", "open_science"), ("usenix", "open_science"), ("neurips", "paper_checklist")):
    rules = {entry["id"]: entry for entry in resource("venues/" + name + ".yaml")["required_sections"]}
    check(name + " requires " + section + " in the manuscript",
          rules[section]["requirement_level"] == "mandatory" and rules[section]["check_target"] == "manuscript")
satc = resource("funders/nsf_satc.yaml")
docs = {d["id"]:d["note"] for d in satc["required_documents"]}
check("SaTC award sizes, duration, and EDU pause", "25-515" in satc["verified_against"] and
      "$1,200,000" in satc["program_structure"]["RES"] and "4 years" in satc["program_structure"]["RES"] and
      "$300,000" in satc["program_structure"]["SEED"] and "10-page" in satc["program_structure"]["SEED"] and
      "paused" in satc["program_structure"]["EDU"])
check("SaTC TTE supplement and allocation", all(x in docs["tte"] for x in ("2 pages", "$50,000")) and
      "1–6" in satc["program_structure"]["keywords"] and
      "two RES, one EDU, one SEED" in satc["program_structure"]["annual_cap"])
career = json.dumps(resource("funders/nsf_career.yaml"))
check("CAREER budget and distinct letter formats",all(x in career for x in ("$400,000","CISE","$500,000","BIO, ENG, OPP","CAREER:","two pages","single-sentence")))
pappg = json.dumps(resource("funders/nsf_pappg.yaml"))
check("NSF DMSP tool and Project Description URL rule",all(x in pappg for x in ("Research.gov DMSP tool","NSF 26-202","April 27, 2026","URLs must not be used in the Project Description")))
check("DARPA BAA-specific format", "suite completeness convention" in resource("funders/darpa.yaml")["heilmeier_gate_rules"][0])

def guide(name):
    return next(ROOT.rglob(name)).read_text()

check("standing rules route all four lanes and restricted sources",
      all(t in agents for t in ("Realize","Advise / Polish","Explore","Quick-EDA","CUI","unrestricted summary","record_note","style profiles")))
for name in ("authoring-ir-guide.md","skills/research-orchestrator/SKILL.md"):
    doc = guide(name) if "/" not in name else (ROOT/name).read_text()
    check("typed gate in "+name, all(t in doc for t in ("empirical_result","proposed_work_or_hypothesis",
          "definitional_or_discourse","scope.contract.review_status","load-bearing","independent === true")))
dispatch = guide("executor-dispatch.md")
playbook = guide("rka-3.1-playbook.md")
check("Core pack and pagination paths", all(t in playbook for t in ("not_found","truncated","scope.contract.revision",
      "independent: null","observation_not_audited","next_cursor","has_more == false","locator_start","src_")))
ir = guide("authoring-ir-guide.md")
check("lazy IR and closed evidence example", all(t in ir for t in ("authoring-ir/bundle.json","first_use_plan","approved_in",
      "- id: EU2","supports: PC2","observation: obs_01SGOWNER","evidence_uses: [EU2]","unblocks: [eval-p1.s1, eval-p1.s2]")))
check("no cache directories or files in plugin", not any(f.name in
      ("__pycache__",".pytest_cache",".mypy_cache",".ruff_cache",".DS_Store") or f.suffix in (".pyc",".pyo") for f in ROOT.rglob("*")))

# Execute the documented Brain-side receipt check against a disposable Git checkout.
# Raw output, the schema and the checker stay outside the Maker worktree.
receipt = tmp / "receipt-check.py"
receipt.write_text(dispatch.split("<<'VERIFY_HANDOFF'\n", 1)[1].split("\nVERIFY_HANDOFF\n", 1)[0])
work = tmp / "worktree"
work.mkdir()
def git_fixture(*args):
    result = subprocess.run(["git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                             "-c", "commit.gpgSign=false", "-c", "core.hooksPath=/dev/null", *args],
                            cwd=work, text=True, capture_output=True, check=True)
    return result.stdout.strip()

git_fixture("init", "-q")
git_fixture("commit", "-qm", "base", "--allow-empty")
base = git_fixture("rev-parse", "HEAD")
artifact = work / "metrics.txt"
artifact.write_text("sample count: 7\n")
git_fixture("add", "--", artifact.name)
git_fixture("commit", "-qm", "record result")
digest = hashlib.sha256(artifact.read_bytes()).hexdigest()
handoff = dict(status="completed", executor_tool="codex", session_id="session-1",
               base_commit_sha=base, commit_sha=git_fixture("rev-parse","HEAD"),
               modified_files=[artifact.name], commands_run=[], rka_run_ids=[], rka_observation_ids=[],
               artifact_refs=[dict(path=artifact.name, content_hash="sha256:"+digest, description="sample count")],
               metrics_summary=[dict(name="count", value=7, value_text=None, unit="rows", condition="fixture", artifact_path=artifact.name)],
               anomalies_and_limitations=[], open_questions=[])
def test_handoff(name, expected, reason, **changes):
    payload = tmp / "handoff.json"
    payload.write_text(json.dumps(dict(handoff, **changes)))
    rc, out, err = run([receipt, ROOT, work, payload, base, "session-1"])
    check("handoff: " + name, rc == expected and reason in out + err, out + err)
test_handoff("verified clean checkout", 0, "matches the checkout")
for status in ("partial", "blocked", "failed"):
    test_handoff(status, 1, "keep the mission open", status=status)
test_handoff("wrong session", 1, "Session mismatch", session_id="other")
test_handoff("wrong base", 1, "base mismatch", base_commit_sha="0"*40)
test_handoff("wrong head", 1, "Unexpected worktree HEAD", commit_sha=base)
test_handoff("undeclared changed file", 1, "Changed files differ", modified_files=[])
ref = handoff["artifact_refs"][0]
test_handoff("hash mismatch", 1, "SHA-256 mismatch", artifact_refs=[dict(ref, content_hash="0"*64)])
test_handoff("absent digest", 1, "SHA-256 mismatch", artifact_refs=[dict(ref, content_hash=None)])
test_handoff("artifact outside workspace", 1, "Invalid artifact path", artifact_refs=[dict(ref, path="../receipt-check.py")])
test_handoff("metric missing source", 1, "Metric lacks verified source", artifact_refs=[])
test_handoff("null metric", 1, "Missing metric value", metrics_summary=[dict(handoff["metrics_summary"][0], value=None)])
(work / "pending.txt").write_text("not committed")
test_handoff("untracked file", 1, "Dirty worktree")


# Summary -----------------------------------------------------------------------------
npass = sum(1 for _, ok, _ in results if ok)
print("\n%d/%d checks passed" % (npass, len(results)))
test_dir = Path(__file__).resolve().parent
modules = [p.stem for p in sorted(test_dir.glob("test_*.py")) if p != Path(__file__).resolve()]
regressions = unittest.defaultTestLoader.loadTestsFromNames(modules)
regression_result = unittest.TextTestRunner(verbosity=1).run(regressions)
sys.exit(0 if npass == len(results) and regression_result.wasSuccessful() else 1)
