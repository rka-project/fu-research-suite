#!/usr/bin/env python3
r"""Deterministic structural/advisory lint for manuscript and proposal revisions.

  verify_prose_fidelity.py diff --before old.tex --after new.tex
                                [--term-locks locks.json] [--json]
  verify_prose_fidelity.py scan draft.tex [--venue sp|usenix|ccs|ndss|iclr|neurips|jae]
                                [--term-locks locks.json] [--json]

diff compares two versions of the same span or file:
  H1   quantities with adjacent comparators, operators and units
       (<, <=, >, >=, ≤, ≥, ≈, ~, ±, %, ×, x, ms, s, KB, MB, GB, ... and the
       LaTeX forms $<$, \\le, \\ge, \\approx, \\pm, \\times, \\%); thousands
       separators are normalized, local metric and sentence assignments are compared
  cite citation keys from \\cite-family commands and Markdown [@key; @key2]
  ref  \\ref-family targets and \\label names
  term Term Lock disallowed equivalences present in the after text
  todo new unresolved \\TODO{...}, TBD, FIXME and bracket placeholders

scan inspects one draft (and files it pulls in with \\input/\\include):
  unresolved placeholders, E6 chat residue, abstract acronyms used without
  an "(ACR)" definition, unreferenced fig:/tab: labels, Term Lock
  violations, and venue-required sections from resources/venues/<venue>.yaml.

These checks drive revision; they do not sign off a submission.
Exit codes: 0 below threshold, 1 at or above threshold, 2 usage or input error.
Standard library only; reads local files and nothing else.
"""

import argparse
import difflib
import json
import os
import re
import sys
from collections import Counter, OrderedDict
from decimal import Decimal, InvalidOperation

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PLUGIN_ROOT = os.path.normpath(os.path.join(SCRIPT_DIR, "..", "..", ".."))
VENUE_DIR = os.path.join(PLUGIN_ROOT, "resources", "venues")
VENUES = ["sp", "usenix", "ccs", "ndss", "iclr", "neurips", "jae"]

SEV_ORDER = {"CRITICAL": 0, "MAJOR": 1, "MINOR": 2, "INFO": 3}


class InputError(Exception):
    pass


# ---------------------------------------------------------------------------
# Reading and normalizing text (all transforms preserve line numbers)
# ---------------------------------------------------------------------------

def read_text(path):
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as fh:
            return fh.read()
    except OSError as exc:
        raise InputError("cannot read %s (%s)" % (path, exc))


def is_latex(path, text):
    ext = os.path.splitext(path)[1].lower()
    if ext in (".tex", ".latex", ".ltx", ".sty", ".cls"):
        return True
    if ext in (".md", ".markdown", ".txt", ".rst", ".qmd", ".rmd"):
        return False
    return bool(re.search(r"\\(documentclass|section|begin\{|cite)", text))


def keep_newlines(match):
    s = match.group(0)
    return " " + "\n" * s.count("\n")


# Consume literal regions and comments in source order. A comment may itself
# contain a verbatim opener. Paired backslashes leave the following % active.
LEX_RE = re.compile(
    r"\\begin\{(verbatim\*?|lstlisting|minted)\}[\s\S]*?\\end\{\1\}"
    r"|\\verb\*?(?![A-Za-z])([^\sA-Za-z])([^\n]*?)\2"
    r"|\\(?:url|href)\{[^{}\n]*\}|\\[\\%]|%[^\n]*")
MACRO_RE = re.compile(
    r"\\(?:newcommand|renewcommand|providecommand|def)\*?\s*"
    r"(?:\{\\([A-Za-z@]+)\}|\\([A-Za-z@]+))\s*(?:\[\d+\]\s*)?\{([^{}]*(?:\{[^{}]*\}[^{}]*)*)\}")


def strip_comments(text, suppressed=None):
    parts = []
    last = 0
    for match in LEX_RE.finditer(text):
        parts.append(text[last:match.start()])
        token = match.group()
        if token.startswith("%"):
            if suppressed is not None and re.match(r"%\s*fidelity-ok\b", token, re.I):
                suppressed.add(line_of(text, match.start()))
        elif token in (r"\\", r"\%") or token.startswith((r"\url", r"\href")):
            parts.append(token)
        else:
            parts.append(keep_newlines(match))
        last = match.end()
    parts.append(text[last:])
    return "".join(parts)


def preamble_tokens(head, numeric_macros):
    """Keep include directives for traversal and numeric macro definitions for diff."""
    kept = list(re.sub(r"[^\n]", " ", head))
    patterns = [INPUT_RE]
    if numeric_macros:
        patterns.append(MACRO_RE)
    for pattern in patterns:
        for match in pattern.finditer(head):
            if pattern is INPUT_RE or re.search(r"\d", match[3]):
                kept[match.start():match.end()] = match.group()
    return "".join(kept)


ARG_CMD_RE = re.compile(
    r"\\(?:[A-Za-z]*[Cc]ite[A-Za-z]*|(?:auto|page|eq|name|sub|[cCv])?ref|label|url|"
    r"evref|input|include|begin|end|vspace|hspace|bibliographystyle|bibliography)\b"
    r"\*?(?:\s*\[[^\]]*\])*\s*\{[^{}]*\}")
LAYOUT_ARGS = {"textcolor": 1, "colorbox": 1, "cellcolor": 1, "href": 1,
               "multicolumn": 2, "multirow": 2}
LAYOUT_CMD = re.compile(r"\\(" + "|".join(LAYOUT_ARGS) + r")\b")


def strip_layout_args(text):
    """Discard layout metadata while leaving the displayed argument in the stream."""
    pieces = []
    last = 0
    for command in LAYOUT_CMD.finditer(text):
        if command.start() < last:
            continue
        pos = command.end()
        required = LAYOUT_ARGS[command[1]]
        while pos < len(text):
            if text[pos].isspace():
                pos += 1
                continue
            char = text[pos]
            if char not in "[{" or (char == "{" and not required):
                break
            closing = "]" if char == "[" else "}"
            depth = 1
            pos += 1
            while pos < len(text) and depth:
                if text[pos] == "\\":
                    pos += 2
                    continue
                depth += (text[pos] == char) - (text[pos] == closing)
                pos += 1
            if depth:
                break
            if char == "{":
                required -= 1
        if required == 0:
            pieces.extend((text[last:command.start()], " " + "\n" * text.count("\n", command.start(), pos)))
            last = pos
    pieces.append(text[last:])
    return "".join(pieces)


SIUNITX = [
    (r"\\milli\\second", "ms"), (r"\\micro\\second", "µs"), (r"\\nano\\second", "ns"),
    (r"\\second", "s"), (r"\\minute", "min"), (r"\\hour", "h"), (r"\\percent", "%"),
    (r"\\kilo\\byte", "KB"), (r"\\mega\\byte", "MB"), (r"\\giga\\byte", "GB"),
    (r"\\tera\\byte", "TB"), (r"\\byte", "B"), (r"\\kilo\\hertz", "kHz"),
    (r"\\mega\\hertz", "MHz"), (r"\\giga\\hertz", "GHz"), (r"\\hertz", "Hz"),
    (r"\\decibel", "dB"), (r"\\milli\\watt", "mW"), (r"\\watt", "W"),
    (r"\\meter|\\metre", "m"), (r"\\centi(?:\\meter|\\metre)", "cm"),
]


