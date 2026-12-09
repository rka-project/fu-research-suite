---
name: grant-proposal-guide
description: Guides NSF (CISE, SaTC, CAREER) and DARPA proposal work from solicitation intake through PI-decided Thrust architecture, RKA-grounded preliminary results, admitted prose drafting, coherence checks, red-team panel simulation and compliance lint. Use when starting, structuring, drafting, or reviewing a grant proposal, a Project Summary, a CAREER education plan, Broader Impacts, or a DARPA Heilmeier response.
---

# Grant Proposal Guide

Codex freezes evidence, solicitation and submission files. When framing is open, show [two small argument outlines](../research-orchestrator/references/pi-choice.md) with comparable benefits, costs and a recommendation. Claude Code writes the approved Summary or thrust. Advise / Polish starts immediately on existing text. The [proposal handoff](./references/proposal-exchange.md) defines the two readers’ inputs, the cross-document checks and the PI decisions.

When materials update an existing draft, [revise the current manuscript](../grounded-review-and-polish/references/revise-existing-manuscript.md). Preserve coauthor edits. Preview local repairs.

## Rule zero: the program call always wins

The current solicitation, its official updates, applicable PAPPG supplements or the governing BAA are the authorities on page limits, required sections, review criteria, eligibility, and deadlines. The funder profiles in this plugin are fallbacks that say where to look, not what is true this cycle. Each one opens with a `cfp_override_rule` for that reason.

- NSF policy baseline: [nsf_pappg.yaml](../../resources/funders/nsf_pappg.yaml)
- SaTC: [nsf_satc.yaml](../../resources/funders/nsf_satc.yaml)
- CAREER: [nsf_career.yaml](../../resources/funders/nsf_career.yaml)
- DARPA: [darpa.yaml](../../resources/funders/darpa.yaml)
- Failure patterns shared by the panel step and the lint step: [grant_antipatterns.yaml](../../resources/pitfalls/grant_antipatterns.yaml)

When a profile and the live call disagree, follow the call, cite its page number in the compliance matrix, and tell the PI which profile field is stale.

## Workflow G0 to G6

Inline operations are shorthand. Exact call shapes for every RKA operation below live in the [RKA 3.1 playbook](../../skills/research-orchestrator/references/rka-3.1-playbook.md). Executor dispatch (Codex as Checker, Claude Code as Maker) follows [executor-dispatch.md](../../skills/research-orchestrator/references/executor-dispatch.md).

**G0. Call ingest and compliance matrix.** Register the public solicitation with `register_source`. Freeze the governing call and updates. The local matrix records each requirement and review criterion, clause/page, applicability, owning document or portal field, revision, location and observed gap. Keep nonpublic writing and working matrices in local Authoring IR.

**G1. Fit and mechanism choice.** Read the live solicitation first. Compare plausible mechanisms (SaTC 2.0 RES or SEED, CAREER, DARPA YFA or a specific BAA) on scientific fit, eligibility, size, timing, and the PI's portfolio. Present the options with tradeoffs. The PI decides. Record it with `record_decision(kind="decision", decided_by="pi", phase=..., related_journal=[<journal id for the public call or PI direction>])`.

For SaTC 2.0 (NSF 25-515), RES allows $1.2M over four years and SEED $300K over two years with a ten-page description. EDU is paused. Check the title prefix, 1–6 keywords, annual cap, optional TTE and budget-triggered collaboration/BPC plans in the profile.

**G2. Thrust architecture and Claims–Aims–Evidence matrix.** This is the main stop point. Draft a gap statement and two or three Thrusts. Each Thrust row carries: research question, the question or bounded hypothesis it will test, a grounded literature premise or available preliminary evidence with its RKA ids (`clm_`, `obs_`, `run_`), a risk level, and a fallback that keeps the other Thrusts alive. For CAREER, build the research-education integration matrix here as well. The PI confirms the architecture with `record_decision`, which becomes the `motivated_by_decision` for every section mission.

**Admission gate.** If the PI has approved the mechanics and wording target of a planned method, draft that description directly in prospective language. Use the approved mechanics as its support. Results or predicted effectiveness require their own evidence or hypothesis and test. Realize admits proposed Thrusts through an explicit hypothesis, grounded premise and falsifiable evaluation with a success metric. Pre-experiment Explore memos label plans separately from observed results. New section prose waits until its Question, claims, selected evidence, Spine, Paragraph Contracts, Sentence Intents, and Term Locks are admitted by the PI. The structures are defined in [authoring-ir-guide.md](../../skills/research-orchestrator/references/authoring-ir-guide.md). If evidence is missing, the remedy is a `create_mission` for new work, a narrower `set_claim_scope`, or dropping the branch. Rhetoric never fills an evidence gap.

