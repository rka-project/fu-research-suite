# Authoring IR Guide

This layout and its full-target drafting rules apply to standalone work. For a Writer-managed manuscript, use the [revision handoff](../../grounded-review-and-polish/references/writer-handoff.md) instead. A projected bundle or term file is read-only. Writer owns approval, intent remaps, locks, impact review and reconciliation of direct human edits.

The Authoring IR is a small set of versioned local records that hold the decisions behind a paper or proposal: what it may claim, what the reader must understand and in what order, and which words name which concepts. RKA Core holds research truth. The document repository holds the accepted bytes. The IR sits between them and links the approval decisions to the current Core verification pack and manuscript revision.

This is a lightweight file-based stand-in for an authoring graph. It needs no service. It does not prove that evidence entails a claim or that a paragraph reads well; those remain scientific and reader judgments by the PI.

Related references: [rka-3.1-playbook.md](./rka-3.1-playbook.md) for every RKA call named here, [executor-dispatch.md](./executor-dispatch.md) for dispatching drafting or experiments. Claim verbs follow [claim_ladder.yaml](../../../resources/claim_ladder.yaml). Review findings follow [finding_schema.json](../../../resources/finding_schema.json), and every patch carries a report shaped by [change_report_7axis.json](../../../resources/change_report_7axis.json).

## 1. Layout

Keep the IR next to the manuscript, under version control:

```text
paper/
  main.tex
  sections/*.tex
  authoring-ir/
    question.yaml
    claims.yaml            # publication claims bound to RKA claim ids and scope revisions
    evidence_uses.yaml     # what part of which observation supports which proposition
    spine.yaml             # narrative spine, section roles, Figure 1 role
    outline.yaml           # section and paragraph allocation
    contracts/<para_id>.yaml   # Paragraph Contract + Sentence Intents
    term_proposals.yaml
    term_locks.json        # consumed by verify_prose_fidelity.py
    style_profile.yaml
    bundles/<bundle_id>.yaml   # approval records
    impact/<date>.yaml         # impact reviews
    rka_cursor.json        # last changes_since cursor
```

For one section start with `authoring-ir/bundle.json`, a single JSON object containing only the needed contracts, intents, evidence uses, terms and approvals. Keep the same IDs and versions when splitting it into the multi-file layout. Reuse the PI's named project and target. Store machine-read records as JSON only; the .yaml extension is historical. `term_locks.json` must be JSON because the fidelity script reads it directly. The snippets below use YAML layout for readability.

Every record carries `id`, `version`, `status`, and `approved_in` (the bundle that approved this version, or null). Status values:

| Status | Meaning |
|---|---|
| `proposed` | Drafted by the agent or PI, not yet approved |
| `approved` | Approved by the PI in a named bundle at this version |
| `blocked` | Cannot be approved; the record names its blocker |
| `parked` | Set aside on purpose; dependents are not admitted |
| `stale` | An upstream dependency changed; awaiting impact review |
| `retired` | Removed with a recorded reason; old bytes kept |

A new version of a record never inherits approval. It starts as `proposed`.

## 2. Loop A: scientific meaning

### 2.1 Question

One provisional central question, written before any introduction. It names the unit of analysis and the reader the paper is for.

### 2.2 Publication claims

A publication claim is the paper's statement of something RKA already holds, bounded to the scope the paper will defend. It points to the RKA claim and its exact scope revision. A paper claim broader than its RKA scope is not allowed; narrow the paper claim or go back to RKA.

### 2.3 Evidence Uses and warrants

An Evidence Use says which part of a source supports which proposition, and under which limits. A citation key is not an Evidence Use. A warrant says why the evidence licenses the proposition; when the step is not obvious to the target reader, the warrant must appear somewhere in the reader path.

## 3. Loop B: reader path

### 3.1 Spine and Figure 1 role

The Spine is the sequence of things the reader must believe, in order, for the paper's claims to land. Each section gets a role in that sequence. Record order in RKA is not narrative order. The Figure 1 role is one of the eight roles used by the syssec guide (problem-setup, prior-vs-ours, concept, overview-framework, pipeline, teaser-result, analysis-finding, before-after), chosen for what the reader needs first.

### 3.2 Outline

