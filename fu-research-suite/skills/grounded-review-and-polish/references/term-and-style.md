# Term Locks and Author Style Calibration

For Writer-managed work, the [revision handoff](./writer-handoff.md) takes precedence. Read the projected term locks and Writer V0's one line of style guidance. Skip standalone calibration and send proposed changes to Writer.

This reference covers Loop C, Expression Lock. It explains how a concept gets a fixed name before prose exists, how that name is enforced during review, and how the PI's own voice is calibrated without the agent quietly learning rules nobody approved. It serves the [grounded review skill](../SKILL.md) and the drafting playbooks it reviews. The companion reference for reviewer simulation is [panel-pc-rebuttal.md](./panel-pc-rebuttal.md).

Two ideas run through the whole file:

1. **A term names a concept.** Choosing the label is a decision about meaning first and vocabulary second. If the label changes what the paper claims, the decision belongs to Loop A (scientific meaning), not to polish.
2. **Style is researcher-approved structure, not imitation.** The agent proposes; the PI accepts a local choice or, separately, adopts a rule with a stated scope.

## 1. From Term Proposal to Term Lock

### When a proposal is needed

Open a Term Proposal when any of these is true for a concept the admitted unit will name:

- Two labels are in play for what might be one concept ("integrity monitor" and "attestation" in a PLC paper).
- One label is used in the field for two different things ("relay" in BLE literature can mean a passive forwarder or an active man-in-the-middle).
- The paper coins a new construct and needs a name with no literature precedent.
- A reviewer, the PI, or the scan step found the same concept written several ways.

Do not open one for every noun. Lock the terms the reader must hold steady to follow the argument: the threat, the mechanism, the property, the metric, and any coined construct.

### Proposal fields

A Term Proposal is a short record in the Authoring IR (see the [Authoring IR guide](../../../skills/research-orchestrator/references/authoring-ir-guide.md)). It answers these questions:

| Field | Question it answers |
|---|---|
| Concept identity | What is being named, stated without the label? |
| First-use plan | Where and how is the concept introduced? Record `first_use_plan`, `version` and approval bundle `approved_in` in the canonical IR. |
| Definition and scope | What does it include, and what does it exclude? |
| Candidate labels with precedent | Where is each label used, in which sense, with a locator? |
| Nearest contrast | Which neighboring concept is this not, and why? |
| Example and counterexample | Which concrete case falls inside, which falls just outside? |
| Recommendation and uncertainty | Which label is preferred, and what is still unresolved? |
| Canonical form and allowed forms | Exact spelling, capitalization, plural, adjectival use |
| Abbreviation | Whether one is used, and where it is first expanded |
| Disallowed equivalences | Which substitutions would change the meaning here? |
| Scope | Paper, proposal, or a named section |
| Dependents | Which Paragraph Contracts and Sentence Intents use it |

Show the PI the contrast that matters, not the whole table. The PI selects, edits, rejects, or defers. A genuinely new construct may have no precedent. State that plainly and give it a precise definition. Do not invent literature support for a name.

### Three outcomes

1. **Same concept, label accepted.** Record the Term Lock with its version and the PI's approval.
2. **The label exposed a new distinction or a changed scope.** Stop. Reopen the affected claim or Evidence Use in Loop A before locking anything. This is not a vocabulary edit.
3. **Not enough information.** Record the specific open question and block only the intents that depend on the term. Other work continues.

### Worked contrast: spoofing versus jamming

Consider an invented LiDAR defense paper. Draft notes say "spoofing", "injection", "jamming", and "signal attack" interchangeably.

- **Concept:** the attacker emits crafted laser pulses timed so the victim LiDAR registers false returns at chosen positions.
- **Nearest contrast:** jamming saturates the receiver so it registers no valid returns. Jamming removes information. Spoofing fabricates it.
- **Why it matters:** the defense checks return-timing consistency across consecutive scans. That check can catch fabricated points. It does nothing against saturation, which presents as missing points. Calling the attack "jamming" anywhere would tell a reviewer the defense claims something it does not test.
- **Lock:** canonical "LiDAR spoofing", allowed "spoofing" after first use, disallowed "jamming", "signal jamming", and "interference attack".

### Worked contrast: integrity monitor versus attestation

An invented PLC paper proposes a component that watches scan-cycle timing and I/O patterns to flag modified firmware.

