---
name: research-orchestrator
description: Orchestrates RKA 3.1 research projects as the Coordinator, routing between research progress (portfolio triage, missions, Heavy Executor dispatch, Cross-Family Checker audits) and three-loop authoring convergence (Target Admission Gate, Approval Bundles, impact review on upstream change). Use when starting a research session, reviewing the RKA portfolio, dispatching or auditing an experiment, deciding whether a paper or proposal section is ready to draft, or reacting to changed RKA evidence.
---

# Research Orchestrator

For Writer-managed manuscripts the [revision handoff](../grounded-review-and-polish/references/writer-handoff.md) overrides standalone admission, approval bundles, style, drafting, direct polish and dispatch below. Use Writer's versioned decisions and read-only projections. Return proposed changes and impacts to Writer. Never create a parallel authoring record or switch to standalone permissions when a binding is stale or missing.

As Brain, direct the research question, coordinate authoring and inspect evidence. Before production, use the [PI choice card](./references/pi-choice.md) for an open consequential fork. For a settled request, deliver the requested artifact directly.

| Domain | Owns | Lives in |
|---|---|---|
| Research truth | Claims, scope versions, experiments, runs, observations, locators, decisions, audits | RKA Core |
| Authoring truth | Question, selected claims, Evidence Uses, Spine, Paragraph Contracts, Sentence Intents, Term Locks, style guidance | Writer for managed manuscripts, otherwise the [local Authoring IR](./references/authoring-ir-guide.md) |
| Document truth | The accepted LaTeX or Markdown bytes, including every human edit | The paper or proposal repository |

Route an existing manuscript plus new source material to [local revision](../grounded-review-and-polish/references/revise-existing-manuscript.md).

## Session start

Use the [RKA 3.1 playbook](./references/rka-3.1-playbook.md) for exact call shapes. Every project-scoped call needs an explicit `project_id`; there is no active-project state.