def normalize_quantities(text, latex):
    """Map LaTeX and Unicode spellings of comparators/operators onto one form.

    The result is only used for quantity extraction. Line count is preserved.
    """
    if latex:
        # siunitx: \SI{3}{\milli\second}, \qty{..}{..}, \num{..}
        def si(m):
            unit = m.group(2)
            for pat, rep in SIUNITX:
                unit = re.sub(pat, rep, unit)
            unit = unit.replace("\\", "")
            return "%s %s" % (m.group(1), unit)
        text = re.sub(r"\\(?:SI|qty)\{([^{}]*)\}\{([^{}]*)\}", si, text)
        text = re.sub(r"\\(?:num|SIrange)\{([^{}]*)\}", r"\1", text)
        text = CITE_RE.sub(keep_newlines, text)
        text = RANGE_REF_RE.sub(keep_newlines, text)
        text = REF_RE.sub(keep_newlines, text)
        text = HYPERREF_RE.sub(keep_newlines, text)
        text = ARG_CMD_RE.sub(keep_newlines, text)
        text = strip_layout_args(text)
        text = re.sub(r"\\(?:textbf|emph|mathrm|textit|textrm|textnormal|text)\b", " ", text)
        text = re.sub(r"(\d)\{,\}(\d)", r"\1,\2", text)
        text = re.sub(r"(\d)\\[,!;:](\d{3})\b", r"\1\2", text)
        reps = [
            (r"\\textless(?:\{\})?", "<"), (r"\\textgreater(?:\{\})?", ">"),
            (r"\\leqslant|\\leq|\\le(?![a-zA-Z])", "≤"),
            (r"\\geqslant|\\geq|\\ge(?![a-zA-Z])", "≥"),
            (r"\\approx", "≈"), (r"\\simeq|\\sim(?![a-zA-Z])", "≈"),
            (r"\\textasciitilde(?:\{\})?", "≈"),
            (r"\\pm|\\textpm(?:\{\})?", "±"),
            (r"\\times|\\texttimes(?:\{\})?", "×"),
            (r"\\%", "%"), (r"\\[,;:! ]", " "),
        ]
        for pat, rep in reps:
            text = re.sub(pat, rep, text)
        # In LaTeX a bare ~ is a non-breaking space, not "approximately".
        text = re.sub(r"(?<![\\~])~(?!~)", " ", text)
        text = text.replace("$", " ").replace("{", " ").replace("}", " ")
    else:
        text = re.sub(r"\[[^\[\]]*@[^\[\]]*\]", keep_newlines, text)  # [@key] citations
    text = re.sub(r"(\d)[\u2009\u202f\u00a0](\d{3})\b", r"\1\2", text)
    text = text.replace("\u2009", " ").replace("\u202f", " ").replace("\u00a0", " ")
    text = text.replace("&lt;", "<").replace("&gt;", ">")
    text = text.replace("\u2212", "-").replace("\u223c", "~").replace("\u2248", "≈")
    text = text.replace("⩽", "≤").replace("⩾", "≥")
    text = re.sub(r"(\d)\s*\+\s*/\s*-\s*(?=\d)", r"\1 ± ", text)
    text = BOUND_NUMBER_RE.sub(lambda m: m[1] + " " + str(NUMBER_NAMES[m[2].lower()]), text)
    text = WORD_NUMBER_RE.sub(lambda m: str(NUMBER_NAMES[m[0].lower()]), text)
    return re.sub(r"(?<=\d)\s*(?:--|–|\bto\b)\s*(?=-?\d)", " range_to ", text)


# ---------------------------------------------------------------------------
# H1: quantity extraction
# ---------------------------------------------------------------------------

NUM_RE = re.compile(
    r"(?<![\w.])(?<![A-Za-z]-)(?<![A-Za-z]_)"
    r"((?:\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?|\.\d+)(?:[eE][+-]?\d{1,3}(?!\d))?)(?!\.\d)")

UNIT_MAP = OrderedDict([
    ("%", "%"), ("percent", "%"), ("per cent", "%"), ("pp", "pp"),
    ("percentage points", "pp"), ("percentage point", "pp"),
    ("×", "×"), ("x", "×"),
    ("milliseconds", "ms"), ("millisecond", "ms"), ("msec", "ms"), ("ms", "ms"),
    ("microseconds", "µs"), ("microsecond", "µs"), ("µs", "µs"), ("μs", "µs"), ("us", "µs"),
    ("nanoseconds", "ns"), ("nanosecond", "ns"), ("ns", "ns"),
    ("seconds", "s"), ("second", "s"), ("secs", "s"), ("sec", "s"), ("s", "s"),
    ("minutes", "min"), ("minute", "min"), ("mins", "min"), ("min", "min"),
    ("hours", "h"), ("hour", "h"), ("hrs", "h"), ("hr", "h"), ("h", "h"),
    ("days", "d"), ("day", "d"),
    ("KiB", "KiB"), ("KB", "KB"), ("kB", "KB"), ("MiB", "MiB"), ("MB", "MB"),
    ("GiB", "GiB"), ("GB", "GB"), ("TiB", "TiB"), ("TB", "TB"),
    ("Kbps", "Kbps"), ("kbps", "Kbps"), ("Mbps", "Mbps"), ("Gbps", "Gbps"),
    ("kbit/s", "Kbps"), ("Mbit/s", "Mbps"), ("Gbit/s", "Gbps"),
    ("kHz", "kHz"), ("MHz", "MHz"), ("GHz", "GHz"), ("Hz", "Hz"),
    ("dBm", "dBm"), ("dB", "dB"), ("mW", "mW"), ("W", "W"),
    ("km", "km"), ("cm", "cm"), ("mm", "mm"), ("m", "m"),
    ("devices", "device"), ("device", "device"), ("tokens", "token"), ("token", "token"),
    ("flows", "flow"), ("flow", "flow"), ("bytes", "B"), ("byte", "B"), ("B", "B"),
    ("bits", "bit"), ("bit", "bit"),
])
# Only time and bit-rate aliases are case-insensitive (m and M differ).
CI_UNITS = {k.lower(): v for k, v in UNIT_MAP.items()
            if v in {"ms", "µs", "ns", "s", "min", "h", "d", "Kbps", "Mbps", "Gbps", "%", "pp"}}
def unit_pattern(keys):
    return "|".join(re.escape(k).replace(r"\ ", r"\s+") for k in sorted(keys, key=len, reverse=True))

UNIT_RE = re.compile(r"\s*(%s|(?i:%s))(?![A-Za-z0-9])" %
                     (unit_pattern(UNIT_MAP), unit_pattern(CI_UNITS)))
METRIC_RE = re.compile(r"\b(TPR|FPR|FNR|TNR|precision|recall|accuracy|latency|throughput|overhead|AUC|MCC)\b", re.I)
SPAN_BREAK = re.compile(r"(?<=[.!?])\s+|\n\s*\n|;")


SYMBOL_CMPS = [("<=", "≤"), (">=", "≥"), ("=<", "≤"), ("=>", "≥"), ("≤", "≤"), ("≥", "≥"),
               ("≈", "≈"), ("~", "≈"), ("±", "±"), ("<", "<"), (">", ">"), ("×", "×")]