- **Remote attestation** has a verifier that challenges a prover and checks evidence rooted in trusted hardware or a measured boot chain.
- **The proposed component** has no challenge, no root of trust, and no cryptographic evidence. It observes behavior and raises alerts.
- Writing "attestation" would import guarantees the design does not have, and a reviewer from the trusted-computing community would reject on that sentence alone. The lock is canonical "integrity monitor", with "attestation", "runtime attestation", and "firmware attestation" listed as disallowed equivalences.

Further invented cases worth locking in this lab's areas: "relay attack" versus "replay attack" for a BLE smart lock (a relay forwards live messages; a replay resends recorded ones, and a nonce defeats only the latter); "prompt injection" versus "jailbreak" for an LLM-agent filter on a smart-home hub (third-party content steering the agent versus a user bypassing the model's own policy); and "acoustic injection" versus "acoustic noise" for MEMS microphones.

## 2. The term-lock file

Locks are exported to one JSON file per document. Use JSON only. The deterministic checker reads it through `--term-locks` in both modes of [verify_prose_fidelity.py](../../../skills/grounded-review-and-polish/scripts/verify_prose_fidelity.py).

```json
{"term_locks": [
  {"canonical": "sensor spoofing",
   "allowed_forms": ["sensor spoofing", "spoofing"],
   "abbreviation": null,
   "disallowed_equivalences": ["sensor jamming", "signal jamming"],
   "definition": "An attacker injects crafted physical signals so that a sensor reports a chosen false measurement.",
   "scope": "paper"},
  {"canonical": "integrity monitor",
   "allowed_forms": ["integrity monitor", "monitor"],
   "abbreviation": null,
   "disallowed_equivalences": ["attestation", "runtime attestation", "firmware attestation"],
   "definition": "A component outside the PLC that flags firmware modification from scan-cycle timing and I/O behavior; it has no verifier challenge and no hardware root of trust.",
   "scope": "paper"}
]}
```

Field rules:

- `canonical`: the form used at first definition and whenever precision matters.
- `allowed_forms`: every string the text may use for this concept, including the canonical form. Short forms are allowed only after the canonical form has appeared.
- `abbreviation`: a string such as `"PIF"`, or `null`. If set, define it at first use in the body and do not introduce it in the abstract unless the abstract defines it too. The `scan` step flags undefined acronyms in the abstract.
- `disallowed_equivalences`: strings that would change the meaning if used for this concept.
- `definition`: one or two sentences, in the words the paper will use.
- `scope`: where the lock applies, for example `"paper"` or `"proposal"`.

Typical runs:

```bash
SUITE_DIR="${HOME}/.gemini/config/plugins/fu-research-suite"
PROJECT_DIR="/absolute/path/to/manuscript-project"
python3 "$SUITE_DIR/skills/grounded-review-and-polish/scripts/verify_prose_fidelity.py" diff --before "$PROJECT_DIR/v3/design.tex" --after "$PROJECT_DIR/v4/design.tex" --term-locks "$PROJECT_DIR/authoring-ir/term_locks.json"
python3 "$SUITE_DIR/skills/grounded-review-and-polish/scripts/verify_prose_fidelity.py" scan "$PROJECT_DIR/paper/main.tex" --venue sp --term-locks "$PROJECT_DIR/authoring-ir/term_locks.json" --json
```

### Reading a lock hit

A hit means a disallowed string appears. It does not mean the sentence is wrong. "Unlike jamming, which removes returns, spoofing fabricates them" is a correct contrast and should be kept. Record it as a finding with `disposition: "no_change"`, or leave it unrecorded if the review log already explains it. When the paper discusses the neighboring concept at length, give that concept its own lock rather than deleting the disallowed equivalence.

Never fix lock hits with a global search-and-replace. The same string can carry different senses in different sentences, and only review can tell them apart.

## 3. Author Style Profile

The profile has three facets.

- **Term:** the PI's preferences among acceptable labels, beyond what the locks require. Example: "use 'adversary' in the threat model, 'attacker' in the evaluation narrative".
- **Prose:** structural habits. Examples: opening each design subsection with the failure it prevents, putting the number before the comparison, preferring active voice when the actor is a system component.
- **Tone:** the stance toward prior work and limitations. Examples: crediting the closest work by name before stating its gap, stating limitations as boundaries of the threat model rather than as apologies.

An empty profile that the PI chose on purpose is valid. Do not fill it with defaults.

### Sources of style evidence

