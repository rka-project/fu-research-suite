# PC and Panel Simulation, Kill Arguments, Adjudication, and Rebuttal

This reference describes how the [grounded review skill](../SKILL.md) simulates the people who will judge a paper or proposal, how it turns their objections into typed findings, and how it answers real reviews. Term discipline used throughout is in [term-and-style.md](./term-and-style.md).

Three rules govern everything below.

1. **Maker is not Checker.** The session that drafted the text never reviews it. Every simulated reviewer runs in fresh context.
2. **Fencing.** A simulated reviewer sees what a real reviewer would see: the manuscript, the public venue or funder rules, and its persona card. It does not see the Authoring IR, RKA records, the revision history, earlier findings, or other reviewers' output.
3. **DRIVE != ACQUIT.** Simulation drives revision. A quiet panel means only that these personas found nothing more. Submission and rebuttal sign-off belong to the PI, recorded with `record_decision(decided_by="pi")`.

## 1. Running a simulation

**Inputs for each persona:** the compiled manuscript or its source, the venue file (for example [usenix.yaml](../../../resources/venues/usenix.yaml)) or funder file (for example [nsf_satc.yaml](../../../resources/funders/nsf_satc.yaml)) for review form fields and decision categories, the persona card from this file, and the [finding schema](../../../resources/finding_schema.json). Each venue and funder file opens with a `cfp_override_rule`. If the live CFP or solicitation lists different review criteria, use the live text.

**Dispatch:** run each persona as a separate read-only executor session, for example `codex exec --sandbox read-only` or a separate `claude -p` call. Exact flags, output schemas, and the `--` separator rule are in [executor-dispatch.md](../../../skills/research-orchestrator/references/executor-dispatch.md). Export a manuscript-only snapshot. Exclude authoring-ir/, RKA notes and prior persona reviews, and isolate the host filesystem as described in the dispatch guide. Group personas under a review mission only when a durable audit is needed.

**Sampling.** Choose the relevant reader perspectives for the requested review. A fresh reader can test what the draft communicates. Use observed author and reviewer provenance to label their relationship. When either family is unknown, record unknown. A shared known family provides same-family feedback, and distinct known families establish cross-family participation. A participant’s tool, persona or intended role cannot identify an undocumented author. Multiple personas can share the same blind spot. Report the distribution and reasons when several readers rate the draft.

**Output per persona:**

- the venue's or funder's review form, filled in the persona's voice;
- a findings array that conforms to the schema, with `persona` set;
- one sentence answering "what would change my mind".

**Gate before use:** run [validate_findings.py](../../../skills/grounded-review-and-polish/scripts/validate_findings.py) with `--manuscript`. A finding whose `exact_quote` is not in the text is returned to the PI in the quarantined bucket: “quote not verbatim—may be paraphrased; verify manually”.

```bash
SUITE_DIR="${HOME}/.gemini/config/plugins/fu-research-suite"
PROJECT_DIR="/absolute/path/to/manuscript-project"
python3 "$SUITE_DIR/skills/grounded-review-and-polish/scripts/validate_findings.py" "$PROJECT_DIR/sim/round1_usenix_skeptic.json" --manuscript "$PROJECT_DIR/paper/main.tex" --json
```

## 2. Program committee personas (papers)

The same pool serves IEEE S&P, USENIX Security, ACM CCS, and NDSS. The form fields are those in the venue file. HotCRP forms at these venues typically ask for a summary, strengths, weaknesses, questions for authors, and ethics concerns.

| Persona | Stance | Reads first | Typical categories |
|---|---|---|---|
| Domain expert (IoT/CPS) | Is the attack or defense real on real devices? | Threat model, device list, closest prior work | TM-n, `VENUE` |
| Adaptive skeptic | Can an attacker who knows the defense route around it? | Design rationale, adaptive-attack section | AA-n, TM-7 |
| ML-for-security methods reviewer | Do the numbers mean what they claim? | Dataset, split, baselines, metrics | ARP-P1 to ARP-P10 from [arp22_ml_sec.yaml](../../../resources/pitfalls/arp22_ml_sec.yaml) |
| Systems benchmarking reviewer | Is the overhead honest? | Overhead tables, benchmark choice, baseline configuration | KOUWE-B3 (bad arithmetic), KOUWE-F4 (ratios of overheads without individual overheads); other IDs from [kouwe19_bench.yaml](../../../resources/pitfalls/kouwe19_bench.yaml) |
| Measurement and ethics reviewer | Was the study done responsibly and reported so it can be checked? | Ethics, disclosure, data handling, artifacts | `VENUE`, `OTHER` |
| Reviewer 2 | What is the single best reason to reject? | Abstract, contributions, evaluation | writes the kill memo (Section 5) |

