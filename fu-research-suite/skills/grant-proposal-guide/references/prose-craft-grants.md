# Prose Craft for NSF and DARPA Proposals

Use this manual to realize admitted new text and to advise on existing drafts. In Advise / Polish retain all original propositions and record missing authoring context as unassessed.

Every example is original and set in IoT/CPS/AI security. All projects are invented. Numbers inside examples are placeholders that show form, not results.

## 1. From contract to paragraph

A Paragraph Contract states what the reader must believe after the paragraph, what the paragraph may assume, and which evidence licenses it. Write the paragraph to deliver that change of belief. Let the research question lead naturally to why it matters and what will answer it. The [authoring handoff](../../research-orchestrator/references/authoring-ir-guide.md#write-from-the-handoff) holds the bookkeeping.

For example: “A monthly total tells a library how long its network was down. It cannot tell staff whether the outage interrupted a public class. We will compare dated interruption records with class schedules to determine when that distinction matters.” Use such a proposed method only when both datasets and their approved use are in scope.

1. **First sentence states the paragraph's job.** A panelist skimming at midnight reads first sentences. If they read only those, they should still follow the argument of the section.
2. **Each Sentence Intent becomes one move.** Intents such as `state-gap`, `bound-claim`, `cite-evidence`, `name-risk`, `give-fallback` arrive in an order the PI admitted. Keep that order. If the prose reads better reordered, propose the reorder as a discourse change; do not make it silently.
3. **Close on the consequence the next paragraph needs.** The last sentence hands a concept forward. It is not a summary of what was just said.

## 2. Given-to-New, without connector spam

Link sentences by starting each one with something the reader already holds (a Term Lock, or the concept that ended the previous sentence) and ending with the new information. The logic then lives in the content, and words like "Furthermore" or "Moreover" become unnecessary.

**Before.** "Smart-home hubs increasingly run LLM agents. Furthermore, these agents read untrusted content. Moreover, prompt injection is a serious threat. Additionally, current filters are insufficient."

**After.** "Smart-home hubs now let an LLM agent turn household requests into device commands. That agent also reads untrusted text: calendar invites, package-tracking emails, shared recipes. An instruction hidden in such text can reach the agent with the same authority as the homeowner's own request, and existing input filters inspect wording rather than the device command the text eventually produces."

Each sentence opens on the last concept of the one before (agent, untrusted text, instruction). Do not delete a connector that carries a real contrast or concession; "however" that marks an actual reversal is working. Remove a connector only when the relation it asserts is not supported by the content (E2, E3).

## 3. Concrete mechanisms over noun chains

A sentence about the research should let the reader say who acts, on what, across which boundary, when, and with what observable effect (E4).

**Before.** "We will develop a holistic, semantics-aware, multi-layer integrity assurance framework for industrial control."

**After.** "We will build a monitor that runs on the engineering workstation, reads each PLC firmware image before the download command is sent, and compares its control-flow structure against the vendor-signed baseline. A mismatch blocks the download and raises an operator alert."

A precise field term such as "remote attestation" is not a noun chain. The defect is stacked modifiers that hide the actor and the action.

## 4. Calibrated verbs and protected qualifiers

Match each verb to the evidence level in [claim_ladder.yaml](../../../resources/claim_ladder.yaml) and to the claim's reviewed scope. Proposals add a second axis: future work. Write plans as plans and results as results.

| What you have | Verb family |
|---|---|
| Mechanized or formal proof | prove, guarantee (within the model) |
| Verified across several settings | demonstrate |
| One setting, measured | show in [setting], measure, observe |
| Correlation or observation | indicates, is associated with |
| Untested mechanism | we hypothesize, may, a plausible explanation is |
| Future work | will build, will evaluate, aims to determine |

**Before (overclaimed feasibility).** "Our preliminary results prove that acoustic injection on MEMS microphones can be eliminated."

**After.** "In a pilot on two smart-speaker models in an anechoic chamber, the phase-consistency check flagged every injected command we tried while missing no spoken ones \evref{clm_...}. Thrust 2 tests whether this holds across microphone arrays, room acoustics, and an attacker who shapes the injected waveform to match natural phase."

Protected qualifiers are scientific content. "Under a non-adaptive attacker", "for BLE 4.2 locks without distance bounding", "on the two tested models": each comes from the threat model or the `claim_scope` and must survive every edit. Removing one to sound confident is a science-layer change, not polish (E5).

## 5. H1 and H2 in proposal prose

**H1, quantitative fidelity.** Keep the number, its comparator, unit, denominator, baseline and setting together. A lower bound stays a lower bound. A relative reduction never becomes an absolute one. A false-positive rate states its benign denominator. Deployment precision also needs attack prevalence.

**Before.** "Our detector reduces false alarms by 90% with negligible overhead."

**After.** "On a week of replayed traffic from a six-device testbed, the detector raised [N] false alarms per day, against [M] for the signature baseline under the same traffic \evref{clm_...}; added latency on the hub stayed below [X] ms at the 95th percentile."

If the evidence pack lacks a denominator or a baseline, write `[CLARIFY: baseline for false-alarm comparison]`. Never fill it with a plausible figure.

**H2, zero invented mechanism.** When expanding an intent into prose, do not add a data structure, algorithm, complexity bound, dataset, collaborator or causal story that the admitted material does not contain. "The verifier runs in O(1) per packet" needs a source. "Because attackers favor cheaper devices" is a causal claim and needs evidence or the hypothesis frame. If a sentence needs content you do not have, mark it `[CLARIFY: ...]` and keep going.

## 6. The first three pages

Panelists decide early. By the end of page three they should be able to restate four things without rereading:

1. **The long-term vision**, in one or two sentences a non-specialist CISE reviewer can repeat.
2. **The gap**, stated as a checkable technical condition, not "little work exists".
3. **Why this is a research program and not an incremental paper trail.** Name the single question that no individual Thrust answers alone.
4. **How the Thrusts interlock**, and why trouble in one does not collapse the others.

**Before (paper trail).** "Thrust 1 extends our CCS paper to Zigbee. Thrust 2 applies transformers to IoT logs. Thrust 3 builds a testbed."

**After (interlocked program).** "The project asks one question: can a home network decide whether a device command is safe from the command's physical consequence rather than from its sender? Thrust 1 measures which consequences are observable from hub telemetry. Thrust 2 builds the policy that acts on those observations. Thrust 3 attacks that policy with adaptive adversaries and feeds the failures back into Thrust 1's measurement list."

A figure on page two showing the Thrusts, their shared artifact and the feedback edge helps skimmers. Its caption's first sentence should state the interlock, not name the figure.

## 7. Thrust internals and non-domino structure

Write every Thrust in the same five-part order so reviewers can compare them:

1. **Research question or hypothesis.** A question the Thrust answers or a hypothesis it tests. The Thrust title states the question or the outcome, never the method. "Thrust 2: Apply LLMs to Firmware Analysis" is method-as-aim. "Thrust 2: Which firmware modifications change PLC control behavior?" states what will be learned.
2. **Preliminary evidence.** Only claims that `claim_verification_pack` returns as `supported` or `partially_supported` with a reviewed scope. Each sentence carries `\evref{clm_...}` until G6. State the setting and its limits.
3. **Approach.** Mechanism-level detail in the order the work happens. Name the design choice and why the obvious alternative was rejected.
4. **Evaluation and success metrics.** Questions, datasets or testbeds, baselines, metrics, and the threshold that counts as success. Include an adaptive attacker when the Thrust proposes a defense.
5. **Risk and contingency.** The specific way this Thrust could fail and what the project still delivers.

**Before (domino).** "Thrust 2 uses the classifier built in Thrust 1 to generate policies, which Thrust 3 then evaluates."

**After (non-domino).** "Thrust 2 consumes consequence labels, whatever their source. If Thrust 1's telemetry classifier underperforms, Thrust 2 proceeds with labels from the manually annotated testbed traces already collected \evref{clm_...}, at smaller scale. Thrust 3's adversarial evaluation targets any policy, including the rule-based baseline, so it produces results in every branch."

**Risk prose.** Name the risk concretely, estimate it honestly, and give a fallback that still answers part of the question. Avoid both bravado ("no significant risks") and confession without remedy.

**Before.** "There is a risk that LiDAR spoofing defenses may not generalize."

**After.** "The main risk is that point-cloud consistency checks rely on scan-timing features specific to the two sensors in our lab. If the Year 2 cross-sensor test fails the transfer threshold, we will restrict the claim to timing-stable sensors and redirect effort to a sensor-fusion check that does not depend on scan timing."

## 8. Project Summary

The Summary has three labeled parts: Overview, Intellectual Merit, Broader Impacts. Check the current limits in [nsf_pappg.yaml](../../../resources/funders/nsf_pappg.yaml) and the live PAPPG.

- **Overview.** Problem, approach, and expected outcome in plain language. Third person is conventional ("This project ..."). No undefined acronyms.
- **Intellectual Merit.** What new knowledge results and why it is not obtainable by existing methods. One sentence per Thrust is enough.
- **Broader Impacts.** Specific mechanisms with beneficiaries, not adjectives.

**Before (Broader Impacts).** "This project will train the next generation of cybersecurity professionals and benefit society."

**After.** "The smart-lock relay testbed built in Thrust 1 becomes three lab modules in the undergraduate IoT security course at [CLARIFY: institution], and the firmware corpus from Thrust 2 will be released with a disclosure-cleared subset for other instructors. Vulnerabilities found are reported to vendors under the coordinated disclosure plan in Section [CLARIFY]."

## 9. Broader Impacts as mechanisms

Each Broader Impacts claim must name an activity, who runs it, when, what it produces, and how its effect will be measured. If one of these is missing, the claim is boilerplate. Security research offers strong mechanisms: open testbeds and datasets (measured by external adoption), coordinated disclosure (vendor fixes, with an ethics plan), course modules and CTF challenges built from research artifacts, and transition to vendors or standards bodies. The logic-model table is in [nsf-satc-career.md](./nsf-satc-career.md); the prose states each row as a sentence with an actor and a measure.

## 10. CAREER: the research-to-classroom loop

A CAREER education plan is credible when it uses research artifacts and returns something to the research. Describe both directions of the loop, the place (PI-customizable examples such as the SmartHome Lab and UNC Charlotte courses; confirm the actual sites), the timing, and the measures.

**Before (stapled on).** "The PI will integrate research into teaching and conduct outreach to K-12 students."

**After (closed loop).** "In Year 2, the BLE relay testbed from Thrust 1 becomes a two-week module in [CLARIFY: course number], where student teams attempt relay attacks against locks with and without the proposed distance check. Their attack logs enter the Thrust 3 adversarial corpus after review, so the course supplies attack variants the research team did not design. Learning gains are measured with a pre/post concept inventory on proximity authentication; the module's adoption is tracked by the number of external instructors who request the kit."

The deletion test applies: if the research plan could be deleted without changing a word of the education plan, the integration has failed. Keep education outcomes measurable and modest. "Students will master IoT security" is not measurable; "the share of students who correctly identify the relay precondition on the post-test" is.

## 11. Heilmeier prose for DARPA

For internal completeness, draft an answer for each of the eight Heilmeier questions. Use the BAA’s specified format for submission. The full gate is in [darpa-coherence.md](./darpa-coherence.md).

**Before (question 1).** "We propose a paradigm-shifting cross-layer resilience framework for autonomous perception."

**After.** "We will make a self-driving car's LiDAR refuse to report obstacles that could not physically be there, so an attacker with a laser cannot make the car brake for a phantom object or miss a real one."

For the mid-term and final exams, each test states a baseline, the measurement, the test conditions and the pass threshold. A transition claim names the partner and cites the evidence (a letter, an existing agreement); without evidence, describe the intended path as intent.

## 12. Results from Prior NSF Support

Within the Project Description, when any PI or co-PI has a qualifying award, this section is required (check the live PAPPG for the window and page limit). Give the award number, amount, period and title; then results under separate Intellectual Merit and Broader Impacts headings; then products. Write it as evidence that feeds this proposal.

**Before.** "Our prior award was very productive, yielding many publications and trained students."

**After.** "Award [number] ([AMOUNT], [period]) studied voice-assistant command injection. Intellectual Merit: it produced the phase-consistency feature that this proposal's Thrust 2 generalizes \evref{clm_...}. Broader Impacts: two undergraduate researchers co-authored [CLARIFY: venue] papers; the injection test set is described in the References Cited entry \cite{pilot-dataset}."

## 13. Final pass before handing to review

- Every sentence of preliminary results carries an `\evref` to a reviewed claim.
- Every verb matches the claim ladder; every scope qualifier from the evidence survives.
- No number lost its comparator, unit, denominator or baseline.
- No mechanism, collaborator or dataset appears that the admitted material lacks.
- Unknowns are marked `[CLARIFY]`, `[AMOUNT]` or `[VERIFY]`, not guessed.
- Human-edited spans are unchanged.

Then hand the draft to the grounded review (E1 to E7, H1, H2). If a span is already sound, `Pass / No change` is the correct result. Common failure patterns are listed in [grant_antipatterns.yaml](../../../resources/pitfalls/grant_antipatterns.yaml).

For draft-only evidence markers, put `\providecommand{\evref}[1]{}` in the preamble. Use `\evref{clm_...}` and trace observations through that claim. Resolve every marker and remove it before submission. URLs must not be used in the Project Description. Cite a real reference entry for a dataset, replacing illustrative keys with verified bibliography entries. Prepare the DMSP through the Research.gov DMSP tool (NSF 26-202, effective April 27, 2026).