For named cross-agent work, send the project, journal handoff ID and target revision. The receiver retrieves the accepted claim and evidence, then links its return to that handoff. Use the [lightweight handoff](./references/rka-3.1-playbook.md#lightweight-handoff-between-agents) at changes of responsibility. For local review, start with the supplied materials.

1. Reuse the named file, section, project or question. Use `portfolio_overview` only when project selection is open.
2. `context`, `status`, and `checkpoints` (open) for that project.
3. `pending_maintenance` if the PI wants housekeeping; otherwise skip it.
4. Ask about a decision only when it changes the next action and the available evidence leaves it open.

## Route the request

Choose Realize for new prose, Advise / Polish for existing text, Explore for a labeled ideation memo, and Quick-EDA for small read-only inspections. Use the following tracks when the request needs formal research or authoring decisions.

**Track R.** Read the claim verification pack for the research question. Link formal experiments and missions to the decision. [Dispatch an executor](./references/executor-dispatch.md), inspect raw artifacts, and record progress for partial, blocked or failed work. Close the mission with `submit_report` only when ready. Record independent execution audits against their research targets.

**Track A.** Coordinate approved targets across [paper](../syssec-paper-guide/SKILL.md), [proposal](../grant-proposal-guide/SKILL.md) and [review](../grounded-review-and-polish/SKILL.md). **Coordinator** (active host) manages versions, RKA handoffs and routine edits; dispatch a **Heavy Executor** (Codex or Claude Code) for heavy coding, plotting scripts or full sections. For consequential gates, assign an isolated **Cross-Family Checker** outside the Maker's model family.

| Work item | Default execution route |
|---|---|
| Copyedit, label fix, tightening, Quick-EDA | Single-agent direct (no RKA ceremony) |
| Single-sentence evidenced update with clear locator | Coordinator with `preview_revision` + `verify_prose_fidelity --revision-plan` |
| Initial two-sample framing or wireframe choice | Coordinator shows two samples ([pi-choice.md](./references/pi-choice.md)) |
| Public CFP compliance table intake | Coordinator deterministic intake |
| **Gate 1 — Paper decisive claims/citations/numbers** | Isolated Cross-Family Checker + [review receipt](./references/review-receipts.md) |
| **Gate 2 — Proposal cold scientific & coherence audit** | Isolated Cross-Family Checker + receipt |
| **Gate 3 — Final rendered figure pixel audit** | Isolated Cross-Family Checker (`render_read`) + receipt |

Tracks cross often. When evidence is missing, offer the PI a narrower claim, an explicit limitation, or a scoped research task. Security-paper reviews may use existing observations and defensive measurements. Keep exploit development, vulnerability reproduction and offensive execution outside executor missions. Park only the target that depends on the missing evidence. Never close an evidence gap with wording.

## Target Admission Gate

A target is a section, a paragraph, or a single Sentence Intent. The agent writes manuscript or proposal prose for a target only after it passes this gate. Before initial admission, organize evidence, expose gaps and offer options. Existing-text review and local copyedits use Advise / Polish directly.

A target is admitted when all of the following hold for the exact versions it depends on:

1. **Scientific meaning by unit function.**
   - `empirical_result`: requires `claim.evidence_status` of `supported` or `partially_supported`, `scope.readiness == "ready"`, `scope.contract.review_status == "reviewed"`, current `scope.contract.revision`, and clean `claim_verification_pack` (plus `independent === true` when independent audit is required).
   - `proposed_work_or_hypothesis`: explicit hypothesis, falsifiable evaluation plan + metric, and grounded premise.
   - `definitional_or_discourse`: conceptual/discourse justification, including how a proposed method works, stated prospectively without predicting success.
2. **Reader path.** PI-approved Paragraph Contract, ordered Sentence Intents, and settled Spine slot.
3. **Expression lock.** Term Locks for load-bearing concepts (threat, mechanism, property, metric, coined term) and chosen style profile.
4. **Authorization.** Bind acceptance to the bundle revision; draft directly when PI already named target + intent, re-asking only if target, meaning or evidence changes.

On failure, report the blocker and smallest fix (`set_claim_scope`, mission, term lock, or park target) while unrelated targets advance. Realize admitted targets via domain prose-craft guides and [claim_ladder.yaml](../../resources/claim_ladder.yaml).

## Approval Bundles

At open consequential choices, present [two comparable samples](./references/pi-choice.md) (openings, outlines, or wireframes) with benefits, costs and a recommendation, then wait for PI selection. Record target, revision, chosen intent and open choices in one bundle.

## Impact review on upstream change

When RKA changes after prose exists (a new observation, a scope revision, a retraction, a supersession), or the PI edits the document directly:

1. Run `staleness_impact` on the changed entity and `changes_since` from the last recorded cursor.
2. Map affected RKA ids to IR records and then to document spans.
3. For each affected target, propose one disposition: revalidate unchanged, revise the IR record, regenerate the admitted intent, remap the anchor, or retire it.
4. Present the list to the PI. Regenerate nothing until the PI selects a disposition.

Accepted text is never rewritten silently, and a human edit is preserved byte for byte. A justified scientific pivot that invalidates many targets is not a failure; record the reason.

## Maker is not Checker

For high-leverage gate reviews, send a stripped packet (without maker/coordinator verdicts) to a fresh **Cross-Family Checker** and log the route, checks, conclusion and open disagreements in a [local review receipt](./references/review-receipts.md). Inspect primary sources, recompute metrics, or open final renders before reconciling conflicts; Core's tool flag alone is insufficient. Keep unavailable checks pending while unaffected targets proceed.

## DRIVE is not ACQUIT

Reports, audits, lint and simulated reviews inform revision. The PI decides submission readiness. Record the decision with `record_decision`; shorthand calls throughout this guide refer to the playbook.

## When to load each reference

| Situation | Load |
|---|---|
| Any RKA read or write, warning codes, audit fields | [rka-3.1-playbook.md](./references/rka-3.1-playbook.md) |
| Dispatching Claude Code or Codex, resuming a session, fresh-context audit | [executor-dispatch.md](./references/executor-dispatch.md) |
| Building or checking IR records, admission, bundles, impact review | [authoring-ir-guide.md](./references/authoring-ir-guide.md) |
| Typed review findings and semantic change reports | [finding_schema.json](../../resources/finding_schema.json), [change_report_7axis.json](../../resources/change_report_7axis.json) |

Load only what the current step needs.