TM-n and AA-n refer to the threat-model items and adaptive-attacker gate in the paper guide's [threat-model-eval.md](../../../skills/syssec-paper-guide/references/threat-model-eval.md). TM-7, an evaluated adversary weaker than the stated one, is CRITICAL by default.

**ICLR and NeurIPS.** Use the same pool, plus an ML generalist who asks whether the security framing is needed for the contribution and whether the result would hold on a standard benchmark. Read [iclr.yaml](../../../resources/venues/iclr.yaml) or [neurips.yaml](../../../resources/venues/neurips.yaml) for the current form and for required statements, such as the NeurIPS checklist. At these venues, reviewers often probe the threat model of adversarial-ML claims more than device realism: what the attacker knows, what perturbation budget applies, and whether the evaluation includes an adaptive attack.

## 3. NSF panel personas

An NSF panel reads many proposals in a short time. The simulation reproduces the roles, not the politics.

| Persona | Role on the panel | Primary check |
|---|---|---|
| Primary reviewer (IoT/CPS security expert) | Leads the discussion | Is the threat model realistic, is the work more than incremental, does the preliminary evidence support feasibility? |
| Secondary reviewer (adjacent CISE area, such as systems or ML) | Tests accessibility | After the first two pages, can they restate the goal, the gap, and how the Thrusts fit together? |
| Education and Broader Impacts reviewer | Simulated CAREER perspective | Does each education activity use a named research product, and is there an evaluation plan with instruments and targets? |
| Scribe | Writes the panel summary | Records only concerns raised by reviewers, with each concern tied to one of the review criteria |
| Program officer | Does not rate; advises | Fit to the solicitation and portfolio, budget against scope, compliance with required sections |

Each rating reviewer rates both Intellectual Merit and Broader Impacts against the review elements in [nsf_pappg.yaml](../../../resources/funders/nsf_pappg.yaml), producing a matrix of elements by criterion. Each cell holds the evidence location, the weakness, and a suggested repair. Ratings use the scale the solicitation specifies; the common NSF scale is Excellent, Very Good, Good, Fair, Poor. Panel recommendation categories vary by program, so take them from the live call. CAREER-specific checks are in [nsf_career.yaml](../../../resources/funders/nsf_career.yaml) and the grant guide's [nsf-satc-career.md](../../../skills/grant-proposal-guide/references/nsf-satc-career.md). Proposal failure patterns use the GA-01 to GA-14 ids from [grant_antipatterns.yaml](../../../resources/pitfalls/grant_antipatterns.yaml).

The secondary reviewer's check can also run as a [first-reading check](./first-reading-check.md) with `--after-words`. That reader receives only the first two pages, which enforces the boundary the persona describes.

The scribe is a separate session. It reads the individual reviews, not the proposal history. It must not add concerns of its own, so the summary stays traceable to individual findings.

## 4. DARPA program manager persona

The DARPA PM reads for program fit and evaluates in the order of the evaluation factors listed in the BAA, without inventing weights. Configuration is in [darpa.yaml](../../../resources/funders/darpa.yaml) and the grant guide's [darpa-coherence.md](../../../skills/grant-proposal-guide/references/darpa-coherence.md).

- Scores each of the eight Heilmeier questions as answered, partly answered, or missing. Question 1 must be answerable without jargon.
- Every metric needs a baseline, a test condition, and a go/no-go threshold. "Improve detection" fails. "Detect firmware modification on the test PLC fleet within one scan cycle at the phase-1 gate, against a baseline of none" is checkable. That sentence is an invented illustration, not a program requirement.
- Transition claims need evidence such as a letter or a named partner. A transition story without evidence is a finding.
- Controlled or proprietary material is never sent to an external model service. If the proposal contains such material, run the PM persona only on a host the PI has approved for it, or not at all.

## 5. The kill-argument memo

The kill memo isolates the strongest rejection case so it cannot hide among minor comments.

**Thread 1, attacker.** A fresh session acting as Reviewer 2 writes the single strongest reason to reject, in about 200 words. It must quote the spans it attacks exactly and say what evidence would defeat its argument.

**Thread 2, defender.** A second fresh session receives the manuscript and the memo, but not the attacker's reasoning trace. It answers point by point. It may cite only the manuscript: section numbers, table and figure numbers, and numbers as written. It may concede. It may not promise experiments or invent results.

**Adjudication of the pair** sorts the memo's core into one of three outcomes:

- *Unsupported as written:* compare the sentence to the approved intent. Preview a local correction when an established scope or prospective method resolves it. Bring broader claims, changed scope and proposed new experiments to the PI.
- *Answered by the text but hard to find:* the defender found the answer in Section 6, but a reviewer reading at speed would not. Route to `discourse`: move or surface the answer.
- *Misreading caused by wording:* route to `expression` or `terminology`.

## 6. Adjudicating findings

Apply the same procedure to simulated findings and to real reviews.