WORD_CMPS = [
    ("over", ">"), ("above", ">"), ("below", "<"), ("under", "<"), ("within", "≤"),
    ("exceeding", ">"), ("minimum of", "≥"), ("maximum of", "≤"), ("range_to", "range"),
    ("no more than", "≤"), ("no less than", "≥"), ("not more than", "≤"),
    ("not less than", "≥"), ("more than", ">"), ("greater than", ">"),
    ("larger than", ">"), ("higher than", ">"), ("in excess of", ">"),
    ("less than", "<"), ("fewer than", "<"), ("lower than", "<"),
    ("smaller than", "<"), ("at least", "≥"), ("at most", "≤"), ("up to", "≤"),
    ("approximately", "≈"), ("roughly", "≈"), ("about", "≈"), ("around", "≈"),
    ("nearly", "≈"), ("almost", "≈"), ("circa", "≈"), ("approx.", "≈"),
]
WORD_CMP_RE = re.compile(
    r"(?:^|(?<=[^\w]))(%s)\s*$" % "|".join(re.escape(w) for w, _ in WORD_CMPS), re.IGNORECASE)
WORD_CMP_MAP = dict((w, c) for w, c in WORD_CMPS)


NUMBER_NAMES = {word: n for n, word in enumerate(
    "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty".split())}
WORD_NUMBER_RE = re.compile(r"\b(?:" + "|".join(NUMBER_NAMES) +
                            r")\b(?=\s+(?:devices?|tokens?|flows?|sessions?|samples?|runs?|vendors?|models?|percent|ms|seconds?)\b)", re.I)


BOUND_NUMBER_RE = re.compile(r"\b(" + "|".join(re.escape(w) for w, _ in WORD_CMPS) +
                             r")\s+(" + "|".join(NUMBER_NAMES) + r")\b", re.I)


def line_of(text, offset):
    return text.count("\n", 0, offset) + 1


def canon_value(raw):
    clean = raw.replace(",", "")
    try:
        d = Decimal(clean).normalize()
        s = format(d, "f")
        return s
    except InvalidOperation:
        return clean


def extract_quantities(text, span=0, offset=0):
    """Return a list of dicts: cmp, value, unit, sign, surface, line."""
    out = []
    for m in NUM_RE.finditer(text):
        start, end = m.start(), m.end()
        after = text[end:end + 40]
        magnitude = re.match(r"([KMB])(?=\s+(?:tokens?|devices?|flows?)\b|\b)", after)
        um = UNIT_RE.match(after)
        unit = ""
        if magnitude and (not um or magnitude[1] == "B"):
            end += magnitude.end()
            counted = re.match(r"\s+(tokens?|devices?|flows?)\b", text[end:], re.I)
            unit = magnitude[1] + " " + (counted[1].lower().rstrip("s") if counted else "(magnitude)")
            if counted:
                end += counted.end()
        elif um:
            word = um.group(1)
            key = word if word in UNIT_MAP else re.sub(r"\s+", " ", word.lower())
            unit = UNIT_MAP.get(key, CI_UNITS.get(key, word))
            end += um.end()
        elif after[:1].isalpha():
            continue  # identifier such as 5G, 3D, 2FA
        before = text[max(0, start - 40):start]
        stripped = before.rstrip()
        cmp_ = ""
        cmp_start = start
        sign = ""
        if stripped.endswith("-") and (len(stripped) == 1 or not stripped[-2].isalnum()):
            sign = "-"
            stripped = stripped[:-1].rstrip(" \t")
            cmp_start = start - (len(before) - len(stripped))
        for sym, canon in SYMBOL_CMPS:
            if stripped.endswith(sym):
                cmp_ = canon
                cmp_start = start - (len(before) - len(stripped)) - len(sym)
                break
        if not cmp_:
            wm = WORD_CMP_RE.search(stripped)
            if wm:
                cmp_ = WORD_CMP_MAP[wm.group(1).lower()]
                cmp_start = start - (len(before) - len(stripped)) - len(wm.group(1))
        tail = text[end:]
        trailing = re.match(r"\s*(or more\b|or (?:less|fewer)\b|\+(?![\w\d])|<=|>=|[<>≤≥])", tail, re.I)
        if trailing:
            op = trailing[1].lower()
            if op in ("or more", "+", "or less", "or fewer"):
                cmp_ += "≥" if op in ("or more", "+") else "≤"
            else:
                cmp_ += "rhs:" + {"<=": "≤", ">=": "≥"}.get(op, op)
            end += trailing.end()
        value = sign + canon_value(m.group(1))
        surface = re.sub(r"\s+", " ", text[cmp_start:end]).strip()
        # Restrict metric association to the local clause. Prefer its leading
        # label; allow a following label when there is no preceding one.
        left = re.split(r"[,;]|\band\b", text[:start], flags=re.I)[-1]
        right = re.split(r"[,;]|\band\b", text[end:], flags=re.I)[0]
        labels = list(METRIC_RE.finditer(left))
        label = labels[-1] if labels else METRIC_RE.match(right.lstrip())
        out.append({"span": span, "metric": label[0].lower() if label else "",
                    "context": text.strip(), "cmp": cmp_, "value": value, "unit": unit,
                    "surface": surface, "line": offset + line_of(text, start)})
    for center, spread in zip(out, out[1:]):
        if spread["cmp"] == "±":
            # A single unit after either member applies to the pair.
            if not center["unit"]:
                center["unit"] = spread["unit"]
            if not spread["unit"]:
                spread["unit"] = center["unit"]
    return out


def qkey(q):
    scales = {"ns": "1e-9", "µs": "1e-6", "ms": "1e-3", "s": "1", "min": "60", "h": "3600", "d": "86400"}
    magnitude = re.fullmatch(r"([KMB]) (token|device|flow|\(magnitude\))", q["unit"])
    if magnitude:
        value = Decimal(q["value"]) * {"K": 1000, "M": 10**6, "B": 10**9}[magnitude[1]]
        return q["cmp"], canon_value(str(value)), magnitude[2].replace("(magnitude)", "")
    if q["unit"] in scales:
        return q["cmp"], Decimal(q["value"]) * Decimal(scales[q["unit"]]), "seconds"
    return q["cmp"], q["value"], q["unit"]


