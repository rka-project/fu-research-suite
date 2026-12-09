# DARPA: Heilmeier Gate and Coherence

Load this at every stage from G1 to G6 for a DARPA target: a program BAA, an office-wide BAA, a Young Faculty Award, or an abstract or white paper ahead of a full proposal.

**Verify first.** The governing Broad Agency Announcement (or YFA solicitation) defines the volumes, page limits, evaluation criteria and their order, the abstract process, and the data and security requirements. It overrides everything here and in [darpa.yaml](../../../resources/funders/darpa.yaml). Record each requirement in the G0 compliance matrix with its BAA page. Use the BAA's own evaluation factors and order; do not invent weights.

## 1. The Heilmeier gate

Answering all eight Heilmeier questions in order is a suite completeness convention. The specific BAA governs whether answers require labels, order, or a separate volume.

| # | Question | Gate condition |
|---|---|---|
| 1 | What are you trying to do? Articulate your objectives using absolutely no jargon. | A non-specialist can repeat it. No coined acronyms, no stacked modifiers. |
| 2 | How is it done today, and what are the limits of current practice? | Names the current approaches and the specific technical condition under which they fail. Credit prior work before stating its limit. |
| 3 | What is new in your approach, and why do you think it will be successful? | States the mechanism and the reason to believe it, tied to reviewed evidence (`\evref{clm_...}`). |
| 4 | Who cares? If you are successful, what difference will it make? | Names a concrete user, operator, or transition target. Any claimed partner is backed by evidence. |
| 5 | What are the risks? | Specific technical risks, their likelihood, and a mitigation or off-ramp for each. |
| 6 | How much will it cost? | Matches the cost volume. Unknown figures stay `[AMOUNT]`. |
| 7 | How long will it take? | Matches the schedule and milestone chart. |
| 8 | What are the mid-term and final "exams" to check for success? | Each exam has a baseline, measurement method, test conditions, and pass threshold. |

Question 1 example, in a LiDAR spoofing setting:

- Fails: "We will develop a cross-layer resilient perception architecture leveraging physics-informed learning."
- Passes: "We will make a vehicle's LiDAR reject obstacle reports that could not physically exist, so a laser aimed at the sensor cannot create a phantom obstacle or hide a real one."

Question 8 example:

- Fails: "We will demonstrate significant improvements in spoofing resilience."
- Passes: "Mid-term exam (Month [CLARIFY]): on the program's recorded drive set with injected spoofed points, the consistency check flags at least [threshold] of injected phantom obstacles with a false-flag rate at most [threshold] per [CLARIFY: unit of driving], measured against the unmodified perception stack as baseline."

Thresholds come from the PI or the BAA's program metrics. The agent never supplies them.

## 2. Coherence matrix

A DARPA proposal is a set of commitments that must agree with one another. Build one row per Task (or per Thrust if the BAA uses that level) and check that every column agrees.

| Task | Milestone | Metric | Timeline | Budget line | Deliverable | Data / DMP item |
|---|---|---|---|---|---|---|
| 1.1 Spoofing threat characterization | M1: attack catalog complete | Coverage of attack classes in the agreed catalog | Months 1 to 6 | Graduate student, lab equipment | Catalog report | Recorded attack traces, sharing terms |
| 1.2 Physical consistency check | M2: mid-term exam passed | Detection and false-flag rates (Section 3) | Months 4 to 15 | PI, two students, compute | Prototype software | Model weights, data rights assertion |
| 2.1 Adaptive red team | M3: red-team report | Attack success rate against the check | Months 12 to 24 | Red-team effort | Red-team report | Attack corpus handling plan |

Checks the G4 Checker runs:

1. **No orphans.** Every Task has a milestone, metric, timeline entry and budget support. Every budget line serves a Task (GA-09 is a budget item with no Task, or a Task with no budget).
2. **Same numbers everywhere.** Months, durations, and thresholds are identical across the technical volume, schedule chart, Heilmeier answers, and cost volume. Mismatches are H1 findings.
3. **Dependencies honest.** If Task 2.1 depends on Task 1.2, the schedule shows it, and the risk section says what happens if Task 1.2 slips.
4. **Deliverables match data rights.** Anything listed as a deliverable has matching data rights assertions and appears in the data management or data sharing section the BAA requires.
5. **Exams map to milestones.** Each Heilmeier exam corresponds to a milestone in the table, at the same month.

Keep a proposal coherence check without a mission in the local authoring record. Where it leads to a research decision, log that decision in Core and retain draft passages locally. For an existing review mission, use `record_execution_audit`, the mission ID and one `{dimension, status, note}` object per check. Use the complete calls in the [RKA playbook](../../research-orchestrator/references/rka-3.1-playbook.md).

## 3. Metric definitions

Write each metric so that a program manager could compute it without asking the team. Every metric definition includes:

- **Name and formula**, with numerator and denominator stated. "Detection rate = flagged injected obstacles / all injected obstacles in the test set."
- **Unit and comparator**, kept exactly through every edit (a lower bound stays a lower bound).
- **Test conditions**: dataset or testbed, sensor models, environment, attacker capability.
- **Baseline**: current practice measured under the same conditions.
- **Threshold**: the value that counts as passing, from the PI or the BAA.
- **Who measures**: the team, the program's test and evaluation contractor, or an independent red team.

Avoid metrics that can be met trivially (a detection rate with no false-flag bound) and metrics with no denominator ("detected 40 attacks").

## 4. Transition evidence

DARPA wants a credible path from research to use. Claims about transition must be backed by something checkable:

- **Strong**: a letter from a named organization describing what it will evaluate or adopt; an existing agreement; a prior transition by the team.
- **Moderate**: an identified program office or vendor with a documented need, without a commitment.
- **Weak**: "the results will be of interest to industry."

Write each claim at the strength of its evidence. Without a letter or agreement, describe the transition as an intended path, not a commitment. Open-source release and standards contributions count as transition mechanisms when they have a maintenance plan.

## 5. Controlled information, CUI, and export control

These are caveats, not legal advice. The PI and the university's sponsored-programs and export-control offices decide.

- **Fundamental research versus controlled work.** The BAA states whether the work is expected to be fundamental research. If it is not, publication restrictions, CUI handling and controlled-environment requirements may apply `[VERIFY]`.
- **CUI.** If the BAA or the government furnishes CUI, it must be handled in systems that meet the contractually required safeguards (often referenced through DFARS clauses and NIST SP 800-171) `[VERIFY]`.
- **Export control.** Technical data about certain sensing, autonomy, or cyber capabilities may fall under ITAR or EAR. Involving foreign nationals, including students, may need a license review. Flag this to the PI before drafting, not after.
- **Before reading partner material**, ask the PI once whether it contains CUI, export-controlled or proprietary material. If the answer is yes or uncertain, work from a PI-supplied unrestricted summary.
- **Markings.** Follow the BAA's marking instructions for proprietary information and data rights assertions. Do not add or remove markings without the PI.

## 6. Prose notes for DARPA

DARPA writing is shorter and more direct than NSF writing. Lead with the answer, use active voice with named actors, put numbers with their units and conditions, and state risks plainly. The sentence-level methods (calibrated verbs, protected qualifiers, H1 fidelity, no invented mechanism) are in [prose-craft-grants.md](./prose-craft-grants.md). The anti-patterns shared with NSF, including metrics without baselines and transition claims without evidence, are in [grant_antipatterns.yaml](../../../resources/pitfalls/grant_antipatterns.yaml).

Passing this gate drives revision; it does not clear submission. The PI signs off with `record_decision(decided_by="pi")`.