1. **Anchor.** Confirm each `exact_quote` with `validate_findings.py --manuscript`. For a real review that complains about an absence ("no adaptive attack"), anchor to the sentence whose claim the absence undermines.
2. **Merge duplicates.** Several personas raising one concern is one finding with several `persona` sources. Agreement among models is not confirmation. Three sessions repeating the same misreading are still wrong.
3. **Check against evidence.** Pull `claim_verification_pack` for the claims involved and `experiment_observations` for the numbers. For a false-positive rate, independently count false positives and all actual negatives in the stated test population. For deployment precision, also check the positive-class base rate and sensitivity. For a reported overhead, inspect its baseline and recompute the ratio.
4. **Classify.** CONFIRMED (the defect is real at this span), REFUTED (the text or evidence answers it; record why), or DOWNGRADED (real but less severe than claimed).
5. **Dispose.** Set `disposition` to `fix`, `no_change`, `defer`, or `reopen_upstream`, and set `responsible_layer` to the smallest layer that can fix it.
6. **Record.** Keep writing adjudication and the [review receipt](../../research-orchestrator/references/review-receipts.md) in local Authoring IR. If evidence is unavailable, leave the affected assertion pending and identify the specific source or computation required. Carry scientific decisions back through the orchestrator. Use the [RKA 3.1 playbook](../../../skills/research-orchestrator/references/rka-3.1-playbook.md) for formal research records.

An adjudicated finding from the methods persona might look like this, with invented ids:

```json
{"id": "PC-ML-03", "severity": "MAJOR", "responsible_layer": "science",
 "category": "ARP-P8", "exact_quote": "achieves a false-positive rate of 0.4%",
 "location": "sec:eval-detection, para 2, sent 1", "basis_id": "P8",
 "reader_consequence": "At the deployment base rate stated in Section 3, most alerts would be false; the reader cannot judge operator burden.",
 "uncertainty": "medium", "protected_meaning": "measured false-positive rate and its test set",
 "repair_options": ["Report precision at the deployment base rate from the existing observation", "Narrow the deployment claim in Section 7 through set_claim_scope"],
 "rka_refs": ["obs_EXAMPLE11", "clm_EXAMPLE12"], "disposition": "reopen_upstream",
 "persona": "ml-methods"}
```

## 7. Rebuttal strategy

Use the [paper and rebuttal handoff](./paper-rebuttal-exchange.md) to tie each response to the reviewer ID, original question, frozen submission and any verified additional evidence.

**Find the decision-relevant question.** For each reviewer, read the weaknesses and "what would change my mind". Usually one or two concerns drive the score. Answer those first and at full strength. Group concerns shared by several reviewers into a short opening section.

**Point to the paper.** Cite section, table, and figure numbers, and quote numbers exactly as the paper states them, comparators and units included. H1 applies to the rebuttal: if the paper says "below 3 ms at the 95th percentile", the rebuttal cannot say "about 3 ms". H2 applies too: a rebuttal may not describe a mechanism, data structure, or bound the paper and the evidence do not contain.

**No new unverifiable claims.** A new result may appear only if it exists in RKA as a recorded observation from a completed run, within its reviewed scope, and the venue permits new results in responses. Check the venue file and the live CFP. Label it as new. A promised revision must be specific and feasible ("we will add precision at a 1:1,000 base rate to Table 4") rather than vague ("we will clarify").

**Concede cleanly.** If a reviewer is right, say so in one sentence and state the fix. If a reviewer misread, quote the passage that answers the question, and treat the misreading as evidence that the passage needs to be easier to find.

**Before and after, invented LiDAR spoofing defense:**

> *Before:* We respectfully disagree with R2. Our defense is clearly robust, as our extensive experiments show, and adaptive attacks are out of scope as they are unrealistic.

> *After:* R2 asks whether an attacker who knows our timing check can evade it. Section 6.3 evaluates this case: the attacker shapes spoofed pulses to match inter-scan timing (Table 5, AA rows). Detection drops from the non-adaptive setting but remains above the threshold stated in Section 3 for the two LiDAR models we tested. We will move this result into the introduction's contribution list and state the two-model scope there.

The second version names the question, points to a section and table, keeps the scope, and makes one concrete promise. Any number it added would need to match Table 5 exactly.

**Checks before the PI signs off:**

- Run `verify_prose_fidelity.py scan` on the rebuttal file to catch placeholders and chat residue.
- Trace every number in the rebuttal to the manuscript or to an `obs_` id.
- Re-run the Reviewer 2 persona on the rebuttal with fencing intact. Ask whether it answers the decision-relevant question.
- The PI approves the final text, recorded as `record_decision(decided_by="pi")`.

**Grant responses.** For an NSF resubmission, turn the prior panel summary and reviews into typed findings, adjudicate them as above, and address them where the solicitation allows. For DARPA, follow the BAA's instructions for clarification or response.
