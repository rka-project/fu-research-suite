---
name: syssec-paper-guide
description: Guides three-loop semantic convergence and post-admission prose realization for systems and security papers (IEEE S&P, USENIX Security, CCS, NDSS, and security papers at ICLR or NeurIPS) across attack, defense, measurement, system, SoK, and ML-for-security types. Use when planning, structuring, drafting, or revising a security paper, its threat model, evaluation, ethics and open-science appendices, or its Figure 1.
---

# Systems and Security Paper Guide

For Writer-managed papers, the [revision handoff](../grounded-review-and-polish/references/writer-handoff.md) overrides standalone drafting, polish, style and dispatch below.

For an existing draft, start Advise / Polish immediately. Preserve claims, numbers and qualifiers in proposed edits. Explore an early idea in an internal memo. For a new section, the **Coordinator** freezes the target, RKA evidence and manuscript revision; the Coordinator or a **Heavy Executor (Maker)** drafts admitted prose, and a **Cross-Family Checker** verifies Gate 1 claims/citations/numbers and Gate 3 rendered figures. The [paper and rebuttal handoff](../grounded-review-and-polish/references/paper-rebuttal-exchange.md) specifies each role's packet.

The gate is semantic admission. If the PI has approved the mechanics and wording target of a planned method, draft that description directly in prospective language. Use the approved mechanics as its support. Results or predicted effectiveness require their own evidence or hypothesis and test. A section or paragraph is admitted when three things are confirmed by the PI.

1. **Scientific Meaning (Loop A).** The paper question, evidentiary support and scope for empirical claims, grounded premises and tests for hypotheses, and discourse rationale for definitions, transitions and limitations.
2. **Reader Path (Loop B).** The narrative spine, the Figure 1 role, the section and paragraph outline, and a Paragraph Contract with Sentence Intents for every paragraph in the unit.
3. **Expression Lock (Loop C).** Term Locks for load-bearing concepts, plus the author style profile.

Reuse a versioned approval for the named target. When evidence is thin, narrow the statement to the approved `claim_scope`, park that assertion or raise the missing measurement. Continue unrelated drafting.

When materials update an existing draft, [revise the current manuscript](../grounded-review-and-polish/references/revise-existing-manuscript.md). Preserve coauthor edits and preview the smallest source-backed repair.

## Paper types

Decide the type at T0, because it changes the section skeleton and the evaluation order.

| Type | Evaluation order | Extra sections |
|---|---|---|
| Attack | Feasibility, success rate against distance or budget, real devices, countermeasures | Responsible disclosure |
| Defense | Effectiveness including adaptive attacks, overhead, robustness and ablation, deployment | Why the attacker cannot route around each design choice |
| Measurement | Data collection and validity, findings, ethics | Methodology and Ethics replaces Threat Model |
| System | End-to-end benefit, overhead, scalability, ablation | Security argument for the new TCB |
| SoK | Taxonomy validity, coverage, lessons the field can test | Inclusion criteria for surveyed work |
| ML-for-security | Arp'22 P1 to P10 checked one by one, then the defense or attack order above | Dataset provenance and drift |

A paper can carry two types, such as an attack with a proposed countermeasure. Record the primary type in the T0 decision and treat the secondary as a section, not a second skeleton.

## Stages T0 to T5

Inline calls are shorthand. Call recipes for every operation below live in the [RKA 3.1 playbook](../../skills/research-orchestrator/references/rka-3.1-playbook.md). Do not restate them here.

**T0. Type and venue.** Read the venue file under `../../resources/venues/` for the target ([S&P](../../resources/venues/sp.yaml), [USENIX Security](../../resources/venues/usenix.yaml), [CCS](../../resources/venues/ccs.yaml), [NDSS](../../resources/venues/ndss.yaml), [ICLR](../../resources/venues/iclr.yaml), [NeurIPS](../../resources/venues/neurips.yaml)). Each starts with a `cfp_override_rule`, so check the live CFP for page limits, appendix rules, anonymity, and AI-use disclosure before planning. Pull `context`, `research_map`, and `claim_verification_pack` for the candidate claims. Record the type and venue with `record_decision`.

**T1. Threat model gate.** Run TM-1 to TM-8 from [threat-model-eval.md](./references/threat-model-eval.md) for applicable adversarial claims before designing experiments; use sampling validity for measurement and inclusion criteria for SoK. Write each threat-model item into `set_claim_scope` conditions with kind `threat_model`, `assumption`, `environment`, or `platform`, so every later claim inherits one adversary. A TM-7 failure (evaluated adversary weaker than the stated one) is CRITICAL and blocks T2.