**G3. Agent drafting.** Once admitted, the agent writes full, high-craft prose section by section, following [prose-craft-grants.md](./references/prose-craft-grants.md). Check the [actual wording against its evidence](../research-orchestrator/references/authoring-ir-guide.md#write-from-the-handoff) before delivering the paragraph. Use Thrusts and Tasks when they serve the research plan. Follow the solicitation’s required headings. Unknown PI facts become `[CLARIFY: ...]`, unknown amounts become `[AMOUNT]`, unconfirmed policy facts become `[VERIFY]`. Large sections can go to Claude Code through `create_mission`. Human edits to accepted text are preserved. An upstream RKA change triggers an impact review of the affected paragraphs, never a silent rewrite.

**G4. Coherence and provenance.** Codex reconciles aims, methods, resources, milestones, timeline, budget, Broader Impacts and data management on the same version. Cite both sides of a conflict. A reviewed RKA observation supports each empirical preliminary claim within scope. Keep ordinary proposal review records local. For a formal review mission record its audit with `record_execution_audit` as in the RKA playbook.

**G5. Scientific reading.** A fresh Claude reader sees the proposed submission and public call. It returns its reading of the innovation and an anchored scientific doubt. Use documented author and reader identities: label a known match same-family, a known distinct pair cross-family, and an unknown author or reader family unknown. For independent cross-model verification of a consequential claim, give a fresh Codex checker the sentence and source before sharing prior judgments. Use [grounded-review-and-polish](../grounded-review-and-polish/SKILL.md) for anchored findings and the [review receipt](../research-orchestrator/references/review-receipts.md) for the actual check. Keep PDF compliance separate.

**G6. Compliance lint.** Check page counts, the three Project Summary headings, the separate "Broader Impacts" heading in the Project Description, whether Results from Prior NSF Support applies, all eight Heilmeier answers for DARPA, and zero remaining `[CLARIFY]`, `[AMOUNT]`, `[VERIFY]`, or `\evref{}` placeholders. Use `scan --funder nsf_satc --document-type project_summary` on the NSF Summary and `--document-type project_description` on the Description, substituting the applicable NSF profile. Check the actual submission fields and rendered pages separately. Then run the grounded expression review (E1 to E7, H1, H2) from the review skill.

## Preliminary results come only from reviewed RKA evidence

Before any sentence of the form "our preliminary results show" enters a draft:

1. Call `claim_verification_pack` with the candidate `claim_ids` or `research_question_ids`.
2. Accept a claim only when `claim.evidence_status` supports this proposition, `scope.readiness` is ready and `scope.contract.review_status` is reviewed. Verify the revision, completeness, warnings and required audit independence as in the typed gate.
3. Write the claim with an `\evref{clm_...}` marker that G4 resolves and G6 strips.
4. Match the verb to the evidence level in [claim_ladder.yaml](../../resources/claim_ladder.yaml). A single-setting result "suggests" or "shows in [setting]". "Demonstrates" needs multi-setting verification.

Preview a correction from an unsupported achievement to the already approved prospective method. Seek PI direction only to change meaning, add a study or make a new commitment. An unresolved `\evref` at G4 is a critical finding.

## DRIVE is not ACQUIT

Panel simulations, Checker audits, and lint drive revisions. None of them clears a proposal for submission. Submission sign-off is a PI act recorded with `record_decision(decided_by="pi")`. Bring changes in scientific direction, schedule, budget, personnel or partner commitments to the PI.

## When to load each reference

- [prose-craft-grants.md](./references/prose-craft-grants.md): at G3 and whenever revising admitted text. Covers first-three-pages framing, Project Summary, Thrust internals, non-domino structure, calibrated feasibility verbs, Broader Impacts mechanisms, CAREER loop prose, Heilmeier prose, and Prior Support.
- [nsf-satc-career.md](./references/nsf-satc-career.md): at G1 and G2 for any NSF target, and at G5 to configure NSF personas. Covers merit review, SaTC specifics, the CAREER integration matrix, and the BI logic model.
- [darpa-coherence.md](./references/darpa-coherence.md): at G1 through G6 for any DARPA target. Covers the Heilmeier gate, the coherence matrix, metric definitions, transition evidence, and controlled information handling.

Load only the references the current stage needs. A CAREER drafting session typically needs this file, prose-craft-grants.md, and nsf-satc-career.md.