def diff_quantities(before_q, after_q):
    findings = []
    bc = Counter(qkey(q) for q in before_q)
    ac = Counter(qkey(q) for q in after_q)
    def binding(q):
        return qkey(q), q["span"], q["metric"]

    # A separate edit elsewhere must not hide a swap of otherwise preserved values.
    old_bindings = Counter(binding(q) for q in before_q)
    new_bindings = Counter(binding(q) for q in after_q)
    missing = old_bindings - new_bindings
    relocated = Counter()
    for (key, _, _), count in (new_bindings - old_bindings).items():
        relocated[key] += count
    for q in before_q:
        if missing[binding(q)] and relocated[qkey(q)]:
            findings.append(mk("H1-context", "MAJOR", "quantity moved between metrics or spans",
                               q["context"], None, q["line"]))
            missing[binding(q)] -= 1
            relocated[qkey(q)] -= 1

    def local_order(seq):
        groups = {}
        for q in seq:
            groups.setdefault((q["span"], q["metric"]), []).append(qkey(q))
        return groups

    old_order, new_order = local_order(before_q), local_order(after_q)
    for group in old_order.keys() & new_order.keys():
        old, new = old_order[group], new_order[group]
        if old != new and Counter(old) == Counter(new):
            first = next(q for q in before_q if (q["span"], q["metric"]) == group)
            findings.append(mk("H1-order", "MAJOR", "quantities changed order within the same metric or span",
                               first["context"], None, first["line"]))
    removed_keys = bc - ac
    added_keys = ac - bc

    def pick(seq, keys):
        left = Counter(keys)
        picked = []
        for q in seq:
            k = qkey(q)
            if left[k] > 0:
                picked.append(q)
                left[k] -= 1
        return picked

    removed = pick(before_q, removed_keys)
    added = pick(after_q, added_keys)

    def pair(pred):
        for r in list(removed):
            for a in added:
                if pred(r, a) and r["span"] == a["span"] and r["metric"] == a["metric"]:
                    removed.remove(r)
                    added.remove(a)
                    yield r, a
                    break

    for r, a in list(pair(lambda r, a: r["value"] == a["value"] and r["unit"] == a["unit"])):
        if not a["cmp"]:
            msg = "comparator '%s' dropped: bound became a point value" % r["cmp"]
        elif not r["cmp"]:
            msg = "comparator '%s' introduced on a value that had none" % a["cmp"]
        else:
            msg = "comparator changed from '%s' to '%s'" % (r["cmp"], a["cmp"])
        findings.append(mk("H1-comparator", "CRITICAL", msg, r["surface"], a["surface"], a["line"]))
    for r, a in list(pair(lambda r, a: r["value"] == a["value"] and r["cmp"] == a["cmp"])):
        msg = "unit changed from '%s' to '%s'" % (r["unit"] or "none", a["unit"] or "none")
        findings.append(mk("H1-unit", "CRITICAL", msg, r["surface"], a["surface"], a["line"]))
    for r, a in list(pair(lambda r, a: r["value"] == a["value"])):
        msg = "comparator and unit changed"
        findings.append(mk("H1-comparator", "CRITICAL", msg, r["surface"], a["surface"], a["line"]))
    for r, a in list(pair(lambda r, a: r["unit"] == a["unit"] and r["cmp"] == a["cmp"]
                          and abs(r["line"] - a["line"]) <= 3)):
        msg = "number changed from %s to %s" % (r["value"], a["value"])
        findings.append(mk("H1-number", "CRITICAL", msg, r["surface"], a["surface"], a["line"]))
    for r, a in list(pair(lambda r, a: r["unit"] == a["unit"] and r["cmp"] == a["cmp"]
                          and r["unit"] != "")):
        msg = "number changed from %s to %s" % (r["value"], a["value"])
        findings.append(mk("H1-number", "CRITICAL", msg, r["surface"], a["surface"], a["line"]))
    for r in removed:
        findings.append(mk("H1-dropped", "MAJOR",
                           "quantity present before is missing after (line %d before)" % r["line"],
                           r["surface"], None, r["line"]))
    for a in added:
        findings.append(mk("H1-added", "MAJOR",
                           "new quantity not present before; confirm it is grounded in evidence",
                           None, a["surface"], a["line"]))
    return findings


# ---------------------------------------------------------------------------
# Citations, refs, labels
# ---------------------------------------------------------------------------

CITE_RE = re.compile(
    r"\\[A-Za-z]*?[Cc]ite[A-Za-z]*?(?P<multi>s)?\b\*?\s*(?:\[[^\]]*\]\s*)*"
    r"(?P<keys>\{[^{}]*\}(?(multi)(?:\s*(?:\[[^\]]*\]\s*)*\{[^{}]*\})*))")
MD_CITE_BRACKET_RE = re.compile(r"\[([^\[\]]*@[^\[\]]*)\]")
MD_KEY_RE = re.compile(r"(?<![\w.])-?@([A-Za-z0-9_][\w:.#$%&+?<>~/-]*)")
REF_RE = re.compile(
    r"\\(?:ref|cref|Cref|autoref|eqref|pageref|vref|nameref|subref|labelcref|figref|tabref)\*?\s*\{([^{}]*)\}")
RANGE_REF_RE = re.compile(r"\\[cC]refrange\*?\s*\{([^{}]*)\}\s*\{([^{}]*)\}")
HYPERREF_RE = re.compile(r"\\hyperref\s*\[([^\]]*)\]")
LABEL_RE = re.compile(r"\\label\s*\{([^{}]*)\}")


def split_keys(s):
    return [k.strip() for k in s.split(",") if k.strip()]


def extract_with_lines(regex, text, splitter=split_keys):
    found = []
    for m in regex.finditer(text):
        for key in splitter(m.group(1)):
            found.append((key, line_of(text, m.start())))
    return found


def extract_cites(text):
    found = []
    for match in CITE_RE.finditer(text):
        groups = re.sub(r"\[[^\]]*\]", "", match["keys"])
        for group in re.findall(r"\{([^{}]*)\}", groups):
            found.extend((key, line_of(text, match.start())) for key in split_keys(group))
    for match in MD_KEY_RE.finditer(text):
        found.append((match[1].rstrip(".,;:"), line_of(text, match.start())))
    return found


def extract_refs(text):
    found = extract_with_lines(REF_RE, text) + extract_with_lines(HYPERREF_RE, text)
    for match in RANGE_REF_RE.finditer(text):
        found.extend((target.strip(), line_of(text, match.start())) for target in match.groups())
    return found


def extract_labels(text):
    return extract_with_lines(LABEL_RE, text)


def first_lines(pairs):
    d = {}
    for k, ln in pairs:
        d.setdefault(k, ln)
    return d


def diff_keyset(kind, before_pairs, after_pairs, mutate_check):
    findings = []
    b = first_lines(before_pairs)
    a = first_lines(after_pairs)
    removed = [k for k in b if k not in a]
    added = [k for k in a if k not in b]
    if mutate_check:
        for r in list(removed):
            best, best_ratio = None, 0.0
            for ad in added:
                ratio = difflib.SequenceMatcher(None, r, ad).ratio()
                if ratio > best_ratio:
                    best, best_ratio = ad, ratio
            if best is not None and best_ratio >= 0.75:
                findings.append(mk("%s-mutated" % kind, "CRITICAL",
                                   "%s key mutated: '%s' -> '%s'" % (kind, r, best),
                                   r, best, a[best]))
                removed.remove(r)
                added.remove(best)
    sev = "MAJOR"
    for r in removed:
        findings.append(mk("%s-removed" % kind, sev,
                           "%s key '%s' present before is missing after (line %d before)"
                           % (kind, r, b[r]), r, None, b[r]))
    for ad in added:
        findings.append(mk("%s-added" % kind, sev,
                           "%s key '%s' is new; %s" % (
                               kind, ad,
                               "verify the entry exists and supports the sentence"
                               if kind == "citation" else "check cross-references still resolve"),
                           None, ad, a[ad]))
    return findings


# ---------------------------------------------------------------------------
# Placeholders, chat residue, term locks
# ---------------------------------------------------------------------------

PLACEHOLDER_RE = re.compile(
    r"\\(?:TODO|todo)\*?(?:\s*\[[^\]]*\])?\s*\{[^{}]*\}"
    r"|\\(?:TODO|todo)(?![A-Za-z])"
    r"|\bTODO\b|\bTBD\b|\bFIXME\b"
    r"|\\(?:evref|fixme)\s*\{[^{}]*\}|\bXXX\b|\[(?:CLARIFY|CITE|citation needed)\]|\[CLARIFY:[^\]]*\]|\[AMOUNT[^\]]*\]|\[VERIFY(?::[^\]]*)?\]")
CHAT_RESIDUE = [
    r"here(?:'s| is) (?:the|a|an|your) (?:revised|updated|improved|rewritten|polished|edited|final)",
    r"below is (?:the|a|an|your) (?:revised|updated|improved|rewritten|polished)",
    r"certainly!", r"certainly, here", r"sure!", r"sure, here", r"of course!",
    r"as an ai(?: assistant| language model)?\s*,\s*i\b",
    r"as a large language model\s*,\s*i\b", r"as an language model\s*,\s*i\b",
    r"i hope this helps", r"let me know if you(?:'d| would)? like",
    r"feel free to (?:ask|let me know)", r"i(?:'ve| have) (?:revised|rewritten|polished|updated) (?:the|your)",
    r"great question", r"happy to help",
]
CHAT_RE = re.compile(r"\b(?:" + "|".join(CHAT_RESIDUE) + ")", re.IGNORECASE)
QUOTED_RE = re.compile(r"\\begin\{(quote|quotation)\}[\s\S]*?\\end\{\1\}|"
                       r"‘‘[^’]*’’|“[^”]*”|‘[^’]*’|\x60\x60[\s\S]*?''|\"[^\"\n]*\"|(?<!\w)'[^'\n]+'(?!\w)")


