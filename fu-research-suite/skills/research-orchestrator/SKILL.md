---
name: research-orchestrator
description: Orchestrates RKA 3.1 research projects as the Brain, routing between research progress (portfolio triage, missions, Codex or Claude Code executor dispatch, Maker-Checker audits) and three-loop authoring convergence (Target Admission Gate, Approval Bundles, impact review on upstream change). Use when starting a research session, reviewing the RKA portfolio, dispatching or auditing an experiment, deciding whether a paper or proposal section is ready to draft, or reacting to changed RKA evidence.
---

# Research Orchestrator

As Brain, direct the research question, coordinate authoring and inspect evidence. Before production, use the [PI choice card](./references/pi-choice.md) for an open consequential fork. For a settled request, deliver the requested artifact directly.

| Domain | Owns | Lives in |
|---|---|---|
| Research truth | Claims, scope versions, experiments, runs, observations, locators, decisions, audits | RKA Core |
| Authoring truth | Question, selected claims, Evidence Uses, Spine, Paragraph Contracts, Sentence Intents, Term Locks, style profile | Local Authoring IR, see [authoring-ir-guide.md](./references/authoring-ir-guide.md) |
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

**Track A.** Coordinate approved targets in the [paper](../syssec-paper-guide/SKILL.md), [proposal](../grant-proposal-guide/SKILL.md) and [review](../grounded-review-and-polish/SKILL.md) workflows. Codex normally freezes the evidence and revisions; Claude Code drafts admitted prose. For a result figure, Codex plots and Claude independently recomputes and reads the export. Reassign review based on who produced the actual artifact.

Tracks cross often. When evidence is missing, offer the PI a narrower claim, an explicit limitation, or a scoped research task. Security-paper reviews may use existing observations and defensive measurements. Keep exploit development, vulnerability reproduction and offensive execution outside executor missions. Park only the target that depends on the missing evidence. Never close an evidence gap with wording.

## Target Admission Gate

A target is a section, a paragraph, or a single Sentence Intent. The agent writes manuscript or proposal prose for a target only after it passes this gate. Before initial admission, organize evidence, expose gaps and offer options. Existing-text review and local copyedits use Advise / Polish directly.

A target is admitted when all of the following hold for the exact versions it depends on:

1. **Scientific meaning by unit function.**
   - `empirical_result` requires `claim.evidence_status` of `supported` or `partially_supported` for the specific proposition, `scope.readiness == "ready"`, `scope.contract.review_status == "reviewed"` and the current `scope.contract.revision`. Inspect `claim_verification_pack` for missing/truncated claims and unwaived blocking warnings. When independent verification is required, check `independent === true` directly.
   - `proposed_work_or_hypothesis` requires an explicit question or hypothesis, a falsifiable evaluation plan with a success metric, and a grounded literature or preliminary premise.
   - `definitional_or_discourse` requires a conceptual or discourse justification. This includes a description of how an approved, proposed method will operate. State it prospectively without adding a result or predicting success. Attach the evaluation plan to the hypothesis it tests.
2. **Reader path.** The target has a PI-approved Paragraph Contract and ordered Sentence Intents, and its place in the Spine is settled.
3. **Expression lock.** Each load-bearing concept (threat, mechanism, security/system property, primary metric or coined construct) has a Term Lock. The applicable style profile is chosen, even if it is explicitly empty.
4. **Authorization.** Bind acceptance to the displayed bundle revision. When the PI identifies an already approved versioned target and supplies the exact intent in the current request, use that approval and draft directly. Ask again only when the target, meaning or underlying evidence has changed.

If any condition fails, report the blocker and the smallest action that clears it: narrow the scope with `set_claim_scope`, dispatch a mission, settle a term, or park the target. Unrelated targets keep moving.

Once a target is admitted, the agent realizes it in full, high-craft prose using the domain prose-craft playbook, with verbs bounded by [claim_ladder.yaml](../../resources/claim_ladder.yaml). Paragraph and section batching extends single-sentence turns: map each drafted sentence to its approved Sentence Intent. Where a real choice of emphasis exists, offer two candidates that carry the same meaning.

## Approval Bundles

At a consequential open choice, show [two comparable samples](./references/pi-choice.md): two opening sentences, two proposal outlines, or two labeled wireframes. State each benefit and cost, recommend one for this reader, then wait before committing either route to production or external review. A short PI selection settles that dimension. Reuse established constraints. Record the exact target, revision, selected intent and remaining choices in one approval bundle.

## Impact review on upstream change

When RKA changes after prose exists (a new observation, a scope revision, a retraction, a supersession), or the PI edits the document directly:

1. Run `staleness_impact` on the changed entity and `changes_since` from the last recorded cursor.
2. Map affected RKA ids to IR records and then to document spans.
3. For each affected target, propose one disposition: revalidate unchanged, revise the IR record, regenerate the admitted intent, remap the anchor, or retire it.
4. Present the list to the PI. Regenerate nothing until the PI selects a disposition.

Accepted text is never rewritten silently, and a human edit is preserved byte for byte. A justified scientific pivot that invalidates many targets is not a failure; record the reason.

## Maker is not Checker

For an external check, prepare a role-specific snapshot and save the maker’s judgment separately. Use a fresh reviewer with only the evidence needed for its question. Record the actual route, checks performed, conclusion and remaining disagreements in a [local review receipt](./references/review-receipts.md). Look up the exact scope or primary source, recompute the statistic, or read the final render before reconciling competing findings. The Core tool-identity flag alone cannot establish these actions. When a reviewer is unavailable, proceed with the unaffected work and keep its finding pending.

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
