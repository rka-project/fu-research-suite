---
name: grounded-review-and-polish
description: Runs grounded, evidence-anchored review and meaning-preserving revision of security papers, NSF/DARPA proposals, and rebuttals, using E1-E7 and H1/H2 checks, typed findings, a 7-axis change report, deterministic fidelity scripts, and fresh-context PC or panel simulation. Use when updating an existing manuscript from slides, new evidence or collaborator comments, or when asked to review, polish, tighten, check a revision for drift, simulate reviewers, adjudicate reviews, or prepare a rebuttal.
---

# Grounded Review and Polish

For Writer-managed work, the [revision handoff](./references/writer-handoff.md) overrides direct polish and model dispatch. Preview only admitted edits. Missing or stale admission allows inspection only.

For a requested sentence, label or paragraph, output only that text. For review, anchor issues to spans and explain their reader impact. Pass / No change is valid.

**Advise / Polish** starts immediately on existing text, including pasted spans and rebuttals. When the PI supplies a manuscript plus updated slides, evidence or coauthor comments, [revise the current manuscript](./references/revise-existing-manuscript.md). Default to the smallest supported local revision and show the diff unless only clean text is requested. For pasted text, bind the patch to a local ID such as `legacy:p1.s1`. Preserve protected facts, terms and human edits; mark missing IR context `unassessed`. Re-read the base before applying. Keep seven-axis checks in authoring IR.

Routine copyedits, label fixes and evidenced single-sentence edits run directly in one agent. At the three high-leverage gates (paper decisive claims/citations/numbers, proposal cold/coherence audits, rendered figures), run an isolated **Cross-Family Checker** via the [paper or rebuttal handoff](./references/paper-rebuttal-exchange.md) (swapped whenever Maker matches Checker family). Give numerical checkers frozen data and metrics before showing author results, keep prior judgments outside the packet, log [review receipts](../research-orchestrator/references/review-receipts.md), and continue work on unaffected targets.

## Inputs to load before reviewing

Read the target and its neighbors. Where available, load its Paragraph Contract, Sentence Intents, Evidence Uses, RKA claim scope, Term Locks and Author Style Profile.

Shared references:

- [E1-E7, H1, H2 audit and routing table](../../resources/expression_audit_e1_e7.yaml)
- [Finding schema](../../resources/finding_schema.json)
- [7-axis change report schema](../../resources/change_report_7axis.json)
- [Claim ladder: evidence level to allowed verbs](../../resources/claim_ladder.yaml)
- Domain pitfalls: [Arp'22 ML-for-security P1-P10](../../resources/pitfalls/arp22_ml_sec.yaml), [van der Kouwe'19 benchmarking flaws](../../resources/pitfalls/kouwe19_bench.yaml), [grant antipatterns GA-01..GA-14](../../resources/pitfalls/grant_antipatterns.yaml)
- [Term locks and author style calibration](./references/term-and-style.md)
- [PC, panel, kill-argument, and rebuttal simulation](./references/panel-pc-rebuttal.md)

## The grounded checks

E1–E7 require a concrete effect on the reader and the approved intent.

| ID | Inspect | Raise only when |
|---|---|---|
| E1 | Inflated importance | Significance or support exceeds the selected evidence |
| E2 | Staged openings, contrasts, closing lessons | The move adds no distinction or orientation the reader still needs |
| E3 | Mechanical parallelism | Repetition hides distinct relationships |
| E4 | Hidden actors | The reader cannot tell which component or attacker acts on what, across which trust boundary |
| E5 | Stacked qualifiers | Wording can go without changing scope, uncertainty, or attribution |
| E6 | Chat residue, decorative formatting | A wrapper or label interferes with the document's purpose |
| E7 | Reader mismatch | The passage repeats settled context or assumes knowledge the reader lacks |
| H1 | Quantitative fidelity | A value, comparator, unit, denominator, baseline, or condition changed |
| H2 | Invented mechanism | A data structure, algorithm, causal story, or bound appears that the evidence does not contain |

Protect necessary hedges, repeated canonical terms, real contrasts, and threat-model conditions. "Under a co-located BLE relay attacker" is science, not filler.

## Findings

Write findings as a JSON array that conforms to the finding schema. Required fields: `id`, `severity` (CRITICAL, MAJOR, MINOR), `responsible_layer`, `category`, `exact_quote`, `location`, `basis_id`, `reader_consequence`, `uncertainty`, `protected_meaning`, `repair_options`, `rka_refs`. Optional: `disposition`, `persona`.

```json
{"id": "F-007", "severity": "MAJOR", "responsible_layer": "science",
 "category": "EXPR-H1", "exact_quote": "detects all relay attempts within 40 ms",
 "location": "sec:eval, para 3, sent 2", "basis_id": "obs_EXAMPLE01",
 "reader_consequence": "Reader believes detection is complete; the observation reports a lower bound on 3 lock models only.",
 "uncertainty": "low", "protected_meaning": "relay detection latency bound and tested lock models",
 "repair_options": ["Restore the approved scope: 'on the three tested lock models'", "Reopen claim scope if broader coverage is intended"],
 "rka_refs": ["clm_EXAMPLE02", "obs_EXAMPLE01"]}
```