def placeholders(text):
    out = []
    lines = text.split("\n")
    for m in PLACEHOLDER_RE.finditer(text):
        ln = line_of(text, m.start())
        line_text = lines[ln - 1]
        col = m.start() - text.rfind("\n", 0, m.start()) - 1
        if any(defn.start() <= col < defn.end() for defn in MACRO_RE.finditer(line_text)):
            continue
        out.append((re.sub(r"\s+", " ", m.group(0)), ln))
    return out


def load_term_locks(path):
    if not path:
        return []
    raw = read_text(path)
    try:
        data = json.loads(raw)
    except ValueError as exc:
        raise InputError("term-lock file %s must be JSON (JSON is valid YAML): %s" % (path, exc))
    locks = data.get("term_locks") if isinstance(data, dict) else data
    if not isinstance(locks, list):
        raise InputError("term-lock file %s needs a top-level 'term_locks' list" % path)
    clean = []
    for i, lock in enumerate(locks):
        if not isinstance(lock, dict) or not isinstance(lock.get("canonical"), str) or not lock["canonical"].strip():
            raise InputError("term_locks[%d] needs a 'canonical' string" % i)
        for field in ("allowed_forms", "disallowed_equivalences"):
            entries = lock.get(field, [])
            if not isinstance(entries, list) or not all(isinstance(item, str) and item.strip() for item in entries):
                raise InputError("term_locks[%d].%s must be a list of phrases" % (i, field))
        if lock.get("abbreviation") is not None and not isinstance(lock["abbreviation"], str):
            raise InputError("term_locks[%d].abbreviation must be a string or null" % i)
        clean.append(lock)
    return clean


def load_revision_edits(path):
    if not path:
        return []
    raw = read_text(path)
    try:
        plan = json.loads(raw)
    except ValueError as exc:
        raise InputError("revision-plan file %s must be JSON: %s" % (path, exc))
    if not isinstance(plan, dict) or plan.get("version") != 1:
        raise InputError("revision-plan file %s needs version 1" % path)
    sources = plan.get("sources")
    targets = plan.get("targets")
    if not isinstance(sources, dict) or not sources or not isinstance(targets, list) or not targets:
        raise InputError("revision-plan file %s needs nonempty 'sources' and 'targets'" % path)
    edits = []
    for target in targets:
        for edit in target.get("edits") or []:
            old, new = edit.get("old"), edit.get("new")
            refs = edit.get("source_ids")
            if not isinstance(old, str) or not old or not isinstance(new, str) or old == new:
                raise InputError("each revision-plan edit needs nonempty 'old' and changed 'new'")
            if not isinstance(refs, list) or not refs or any(r not in sources for r in refs):
                raise InputError("each revision-plan edit needs known 'source_ids'")
            edits.append({
                "path": target.get("path"),
                "old": old,
                "new": new,
                "source_ids": refs,
                "old_norm": " ".join(normalize_quantities(old, True).split()),
                "new_norm": " ".join(normalize_quantities(new, True).split()),
                "old_cites": {k for k, _ in extract_cites(old)},
                "new_cites": {k for k, _ in extract_cites(new)},
            })
    return edits


def span_line_bounds(full_text, snippet):
    idx = full_text.find(snippet)
    if idx < 0:
        return None
    start_ln = line_of(full_text, idx)
    end_ln = line_of(full_text, idx + len(snippet) - 1)
    return (start_ln, end_ln)


def matches_declared_edit(finding, edit, b_text, a_text):
    chk = finding["check"]
    if not (chk.startswith("H1-") or chk.startswith("citation-")):
        return False
    old_ok = new_ok = True
    bef, aft = finding["before"], finding["after"]
    if chk == "citation-context" and (isinstance(bef, dict) or isinstance(aft, dict)):
        b_keys = set(bef or {})
        a_keys = set(aft or {})
        return bool((b_keys | a_keys) & (edit["old_cites"] | edit["new_cites"]))
    if bef is not None:
        b_str = str(bef)
        old_ok = (b_str in edit["old"] or b_str in edit["old_norm"] or b_str in edit["old_cites"])
    if aft is not None:
        a_str = str(aft)
        new_ok = (a_str in edit["new"] or a_str in edit["new_norm"] or a_str in edit["new_cites"])
    if not (old_ok and new_ok):
        return False
    if finding["line"] is not None:
        side_text = b_text if aft is None else a_text
        side_snip = edit["old"] if aft is None else edit["new"]
        bounds = span_line_bounds(side_text, side_snip)
        if bounds is not None and not (bounds[0] <= finding["line"] <= bounds[1]):
            return False
    return True


def phrase_re(phrase):
    parts = [re.escape(p) for p in phrase.split()]
    return re.compile(r"(?<![\w-])" + r"\s+".join(parts) + r"(?![\w-])", re.IGNORECASE)


def term_lock_hits(text, locks):
    """Yield (lock, disallowed_phrase, matched_text, line)."""
    hits = []
    for lock in locks:
        protected = []
        forms = [lock.get("canonical")] + list(lock.get("allowed_forms") or [])
        if lock.get("abbreviation"):
            forms.append(lock["abbreviation"])
        for form in forms:
            if form:
                protected.extend((m.start(), m.end()) for m in phrase_re(form).finditer(text))
        for bad in lock.get("disallowed_equivalences") or []:
            if not bad:
                continue
            for m in phrase_re(bad).finditer(text):
                if any(s <= m.start() and m.end() <= e for s, e in protected):
                    continue
                hits.append((lock, bad, m.group(0), line_of(text, m.start())))
    return hits


# ---------------------------------------------------------------------------
# Findings
# ---------------------------------------------------------------------------

def mk(check, severity, message, before, after, line, path=None):
    f = OrderedDict()
    f["check"] = check
    f["severity"] = severity
    f["message"] = message
    f["before"] = before
    f["after"] = after
    f["line"] = line
    if path is not None:
        f["file"] = path
    return f


def summarize(findings, mode, extra):
    s = OrderedDict()
    s["mode"] = mode
    s["total"] = len(findings)
    s["by_severity"] = OrderedDict(
        (k, sum(1 for f in findings if f["severity"] == k)) for k in SEV_ORDER)
    s["by_check"] = OrderedDict(sorted(Counter(f["check"] for f in findings).items()))
    s.update(extra)
    return s


def emit(findings, summary, as_json, label, fail_on):
    findings.sort(key=lambda f: (f.get("file") or "", f["line"] or 0, SEV_ORDER[f["severity"]]))
    if as_json:
        print(json.dumps({"findings": findings, "summary": summary}, indent=2, ensure_ascii=False))
    else:
        if not findings:
            print("%s: no findings." % label)
        for f in findings:
            where = "%s:%s" % (f.get("file") or label, f["line"])
            print("%s [%s] %s: %s" % (where, f["severity"], f["check"], f["message"]))
            if f["before"] is not None or f["after"] is not None:
                if f["before"] is not None and f["after"] is not None:
                    print("    %r -> %r" % (f["before"], f["after"]))
                else:
                    print("    %r" % (f["before"] if f["before"] is not None else f["after"]))
        if findings:
            sev = summary["by_severity"]
            print("%d finding(s): %d CRITICAL, %d MAJOR, %d MINOR." % (
                summary["total"], sev["CRITICAL"], sev["MAJOR"], sev["MINOR"]))
    return int(any(SEV_ORDER[f["severity"]] <= SEV_ORDER[fail_on] for f in findings))