The outline allocates paragraphs to sections, each with a one-line job. A paragraph with two jobs usually needs to be two paragraphs, or one of the jobs belongs elsewhere.

### 3.3 Paragraph Contracts and Sentence Intents

A Paragraph Contract records five things:

1. **Entry knowledge:** what the reader already holds when the paragraph starts.
2. **Reader question:** the question the paragraph answers.
3. **Takeaway:** the one point the reader leaves with.
4. **Obligations:** the evidence or reasoning the paragraph must show, with Evidence Use ids. Definitions, transitions, and limitations need justification, not invented experiments.
5. **Hand-off:** what the next unit may now assume.

To test an approved contract's entry knowledge and takeaway against a reader who stops at the paragraph's start and end, see [Test a paragraph contract](../../grounded-review-and-polish/references/first-reading-check.md#test-a-paragraph-contract).

Sentence Intents order the reasoning inside the paragraph. Each intent has a primary function (for example: orient, define, claim, evidence, warrant, contrast, limit, hand-off) and optionally a secondary one, the proposition it must express, the Evidence Uses it rests on, the locked terms it uses, and any protected qualifiers. Functions expose reasoning; they are not a mandatory pattern every paragraph must follow.

## 4. Loop C: expression lock

### 4.1 Term Proposal to Term Lock

A Term Proposal compares candidate labels for one concept before any is locked. Its fields answer: what exactly is named, independent of the label; what it includes and excludes; where each candidate label is used and in what sense; why it is not the nearest adjacent concept; one example and one counterexample; a recommendation with remaining uncertainty; allowed forms; disallowed equivalences; where the term is first defined; and which intents depend on it.

Lock load-bearing concepts only: the threat, mechanism, security/system property, primary metric, and coined constructs. Give both the proposal and lock a `first_use_plan`, `version` and `approved_in`. For example, the canonical lock record is `{"id":"T1","canonical":"demodulation residue","version":1,"approved_in":"B-005","first_use_plan":"Define at first use in Design."}`. A proposal carries the same fields with `approved_in: null` until approved. Export only scanner fields to `term_locks.json` as plain JSON.

A proposal becomes a lock only by PI approval. If choosing a label reveals a new distinction or changes scope, the issue goes back to Loop A; it is not a lexical edit. A genuinely new construct can get a new term with a precise definition; it does not need a fake literature precedent.

### 4.2 Author Style Profile

The profile has three parts: term preferences, prose preferences, and tone. Each rule has a scope (paragraph, section, paper), a source (direct PI statement or a grounded observation from a selected sample), and exceptions. An explicitly empty profile is valid. Accepting one edited sentence never adds a rule by itself; generalizing a choice is a separate decision in a bundle. Term equivalence is never a style preference.

## 5. Worked example: acoustic injection defense for smart-home voice assistants

An invented project. A smart speaker's MEMS microphone demodulates amplitude-modulated ultrasound through its own nonlinearity, so an attacker can inject voice commands the owner cannot hear. The defense, here called SonicGate, checks for the low-frequency demodulation residue that such injection leaves in the microphone signal before the wake-word engine runs. No number below is a real result.

```yaml
# question.yaml
id: Q1
version: 3
status: approved
approved_in: B-004
text: >
  Can a smart speaker reject inaudible voice commands injected through MEMS
  microphone nonlinearity before wake-word processing, without retraining the
  speech recognizer and without rejecting its owner's commands?
unit_of_analysis: one microphone signal path on commodity smart speakers
reader: IEEE S&P reviewer familiar with audio adversarial examples, not with microphone circuits
```

```yaml
# claims.yaml
- id: PC1
  version: 2
  status: approved
  approved_in: B-004
  text: >
    On the three tested smart-speaker models, SonicGate rejected every injected
    command in our adaptive-attacker sweep.
  rka_claim: clm_01SGREJECT
  rka_scope_revision: 3
  claim_ladder_level: single_setting_verified
  allowed_verbs: [show, measure, observe]
  protected_qualifiers:
    - "on the three tested smart-speaker models"
    - "in our adaptive-attacker sweep"
  prohibited_extensions_from_scope:
    - "all voice assistants"
    - "attacks through the cloud speech pipeline"
- id: PC2
  version: 1
  status: blocked
  blocker: >
    claim_verification_pack warns run_audit_not_independent for run_01SGOWNER.
    Owner false rejection was audited by the same tool that produced it.
  approved_in: null
  text: On the three tested models, the observed fraction of legitimate owner commands rejected stayed within the pre-registered bound.
  rka_claim: clm_01SGOWNER
  rka_scope_revision: 1
  remedy: Dispatch a Codex read-only Checker on run_01SGOWNER.
```

```yaml
# evidence_uses.yaml
- id: EU1
  version: 1
  status: approved
  approved_in: B-004
  supports: PC1
  observation: obs_01SGREJECT
  locator: elc_01SGREJECT      # json_pointer into results/adaptive_sweep.json
  part_used: aggregate rejection over all carrier frequencies and modulation depths in the sweep
  limits: three speaker models; attacker at the distances listed in the scope; indoor room
  warrant: >
    The sweep's attacker chose carrier and depth per trial to minimize the
    residue SonicGate measures, so passing it bears on an attacker who knows the defense.
  warrant_needed_in_text: true   # the target reader will not assume adaptivity
- id: EU2
  version: 1
  status: blocked
  approved_in: null
  supports: PC2
  observation: obs_01SGOWNER
  locator: elc_01SGOWNER
  part_used: false rejections divided by legitimate owner commands on the three tested models
  warrant: Compare this observed fraction with the pre-registered bound after independent audit.

```

```yaml
# spine.yaml
id: SP1
version: 2
status: approved
approved_in: B-005
beliefs_in_order:
  - Inaudible injection is a hardware path, so model-level defenses see a clean command.
  - The same nonlinearity that enables injection leaves a measurable residue below 1 kHz.
  - Checking that residue before wake-word processing rejects injection without retraining.
  - The check holds against an attacker who shapes the signal to hide the residue.
  - It costs little enough to run on the speaker.
fig1_role: problem-setup
fig1_brief: >
  Owner and attacker side by side; inaudible carrier reaches the microphone;
  the residue SonicGate checks is marked on the signal path before the wake-word engine.
```

```yaml
# contracts/eval-p1.yaml
id: eval-p1
version: 1
status: approved
approved_in: B-006
section: Evaluation
contract:
  entry_knowledge: Reader knows the threat model and what residue SonicGate measures.
  reader_question: Does SonicGate still reject injection when the attacker tries to hide the residue?
  takeaway: Yes on the three tested models, at a false-rejection rate within the pre-registered bound.
  obligations:
    - EU1, including its warrant about adaptivity
    - state the false-rejection denominator (owner commands, not sessions)
  hand_off: Reader can now weigh the overhead numbers against an effective defense.
sentence_intents:
  - id: eval-p1.s1
    function: orient
    proposition: This experiment asks whether the defense survives an attacker who knows it.
    terms: [acoustic injection, demodulation residue]
  - id: eval-p1.s2
    function: evidence
    secondary: warrant
    proposition: The attacker tuned carrier and depth per trial to minimize residue; SonicGate rejected every injected command.
    evidence_uses: [EU1]
    protected_qualifiers: ["on the three tested smart-speaker models", "in our adaptive-attacker sweep"]
  - id: eval-p1.s3
    function: limit
    proposition: Owner false rejection stayed within the pre-registered bound, counted over owner commands.
    evidence_uses: [EU2]
```

```json
{"term_locks": [
  {"canonical": "acoustic injection",
   "allowed_forms": ["acoustic injection", "injection"],
   "abbreviation": null,
   "disallowed_equivalences": ["acoustic jamming", "audio adversarial example", "ultrasonic attack"],
   "definition": "Delivering a voice command to a microphone through an inaudible carrier that the microphone's own nonlinearity demodulates.",
   "scope": "paper"},
  {"canonical": "demodulation residue",
   "allowed_forms": ["demodulation residue", "residue"],
   "abbreviation": null,
   "disallowed_equivalences": ["noise floor", "artifact"],
   "definition": "Low-frequency energy that nonlinear demodulation adds to the microphone signal and that ordinary speech does not produce.",
   "scope": "paper"}
]}
```

The disallowed equivalences carry the science. "Audio adversarial example" names a perturbation that a speech model misreads; this paper's attack reaches the model as a clean command, so the two must never be swapped for variety. "Acoustic jamming" denies service rather than injecting a command. A reviewer who sees either swap will reasonably conclude the authors conflate threat models.

## 6. The Target Admission Gate

The gate admits a new target (a section, a paragraph, or one Sentence Intent) for prose realization. Describe an approved planned method prospectively according to its design intent. Assess any claim about its effectiveness separately. It checks exact versions, not topics.

| # | Check | Source |
|---|---|---|
| G1 | Every empirical publication claim used is `approved` and bound to an RKA claim and scope revision | `claims.yaml` |
| G2 | `empirical_result` requires `claim.evidence_status` supported or partially_supported for this proposition, `scope.readiness == "ready"` and `scope.contract.review_status == "reviewed"` | `claim_verification_pack` |
| G3 | No unwaived blocking warning; check not_found, truncated and independent === true on required audits | `claim_verification_pack` |
| G4 | The bound scope revision is still the current one | `claim_scope` |
| G5 | Every Evidence Use cited by the target's intents is `approved`, and needed warrants are placed in the reader path | `evidence_uses.yaml`, contract |
| G6 | The target's Paragraph Contract and Sentence Intents are `approved`, and its Spine position is `approved` | `contracts/`, `spine.yaml` |
| G7 | Every load-bearing concept named in the intents has a current approved Term Lock | `term_locks.json` |
| G8 | A style profile is chosen for the target's scope, even if empty | `style_profile.yaml` |
| G9 | No dependency is `stale`, `blocked`, or `parked` | all records |

For `proposed_work_or_hypothesis`, replace empirical G1–G4 with the explicit question/hypothesis, a falsifiable evaluation plan and success metric, and a grounded literature/preliminary premise. For `definitional_or_discourse` require conceptual or discourse justification. Mixed paragraphs type each intent separately.

Result: admitted, or blocked with the failing checks and the smallest action that clears each. In the example, `eval-p1` passes for intents s1 and s2. Intent s3 depends on EU2, which rests on PC2's observations; while PC2 stays blocked on an independent audit, s3 is not admitted and the paragraph is drafted only through s2 or held whole, as the PI prefers.

Batching extends strict single-sentence turns: each drafted sentence still maps to one approved Sentence Intent. After admission the agent writes the target in full using the domain prose-craft playbook. Where emphasis is a real choice, it offers two candidates with identical meaning. The draft is then checked: deterministic fidelity scripts and grounded review from the review skill. The PI accepts, edits, or rejects. Accepted text and the PI's edits are the document truth from then on.

## 7. Approval Bundles

### Write from the handoff

Read the preceding paragraph, the approved meaning and the primary evidence. Draft a complete paragraph in the author's established register, then read it aloud in context. Let the subject of the next sentence pick up the question or consequence the previous one leaves open. Use the author's existing terms, concrete subjects and verbs. Keep a source-bound qualification beside its claim. Vary the shape of sentences as the argument requires. A patch can keep an original sentence verbatim when it already does its job.

After writing the paragraph, check the *drafted words* against the frozen evidence and approved intent. In the local handoff, pair each quantifier, descriptive modifier, causal or comparative link, and negative assertion with the exact source phrase or observation that licenses it. This is a factual correspondence check. Remove or narrow any addition without a match, including descriptors that sound ordinary. Silence in a brief does not support a statement that a record, measurement or explanation is absent. Name an unknown only in the dimension the source identifies as unresolved. Keep source handles in the handoff unless the manuscript needs a public system or instrument name.

Reread the corrected paragraph as a reader. Check its referents and the transition from evidence to implication. Deliver the clean paragraph alone when prose is requested; keep the correspondence list, reviewer notes and IDs off the page. When independent review is warranted, give the reader the revised text and bounded source material; compare their restatement to the approved claim before accepting it.

### Show the choice before production

For an unresolved direction that would cause substantial rework, follow [Getting a PI decision](./pi-choice.md). Send that four-block comparison first, then resume with the selected direction. Keep an approved paragraph, label or evidence-settled correction on the direct drafting route.

Discussion is free-form. Approval is exact. A bundle lists the records and versions being approved, what is deliberately excluded, what becomes admissible, and the discussion it came from.

```yaml
# bundles/B-006.yaml
id: B-006
presented: 2026-12-02
approved_by: PI
approved: 2026-12-02
records:
  - {id: eval-p1, version: 1}
excludes:
  - EU2 and PC2 owner false-rejection claim (blocked on independent audit)
  - any sentence text; this bundle approves contracts and intents, not prose
unblocks: [eval-p1.s1, eval-p1.s2]
discussion_ref: jrn_01SGBUNDLE6
```

Rules:

- One bundle can hold coupled changes, such as a paragraph job and the intents that follow from it. One confirmation covers the bundle.
- Never ask again for a base that an earlier bundle approved at the same version.
- A bundle never approves future candidate text.
- If anything in the bundle changes after it was shown, show it again.
- The operation snippets below are shorthand for full calls in the [RKA playbook](./rka-3.1-playbook.md). When a bundle settles a research-level choice (scope, a dropped claim, a new term that changes meaning), also log it in RKA with `record_note` and, where it is a decision, `record_decision(decided_by="pi")`.

## 8. Impact review on upstream change

Triggers: a new RKA observation or audit, a scope revision, a retracted or superseded claim, a changed Term Lock, or a direct edit to the document.

1. Read `changes_since` from `rka_cursor.json`, and run `staleness_impact` on each changed entity.
2. Map changed RKA ids to IR records through `rka_claim`, `observation`, and `locator` fields. Mark matching records `stale`.
3. Follow IR dependencies forward: claims to Evidence Uses to intents to contracts to document spans.
4. For each affected target, propose one disposition: revalidate (meaning unchanged), revise the IR record, regenerate the admitted intent after re-approval, remap the anchor, or retire.
5. Write the review to `impact/<date>.yaml` and present it. Change nothing in the document until the PI selects dispositions.

```yaml
# impact/2026-12-08.yaml
trigger: obs_01SGREJECT2 recorded; scope of clm_01SGREJECT revised 3 -> 4 (adds a fourth speaker model where rejection was partial)
cursor_before: 2210
affected:
  - record: PC1
    why: bound to scope revision 3; claim now covers four models with mixed results on one
    proposed: revise PC1 to name the tested models and report the partial case; PI decides wording scope
  - record: EU1
    why: aggregate no longer matches the four-model evidence
    proposed: revise EU1 limits
  - span: sections/eval.tex, eval-p1, sentence 2
    why: text says "every injected command" on three models
    proposed: regenerate eval-p1.s2 after PC1 and EU1 are re-approved; keep PI's edit to sentence 1 untouched
unaffected_checked: [eval-p2, intro-p3]
```

A human edit is preserved byte for byte. If an edit conflicts with a new IR version, show both and let the PI choose; never overwrite it. Each patch after impact review carries a 7-axis change report, filled axis by axis with `unknown` where unsure. A pivot that invalidates many targets is a recorded scientific decision, not churn.

## External checks on a revision

Keep [review receipts](./review-receipts.md) in local authoring IR when a manuscript, proposal or figure is independently checked. Link findings to the exact version. Preserve prior receipts when the PI edits a span or a figure is re-rendered. Revalidate the affected claim, commitment or figure element against the new version. Scientific decisions and formal execution audits use the existing Core operations. An inline copyedit can stay in the conversation.

### Compare writing and review routes

For a routing pilot, reuse a PI-reviewed paper paragraph, proposal Summary and rendered figure with authorization to share those particular snapshots. For each case, freeze the intended claim, allowed inputs, time limit, retrieval access and scope. Give all routes the same task. Compare the single-model baseline, that model with a fresh same-family checker, and both cross-family directions. Record which routes actually ran. Keep unavailable or aborted runs separate from observed zero-findings.

Shuffle and anonymize candidate outputs for the PI; keep identities and original answers in a separate key. Map each finding to a distinct source-backed defect. Count additional confirmed defects over the baseline, false positives and introduced errors separately. Include elapsed time, measured or reported cost with units, and unresolved items. If a route did not run or a cost was not reported, leave it unknown. Change a default route on evidence from the appropriate task family; a synthetic release fixture tests behavior but does not estimate an improvement on real papers.