The PI can state a preference directly, or point to a sample of their own writing. From a sample, record grounded observations ("in the 2024 sensor paper, each evaluation subsection opens with a question"), with confounders noted: section type, venue convention, subject matter. Do not infer an identity ("the PI writes tersely") and do not reuse distinctive sentences. Whole samples are never fed to the drafting step as text to imitate.

### Local calibration

Calibration happens on admitted meaning, one dimension at a time.

1. Pick one admitted Sentence Intent. Hold its proposition, evidence, scope, terms, and rhetorical job fixed.
2. Ask which quality the PI wants to examine, such as where the qualifier sits or whether the sentence leads with the mechanism or the result.
3. Show two or three candidates that differ only on that dimension.
4. The PI accepts one, edits one, or rejects all.

The accepted choice applies to that sentence. Nothing else changes.

### Global calibration

Promoting a local choice to a rule is a separate decision with its own question: "Apply 'lead with the number' to all evaluation paragraphs in this paper, except the ablation?" A rule records its scope (sentence, section, paper, all proposals), its exceptions, and one example. Before relying on it, check that it transfers by applying it to a different admitted intent and showing the result. If the PI declines to generalize, the local choice stands alone and the profile is untouched.

Boundaries the profile can never cross:

- It cannot override a Term Lock. Term equivalence is meaning, not style.
- It cannot remove a qualifier that comes from `claim_scope` or the threat model. Dropping "may" or "under a co-located attacker" changes the science.
- It cannot change a quantity, comparator, unit, or citation (H1), or add a mechanism (H2).
- It cannot remove a section or disclosure a venue or funder requires.

## 4. Preserving human edits

Once the PI edits the manuscript directly, those bytes belong to the PI.

- Never revert, reformat, or "harmonize" a human edit. That includes whitespace and line breaks inside the edited span.
- Reconcile, do not overwrite. Compare the edited span with the last accepted realization. Classify the edit as expression only, term change, claim or scope change, or structural change.
- Use the fidelity diff as an information tool, not a gate on the PI: `diff --before <last accepted> --after <PI version>` shows whether a number, comparator, citation key, or locked term moved. If something moved, ask whether RKA or the Term Lock should be updated to match. Do not put the old value back.
- A term change made by hand is a Term Proposal waiting to be recorded. Ask whether it is a new lock version, a section-local choice, or a slip.
- Do not learn from the edit silently. A pattern across several PI edits can become a proposed profile rule, put to the PI as a global calibration question.
- When upstream RKA evidence changes later, list the affected paragraphs, including human-edited ones, for impact review. Never regenerate a human-edited paragraph without the PI selecting it.

## 5. Why there are no blacklists, dash bans, or length quotas

The suite does not ship lists of "AI words", bans on em dashes or semicolons, sentence-length caps, or vocabulary-diversity targets. The reasons are practical.

- **They inspect the surface, not the reader.** A finding must name what this reader loses at this span. A word list cannot do that. The E1 to E7 checks in [expression_audit_e1_e7.yaml](../../../resources/expression_audit_e1_e7.yaml) raise an issue only when the effect on the reader can be shown.
- **They fight Term Locks.** Vocabulary-diversity pressure pushes writers to swap synonyms. In security writing, swapping "spoofing" for "jamming" or "monitor" for "attestation" is a scientific error. Repeating a canonical term is correct.
- **They fire on technical language.** Words that appear on popular lists ("robust", "comprehensive", "novel", "leverage") are sometimes empty and sometimes exact. "Robust to an adaptive attacker with white-box access" is a scoped claim, checked against the [claim ladder](../../../resources/claim_ladder.yaml), not against a word list.
- **Punctuation carries meaning.** Dashes mark ranges, compound modifiers, and appositive definitions. A ban would damage "a 2–5 m attack distance" to satisfy a rule.
- **Length follows content.** A threat-model sentence that lists the attacker's position, capability, and budget may be long because the conditions belong together. Splitting it to meet a quota can detach a condition from its claim.
- **Quotas create work.** A minimum number of edits per pass, or a length target, invites changes that alter meaning. `Pass / No change` must stay a normal outcome.
- **Authorship scoring is out of scope.** The suite does not score text as human or machine and is not a tool for hiding AI assistance. Venue and funder disclosure rules are the PI's responsibility, read from the live call.

What replaces the lists is the routing table in the [skill](../SKILL.md): every issue goes to the smallest layer that can fix it, and taste-only items are recorded as `no_change` or not recorded at all.