# ---------------------------------------------------------------------------
# diff
# ---------------------------------------------------------------------------

def run_diff(args):
    findings = []
    locks = load_term_locks(args.term_locks)
    declared_edits = load_revision_edits(getattr(args, "revision_plan", None))

    def inspect(path):
        files = collect_files(path, findings, numeric_macros=True)
        full = "\n".join(t for _, t, _ in files)
        origins = [(name, offset + i + 1) for name, body, offset in files
                   for i in range(body.count("\n") + 1)]
        quantities, citations, spans = [], [], []
        start = 0
        # Preserve bracketed Pandoc citations as a single span across semicolons.
        boundaries = MD_CITE_BRACKET_RE.sub(lambda m: m[0].replace(";", ","), full)
        for match in list(SPAN_BREAK.finditer(boundaries)) + [None]:
            stop = match.start() if match else len(full)
            span = full[start:stop]
            if span.strip():
                normalized = normalize_quantities(span, is_latex(path, full))
                quantities.extend(extract_quantities(normalized, len(spans), line_of(full, start) - 1))
                citations.append(Counter(key for key, _ in extract_cites(span)))
                spans.append(" ".join(span.split()))
            start = match.end() if match else stop
        return full, quantities, citations, spans, origins

    b_text, bq, bc, bs, before_origins = inspect(args.before)
    a_text, aq, ac, after_spans, after_origins = inspect(args.after)
    # Anchor unchanged sentences, then compare edited spans in source order.
    alignment = {}
    for _, i, j, k, end in difflib.SequenceMatcher(None, bs, after_spans, autojunk=False).get_opcodes():
        for a, b in zip(range(k, end), range(i, j)):
            alignment[a] = b
    for q in aq:
        q["span"] = alignment.get(q["span"], -1 - q["span"])
    findings += diff_quantities(bq, aq)
    common = {k for span in bc for k in span} & {k for span in ac for k in span}
    old = {i: c for i, c in enumerate(bc)}
    new = {alignment.get(i, -1-i): c for i, c in enumerate(ac)}
    for i in sorted(set(old) | set(new)):
        old_keys = {k: n for k, n in old.get(i, {}).items() if k in common}
        new_keys = {k: n for k, n in new.get(i, {}).items() if k in common}
        if old_keys != new_keys:
            findings.append(mk("citation-context", "MAJOR", "citation binding changed in aligned span",
                               old_keys, new_keys, None))
    findings += diff_keyset("citation", extract_cites(b_text), extract_cites(a_text), True)
    evidence_ref = re.compile(r"\\evref\s*\{([^{}]+)\}")
    findings += diff_keyset("evidence-ref", extract_with_lines(evidence_ref, b_text),
                            extract_with_lines(evidence_ref, a_text), False)
    findings += diff_keyset("ref", extract_refs(b_text), extract_refs(a_text), False)
    findings += diff_keyset("label", extract_labels(b_text), extract_labels(a_text), False)

    before_hits = Counter((id(h[0]), h[1].lower()) for h in term_lock_hits(b_text, locks))
    seen = Counter()
    for lock, bad, matched, ln in term_lock_hits(a_text, locks):
        key = (id(lock), bad.lower())
        seen[key] += 1
        new = seen[key] > before_hits.get(key, 0)
        findings.append(mk(
            "term-lock", "MAJOR" if new else "MINOR",
            "%s disallowed equivalent '%s' for locked term '%s'" % (
                "new" if new else "pre-existing", matched, lock["canonical"]),
            None, matched, ln))

    b_ph = Counter(p for p, _ in placeholders(b_text))
    seen_ph = Counter()
    for p, ln in placeholders(a_text):
        seen_ph[p] += 1
        if seen_ph[p] > b_ph.get(p, 0):
            findings.append(mk("placeholder", "MAJOR",
                               "new unresolved placeholder introduced", None, p, ln))

    if declared_edits:
        for f in findings:
            for edit in declared_edits:
                if matches_declared_edit(f, edit, b_text, a_text):
                    f["severity"] = "INFO"
                    f["evidenced_update"] = True
                    f["source_ids"] = list(edit["source_ids"])
                    f["message"] = "%s (evidenced by revision plan: %s)" % (
                        f["message"], ", ".join(edit["source_ids"]))
                    break

    for f in findings:
        if "file" in f:
            continue
        old_side = f["after"] is None
        f["file"] = args.before if old_side else args.after
        origins = before_origins if old_side else after_origins
        if f["line"] and 0 < f["line"] <= len(origins):
            f["file"], f["line"] = origins[f["line"] - 1]

    summary = summarize(findings, "diff", OrderedDict(
        [("before", args.before), ("after", args.after),
         ("term_locks", args.term_locks),
         ("revision_plan", getattr(args, "revision_plan", None))]))
    return emit(findings, summary, args.json, args.after, args.fail_on)


# ---------------------------------------------------------------------------
# scan
# ---------------------------------------------------------------------------

INPUT_RE = re.compile(r"\\(?:(?:input|include|subfile)\b\s*(?:\{([^{}]+)\}|([^\s{}%]+))"
                      r"|import\s*\{([^{}]*)\}\s*\{([^{}]+)\})")


def collect_files(path, findings, numeric_macros=False, suppressions=None):
    """Yield visible source chunks in reading order, retaining original line numbers."""
    root = os.path.dirname(os.path.abspath(path))
    chunks = []
    def visit(name, parents, in_preamble=False):
        raw = read_text(name)
        latex = is_latex(name, raw)
        suppressed = suppressions.setdefault(name, set()) if suppressions is not None else None
        body = strip_comments(raw, suppressed) if latex else raw
        boundary = re.search(r"\\begin\{document\}", body) if latex else None
        head_end = len(body) if in_preamble else boundary.end() if boundary else 0
        if head_end:
            body = preamble_tokens(body[:head_end], numeric_macros) + body[head_end:]
        end_doc = re.search(r"\\end\{document\}", body) if latex else None
        if end_doc:
            body = body[:end_doc.start()]
        pos = 0
        for match in INPUT_RE.finditer(body) if latex else ():
            if match.start() > pos:
                chunks.append((name, body[pos:match.start()], body.count("\n", 0, pos)))
            child = match[1] or match[2] or os.path.join(match[3], match[4])
            candidates = (os.path.join(base, child + ext) for base in (root, os.path.dirname(name))
                          for ext in ("", ".tex"))
            target = next((os.path.realpath(p) for p in candidates if os.path.isfile(p)), None)
            if target is None or target in parents or len(parents) >= 64:
                findings.append(mk("input-unresolved", "MAJOR", "missing, recursive or too deeply nested input",
                                   None, child, line_of(body, match.start()), name))
            else:
                if visit(target, parents | {target}, match.start() < head_end):
                    return True
            pos = match.end()
        chunks.append((name, body[pos:], body.count("\n", 0, pos)))
        return end_doc is not None
    visit(path, {os.path.realpath(path)})
    return chunks