**T2. Evaluate the support for each claim.** Use the applicable AA-1 to AA-6, Arp and van der Kouwe checks on the supplied study design and existing observations. Verify a named claim by recounting frozen observations under the agreed metric. This is part of the review. Use Quick-EDA for open exploratory questions. Plan authorized new defensive measurements in `create_experiment` with baselines and criteria. A formal research target can carry `record_execution_audit`. When evidence about an adversary is missing, describe the gap to the PI or narrow the claim. This writing workflow never assigns exploit development or attack reproduction to an executor.

**T3. Convergence and drafting.** Bring unresolved choices about meaning, reader path and terms to the PI in a single bundle. Choose the Figure 1 role with [fig1-roles-security.md](./references/fig1-roles-security.md). Once a unit is admitted, realize it with [prose-craft-syssec.md](./references/prose-craft-syssec.md), using verbs allowed by the claim's level in [claim_ladder.yaml](../../resources/claim_ladder.yaml). Run the [post-draft source check](../research-orchestrator/references/authoring-ir-guide.md#write-from-the-handoff) before returning the clean paragraph. For a costly open direction, show [two comparable samples](../research-orchestrator/references/pi-choice.md) before drafting or rendering. Use a sentence pair for prose or labeled wireframes for layout. Long drafting can go to an executor through `create_mission`; the orchestrator checks the result against the contracts.

**T4. Appendices and artifacts.** Draft Ethics Considerations and Open Science material with [ethics-openscience.md](./references/ethics-openscience.md). Draft the required AI-use disclosure for the portal or manuscript and check it against actual use. Bind an experimental locator to its observation_id (obs_...). Cite nonexperimental sources directly.

**T5. Grounded review.** Before seeing the writer’s support verdict, the citation checker locates the primary source and returns the passage, population and conditions. A numeric checker first recomputes from frozen data and the stated metric. Attach a [review receipt](../research-orchestrator/references/review-receipts.md) for requested external verification. Hand the draft to [grounded-review-and-polish](../../skills/grounded-review-and-polish/SKILL.md) for E1 to E7, H1, and H2 review, PC persona simulation, and the deterministic prose-fidelity checks. Re-pull `claim_verification_pack` to confirm no claim outgrew its scope. Findings route to the smallest responsible layer, and `Pass / No change` is a valid outcome. Checks drive revisions; they do not acquit. Submission sign-off is `record_decision` with `decided_by="pi"`.

## When to load each reference

| Situation | Load |
|---|---|
| Writing or reviewing the threat model, designing experiments, auditing results | [threat-model-eval.md](./references/threat-model-eval.md) with [arp22_ml_sec.yaml](../../resources/pitfalls/arp22_ml_sec.yaml) or [kouwe19_bench.yaml](../../resources/pitfalls/kouwe19_bench.yaml) |
| Drafting any admitted unit, or rewriting after review | [prose-craft-syssec.md](./references/prose-craft-syssec.md) |
| Human subjects, real devices, vulnerability disclosure, artifact plans | [ethics-openscience.md](./references/ethics-openscience.md) |
| Choosing Figure 1’s argument and exemplars | [fig1-roles-security.md](./references/fig1-roles-security.md) |
| Producing a quantitative plot, adapting an Atlas layout, checking the final render or checking whole pages of a compiled draft | [figure-production.md](./references/figure-production.md) |

Load one or two at a time. A defense paper at T1 and T2 needs only the threat-model reference and one pitfalls file.

## Figure 1 exemplar search

[fig1_search.py](./scripts/fig1_search.py) searches 324 ML-venue AI-security and general layout exemplars from ICLR/ICML/NeurIPS 2026. It makes no network calls. Security-flagged records rank first unless `--all` is passed. `--gallery` adds 3,449 gallery records without layout descriptions; see the reference.

```bash
SUITE_DIR="${HOME}/.gemini/config/plugins/fu-research-suite"
PROJECT_DIR="/absolute/path/to/manuscript-project"
python3 "$SUITE_DIR/skills/syssec-paper-guide/scripts/fig1_search.py" --list-roles
python3 "$SUITE_DIR/skills/syssec-paper-guide/scripts/fig1_search.py" --query "prompt injection" --top 5
python3 "$SUITE_DIR/skills/syssec-paper-guide/scripts/fig1_search.py" --tags jailbreak,threat-model --json
python3 "$SUITE_DIR/skills/syssec-paper-guide/scripts/fig1_search.py" --corpus "$PROJECT_DIR/sp-usenix.jsonl" --query "firmware" --json
```

Use the results to study layout and claim placement, never to copy a figure. The reference explains how to turn a result into a figure brief.

## Upstream changes

If an RKA claim, scope, or observation changes after prose exists, run `staleness_impact` on the changed entity and list the affected paragraphs for the PI. Never silently rewrite accepted text, and keep every human edit as written.

Common review failures for each venue are in the venue files and in the pitfalls under `../../resources/pitfalls/`.