## Route to the smallest responsible layer

| Layer | Typical trigger | Never do |
|---|---|---|
| `science` | Unsupported scope, missing evidence, H2 invention | Rescue it with stronger or vaguer rhetoric |
| `discourse` | Missing warrant, wrong paragraph job, duplicate move | Hide a gap behind "therefore" |
| `terminology` | Concept conflation, Term Lock violation | Regex-replace an alias globally |
| `expression` | Same-meaning clarity defect in one admitted intent | Rewrite the surrounding section |
| `preference_no_change` | Taste only, or the passage already works | Turn it into a blocker or a global rule |

`preference_no_change` is a routing outcome, not a schema layer. Record a taste-only item with `responsible_layer: "expression"` and `disposition: "no_change"`, or log a pass with no finding. The orchestrator checks science findings against frozen evidence. Propose a local correction to restore approved meaning. Take a changed scope, metric or new experiment commitment to the PI.

## Patches and the 7-axis change report

Each patch references its findings, base revision, target, protected spans and acceptance condition. Record each patch’s axes locally. Show the report when requested; an `unknown` axis forces review. The axes are scientific record, expressed proposition, evidence and citations, quantitative meaning, concept and terminology, discourse and mapping, and style and authorization. "Claims changed: none" alone is insufficient. Restoring an approved qualifier leaves the claim unchanged but changes what the sentence says. Report both.

## Deterministic checks

Run these commands when the manuscript files and execution tools are available. For text-only requests, finish the manual review and report which checks you performed. Use absolute manuscript paths. Fidelity lint exits 1 at the selected severity (MAJOR by default), 0 below threshold and 2 on input or usage errors.

- [verify_prose_fidelity.py](./scripts/verify_prose_fidelity.py), `diff` mode, checks file-backed patches. It catches comparator, unit, and number drift (`> 3,000` becoming `3,000`), mutated `\cite` or `[@key]` keys, changed `\ref`/`\label`, Term Lock violations, and new TODO, TBD, or FIXME markers.

```bash
SUITE_DIR="${HOME}/.gemini/config/plugins/fu-research-suite"
PROJECT_DIR="/absolute/path/to/manuscript-project"
python3 "$SUITE_DIR/skills/grounded-review-and-polish/scripts/verify_prose_fidelity.py" diff --before "$PROJECT_DIR/v3/eval.tex" --after "$PROJECT_DIR/v4/eval.tex" --term-locks "$PROJECT_DIR/authoring-ir/term_locks.json" --json
```

- `scan` mode checks a manuscript file before a reviewer pass. It catches unresolved placeholders, E6 chat residue, undefined acronyms in the abstract, unreferenced figure or table labels, and missing venue-required sections.

```bash
SUITE_DIR="${HOME}/.gemini/config/plugins/fu-research-suite"
PROJECT_DIR="/absolute/path/to/manuscript-project"
python3 "$SUITE_DIR/skills/grounded-review-and-polish/scripts/verify_prose_fidelity.py" scan "$PROJECT_DIR/paper/main.tex" --venue usenix --term-locks "$PROJECT_DIR/authoring-ir/term_locks.json"
```

- [validate_findings.py](./scripts/validate_findings.py) runs on every findings file. With `--manuscript`, any finding whose `exact_quote` is absent from the text is quarantined for PI inspection after exact and normalized matching.

```bash
SUITE_DIR="${HOME}/.gemini/config/plugins/fu-research-suite"
PROJECT_DIR="/absolute/path/to/manuscript-project"
python3 "$SUITE_DIR/skills/grounded-review-and-polish/scripts/validate_findings.py" "$PROJECT_DIR/review/round2_findings.json" --manuscript "$PROJECT_DIR/paper/main.tex" --json
```

These scripts provide deterministic structural/advisory lint. Semantic equivalence requires reading the protected proposition and evidence. Read the metric and denominator in context.

## Adversarial simulation: Maker is not Checker

For blind reading, [dispatch](../research-orchestrator/references/executor-dispatch.md) a fresh session on a manuscript-only snapshot. Use the [panel guide](./references/panel-pc-rebuttal.md) to adjudicate findings and prepare responses. To test what a reader can follow at one point, without the later text, run the [first-reading check](./references/first-reading-check.md) when asked.

## Stop and reopen rules

- Before a patch, state the defect and what will show it is resolved. After it, check that condition and the protected meaning.
- Recurrence of the same defect after two attempts is a warning to diagnose the upstream contract.
- Return Pass / No change immediately when identified defects are resolved.
- New RKA evidence, a corrected assumption, or a new concept distinction can reopen a settled target. Record the reason. A justified pivot is not instability.
- Submission readiness is the PI’s call, recorded as an RKA decision.