ACRONYM_ALLOW = {
    "IOT", "CPS", "ML", "AI", "LLM", "GPU", "CPU", "BLE", "USB", "TLS", "DNS", "OS",
    "API", "HTTP", "HTTPS", "IP", "TCP", "UDP", "URL", "RAM", "SSL", "SQL", "PDF",
    "GPS", "RF", "PC", "ID", "UI", "OK", "US", "EU", "UK", "NSF", "DARPA", "LIDAR",
}
ACRONYM_ALLOW.update("PLC MEMS NIDS SCADA DoS DDoS MitM XSS CSRF SSRF ROP CFI TEE SGX TCB CVE CVSS FPR TPR FNR AUC ROC MCC WiFi LTE RFID CAN ECU UART JTAG RTOS eBPF ASLR SoK IRB CUI BAA PAPPG DMSP MQTT SOC AES".upper().split())
ROMAN_RE = re.compile(r"^[IVXLCDM]+$")
ACR_TOKEN_RE = re.compile(r"(?<![\w-])([A-Za-z0-9]*[A-Z][A-Za-z0-9]*)(?![\w])")


def acronym_candidates(text):
    out = []
    for m in ACR_TOKEN_RE.finditer(text):
        tok = m.group(1)
        letters = [c for c in tok if c.isalpha()]
        uppers = [c for c in letters if c.isupper()]
        if len(uppers) < 2 or len(uppers) < 0.4 * len(letters):
            continue
        base = tok[:-1] if tok.endswith("s") and sum(1 for c in tok[:-1] if c.isupper()) >= 2 else tok
        if ROMAN_RE.match(base):
            continue
        out.append((base, m.start()))
    return out


def find_abstract(text, latex):
    """Return (start_offset, abstract_text) or None."""
    m = re.search(r"\\begin\{abstract\}(.*?)\\end\{abstract\}", text, re.DOTALL)
    if m:
        return m.start(1), m.group(1)
    m = re.search(r"\\abstract\s*\{", text)
    if m:
        depth, i = 1, m.end()
        while i < len(text) and depth:
            depth += {"{": 1, "}": -1}.get(text[i], 0)
            i += 1
        return m.end(), text[m.end():i - 1]
    m = re.search(r"(?im)^#{1,6}[ \t]*abstract\b.*$", text)
    if m:
        nxt = re.search(r"(?m)^#{1,6}[ \t]", text[m.end():])
        end = m.end() + nxt.start() if nxt else len(text)
        return m.end(), text[m.end():end]
    m = re.search(r"(?im)^(?:\*\*|__)?abstract\b(?:\*\*|__)?[ \t]*[:.\-—]?", text)
    if m:
        nxt = re.search(r"\n[ \t]*\n", text[m.end():])
        end = m.end() + nxt.start() if nxt else len(text)
        return m.end(), text[m.end():end]
    return None


def check_abstract_acronyms(text, latex, path):
    found = find_abstract(text, latex)
    if not found:
        return []
    start, abstract = found
    clean = abstract
    if latex:
        clean = ARG_CMD_RE.sub(keep_newlines, clean)
        clean = re.sub(r"\\[A-Za-z]+\*?", " ", clean)
    else:
        clean = re.sub(r"\[[^\[\]]*@[^\[\]]*\]", keep_newlines, clean)
        clean = re.sub(r"\]\([^)]*\)", "]", clean)
    defined = set()
    for m in re.finditer(r"\(\s*([A-Za-z0-9-]+?)s?\s*\)", clean):
        defined.add(m.group(1).upper())
    for m in re.finditer(r"\(\s*([A-Za-z0-9-]+)\s*\)", clean):
        defined.add(m.group(1).upper())
    # "ACR (expanded form)" also counts as a definition.
    for m in re.finditer(r"(?<![\w-])([A-Za-z0-9-]+?)s?\s*\(\s*[a-z][^()]*\)", clean):
        defined.add(m.group(1).upper())
    findings, reported = [], set()
    for acr, off in acronym_candidates(clean):
        up = acr.upper()
        if up in ACRONYM_ALLOW or up in defined or up in reported:
            continue
        reported.add(up)
        findings.append(mk("acronym-undefined", "MINOR",
                           "acronym '%s' used in the abstract without an '(%s)' definition there"
                           % (acr, acr), None, acr, line_of(text, start + off), path))
    return findings


HEADING_RE = re.compile(
    r"\\(?:part|chapter|section|subsection|subsubsection|paragraph)\*?\s*(?:\[[^\]]*\])?\s*\{")
MD_HEADING_RE = re.compile(r"(?m)^#{1,6}[ \t]+(.+?)[ \t#]*$")


def headings(text, latex):
    out = []
    if latex:
        out.extend(m[1].strip().lower().rstrip(".") for m in re.finditer(r"\\noindent\s*\\textbf\{([^{}]+)\}", text))
        for m in HEADING_RE.finditer(text):
            depth, i = 1, m.end()
            while i < len(text) and depth:
                depth += {"{": 1, "}": -1}.get(text[i], 0)
                i += 1
            title = text[m.end():i - 1]
            title = re.sub(r"\\[A-Za-z]+\*?", " ", title).replace("{", " ").replace("}", " ")
            out.append(re.sub(r"\s+", " ", title).strip().lower())
        for m in re.finditer(r"\\begin\{(acks|acknowledgments|acknowledgements)\}", text):
            out.append("acknowledgments")
    for m in MD_HEADING_RE.finditer(text):
        out.append(re.sub(r"\s+", " ", m.group(1)).strip().lower())
    return out


PAPER_TYPES = ["attack", "defense", "measurement", "system", "sok", "ml_sec", "empirical", "theory"]
DOCUMENT_TYPES = ["project_summary", "project_description"]


def check_profile(name, group, titles, args):
    findings = []
    unknown_document = False
    try:
        profile = json.loads(read_text(os.path.join(PLUGIN_ROOT, "resources", group, name + ".yaml")))
        rules = profile["required_sections"]
        if not isinstance(rules, list) or not rules:
            raise ValueError("expected section rules")
        for rule in rules:
            title = rule["title"]
            if (not isinstance(rule["applies_to"], list) or not rule["applies_to"]
                    or not set(rule["applies_to"]).issubset(PAPER_TYPES)
                    or rule["check_target"] not in ("manuscript", "portal_only")
                    or rule["requirement_level"] not in ("mandatory", "conditional", "encouraged")
                    or not isinstance(rule["match"], list) or not all(isinstance(x, str) and x for x in rule["match"])
                    or not rule["match"]):
                raise ValueError("invalid section rule for " + title)
            if args.paper_type not in rule["applies_to"]:
                continue
            if "applies_to_document" in rule:
                documents = rule["applies_to_document"]
                if not isinstance(documents, list) or not documents or not set(documents).issubset(DOCUMENT_TYPES):
                    raise ValueError("invalid document types for " + title)
                if args.document_type not in documents:
                    unknown_document |= args.document_type is None
                    continue
            if rule["check_target"] == "portal_only":
                findings.append(mk("portal-reminder", "INFO", "Verify submission form: " + title,
                                   None, title, None, args.draft))
                continue
            severity = {"mandatory": "MAJOR", "conditional": "MINOR", "encouraged": "MINOR"}[rule["requirement_level"]]
            matches = [r"\b" + re.escape(t.lower()) + r"\b" for t in rule["match"]]
            if any(re.search(pattern, heading) for heading, app in titles for pattern in matches
                   if app or rule["kind"] != "appendix"):
                continue
            findings.append(mk("venue-section-missing" if group == "venues" else "funder-section-missing",
                               severity, title + ". " + rule["note"], None, title, None, args.draft))
        if unknown_document:
            findings.append(mk("funder-document-type", "INFO",
                               "Specify --document-type to check the headings for the relevant NSF document.",
                               None, name, None, args.draft))
    except (InputError, ValueError, KeyError, TypeError, AttributeError) as exc:
        findings.append(mk("profile-error", "MAJOR", "Cannot check profile %s: %s" % (name, exc),
                           None, name, None, args.draft))
    return findings


def run_scan(args):
    locks = load_term_locks(args.term_locks)
    declared_edits = load_revision_edits(getattr(args, "revision_plan", None))
    findings = []
    suppressions = {}
    files = collect_files(args.draft, findings, suppressions=suppressions)
    appendix = False
    all_refs, all_labels, all_headings = set(), [], []
    for path, body, offset in files:
        text = "\n" * offset + body
        latex = is_latex(path, text)
        ext_tex = os.path.splitext(path)[1].lower() in (".tex", ".latex", ".ltx")

        for p, ln in placeholders(text):
            findings.append(mk("placeholder", "MAJOR", "unresolved placeholder", None, p, ln, path))

        expression = QUOTED_RE.sub(keep_newlines, text)
        for m in CHAT_RE.finditer(expression):
            findings.append(mk("E6-chat-residue", "MAJOR",
                               "assistant chat residue in manuscript text",
                               None, m.group(0), line_of(expression, m.start()), path))
        if ext_tex or latex:
            for m in re.finditer(r"(?m)^[ \t]*(```|~~~)[^\n]*$", expression):
                findings.append(mk("E6-markdown-fence", "MAJOR",
                                   "Markdown code fence inside a LaTeX file",
                                   None, m.group(0).strip(), line_of(expression, m.start()), path))
            for m in re.finditer(r"(?m)^[ \t]*#{1,6}[ \t]+\S[^\n]*$", expression):
                findings.append(mk("E6-markdown-heading", "MINOR",
                                   "Markdown heading inside a LaTeX file",
                                   None, m.group(0).strip(), line_of(expression, m.start()), path))
            for m in re.finditer(r"(?<!\w)\*\*(?=\S)[^*\n]{1,80}?(?<=\S)\*\*(?!\w)", expression):
                findings.append(mk("E6-markdown-bold", "MINOR",
                                   "Markdown bold markup inside a LaTeX file",
                                   None, m.group(0), line_of(expression, m.start()), path))

        findings += check_abstract_acronyms(text, latex, path)

        for lock, bad, matched, ln in term_lock_hits(text, locks):
            findings.append(mk("term-lock", "MAJOR",
                               "disallowed equivalent '%s' for locked term '%s'"
                               % (matched, lock["canonical"]), None, matched, ln, path))

        all_refs.update(k for k, _ in extract_refs(text))
        all_labels.extend((k, ln, path) for k, ln in extract_labels(text))
        for part in re.split(r"(\\appendix\b)", text):
            if part == r"\appendix":
                appendix = True
            else:
                all_headings.extend((heading, appendix or heading.startswith("appendix ")) for heading in headings(part, latex))

    for key, ln, path in all_labels:
        if re.match(r"(fig|tab|tbl)[:\-]", key) and key not in all_refs:
            findings.append(mk("label-unreferenced", "MINOR",
                               "label '%s' is never referenced (\\ref, \\cref, \\Cref, \\autoref)"
                               % key, None, key, ln, path))

    if args.venue:
        findings += check_profile(args.venue, "venues", all_headings, args)
    if args.funder:
        if not args.document_type:
            names = [os.path.splitext(os.path.basename(args.draft))[0]] + [title for title, _ in all_headings]
            source = strip_comments(read_text(args.draft))
            names.extend(re.findall(r"\\title\s*\{([^{}\n]+)\}", source))
            inferred = {re.sub(r"[-\s]+", "_", title.strip().lower()) for title in names} & set(DOCUMENT_TYPES)
            if len(inferred) == 1:
                args.document_type = inferred.pop()
        findings += check_profile(args.funder, "funders", all_headings, args)

    findings = [f for f in findings if f["check"] == "input-unresolved"
                or f["line"] not in suppressions.get(f["file"], set())]
    summary = summarize(findings, "scan", OrderedDict(
        [("files", list(dict.fromkeys(p for p, _, _ in files))), ("venue", args.venue),
         ("term_locks", args.term_locks)]))
    return emit(findings, summary, args.json, args.draft, args.fail_on)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

class Parser(argparse.ArgumentParser):
    def error(self, message):
        self.print_usage(sys.stderr)
        sys.stderr.write("%s: error: %s\n" % (self.prog, message))
        sys.exit(2)


def build_parser():
    parser = Parser(
        prog="verify_prose_fidelity.py",
        description="Deterministic H1/citation/ref/term-lock/placeholder checks for revisions "
                    "(diff) and drafts (scan). Exit 0 = below threshold, 1 = threshold reached, 2 = usage error.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Examples:\n"
            "  verify_prose_fidelity.py diff --before v3/eval.tex --after v4/eval.tex --json\n"
            "  verify_prose_fidelity.py scan paper/main.tex --venue usenix "
            "--term-locks term_locks.json\n\n"
            "Term-lock file (JSON):\n"
            '  {"term_locks": [{"canonical": "sensor spoofing", "allowed_forms": [...],\n'
            '    "abbreviation": null, "disallowed_equivalences": ["sensor jamming"],\n'
            '    "definition": "...", "scope": "paper"}]}'
        ),
    )
    sub = parser.add_subparsers(dest="command", parser_class=Parser)
    d = sub.add_parser("diff", help="compare two versions for meaning drift",
                       description="Compare --before and --after for H1 quantity drift, citation "
                                   "and ref/label changes, Term Lock violations, and new placeholders.")
    d.add_argument("--before", required=True, help="earlier version (.tex, .md, or text)")
    d.add_argument("--after", required=True, help="revised version")
    d.add_argument("--term-locks", help="Term Lock JSON file")
    d.add_argument("--revision-plan", help="revision plan JSON declaring source-backed edits")
    d.add_argument("--json", action="store_true", help="emit JSON")
    s = sub.add_parser("scan", help="scan one draft for residue and missing pieces",
                       description="Scan a draft for placeholders, chat residue, undefined abstract "
                                   "acronyms, unreferenced fig/tab labels, Term Lock violations, and "
                                   "venue-required sections. Files pulled in with \\input/\\include "
                                   "are scanned too.")
    s.add_argument("draft", help="draft file (.tex or .md)")
    s.add_argument("--venue", choices=VENUES, help="check required sections from resources/venues/<venue>.yaml")
    s.add_argument("--term-locks", help="Term Lock JSON file")
    s.add_argument("--json", action="store_true", help="emit JSON")
    d.add_argument("--follow-inputs", action="store_true", help="follow includes (also enabled by default)")
    s.add_argument("--paper-type", choices=PAPER_TYPES, default="system")
    s.add_argument("--funder", choices=["nsf_pappg", "nsf_satc", "nsf_career", "darpa"])
    s.add_argument("--document-type", choices=DOCUMENT_TYPES,
                   help="NSF document being checked; use for a draft or excerpt with no document title")
    for command in (d, s):
        command.add_argument("--fail-on", choices=["CRITICAL", "MAJOR", "MINOR"], default="MAJOR")
    return parser


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    if not args.command:
        parser.print_help(sys.stderr)
        return 2
    try:
        if args.command == "diff":
            return run_diff(args)
        return run_scan(args)
    except InputError as exc:
        sys.stderr.write("verify_prose_fidelity: error: %s\n" % exc)
        return 2


if __name__ == "__main__":
    sys.exit(main())
