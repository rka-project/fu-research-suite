# Prose Craft for Systems and Security Papers

Use this manual for Realize after admission and for local edits in Advise / Polish under protected propositions. Examples illustrate choices for a specific reader. Adapt the order and length to the evidence.

All systems, numbers, and quotations below are invented for illustration. None reports a result from a real paper.

## 1. Realize the Paragraph Contract, not the outline

A contract records five things: what the reader already knows on entry, the question this paragraph answers, the takeaway, the evidence or reasoning the paragraph owes, and what the next paragraph may assume. Use those decisions to write a connected paragraph. Leave record IDs and the structure of the contract in the local [authoring notes](../../research-orchestrator/references/authoring-ir-guide.md#write-from-the-handoff).

For example, suppose two libraries' daily records date each interruption and their monthly reports keep only the total lost hours. One possible paragraph is: “The daily records tell us when service stopped at each library. The monthly reports preserve the lost hours but discard the dates, so we can compare downtime across libraries from those reports only at monthly resolution.” Check that the last clause keeps the condition tied to the monthly reports.

- **Open on the question or the takeaway.** The first sentence tells a skimming reviewer why the paragraph exists. Usually it states the takeaway; when the reader cannot yet accept it, it poses the question.
- **Pay every obligation.** If the contract lists an observation and a warrant, both appear. A paragraph that asserts a result without the observation behind it has broken its contract, even if it reads well.
- **End on the handoff.** The last sentence leaves the reader holding exactly the premise the next contract lists as entry knowledge.
- **Stay inside the contract.** If good prose seems to need a fact the contract does not list, stop and reopen Loop B. Do not import it.

Sentence Intents set the order of reasoning moves (state, ground, qualify, contrast, hand off). They are not a fixed formula. One sentence may serve a primary and a secondary intent. Realize the intents in the approved order. If two intents read better merged or swapped, offer that as one of two candidates and let the PI choose; do not reorder silently.

**Before (outline expanded into sentences):**
> Smart locks are important. BLE is used by smart locks. Relay attacks are a threat. We propose LockStep. LockStep is effective.

**After (contract: entry = reader knows BLE proximity unlock; question = why does proximity unlock fail; takeaway = signal strength cannot bound distance; handoff = a timing bound is needed):**
> Proximity unlock treats a strong signal as evidence that the phone is near the door. In our recordings, two phones at the same distance produced different signal strengths. LockStep therefore measures round-trip time and reports the distance bound implied by its timing assumptions.

## 2. Given-to-New without connector spam

Cohesion comes from what each sentence starts with, not from the word in front of it. Open a sentence with something the previous sentence just introduced (a term, a component, a result), then add the new information at the end, where English places stress. When this chain holds, *Furthermore*, *Moreover*, and *Additionally* become unnecessary. Use a connector when it names a real logical relation (*because*, *therefore*, *unless*, *in contrast*) that the reader could otherwise misread.

**Before:**
> PLCGuard hashes the firmware image at boot. Furthermore, the attacker can modify ladder logic at runtime. Moreover, a runtime monitor is required. Additionally, the monitor runs on the safety coprocessor.

**After:**
> PLCGuard hashes the firmware image at boot. The boot-time measurement records the initial state, leaving later changes outside its observation window. A runtime monitor on the safety coprocessor records those changes for comparison with the approved configuration.

Repeat a locked term rather than vary it. If the Term Lock says *runtime monitor*, do not switch to *watchdog*, *checker*, or *guard* for rhythm. A reviewer will read each new word as a new component.

## 3. Concrete mechanisms over noun chains

For every mechanism sentence, a reader should be able to answer: which component or attacker acts, at what moment, across which trust boundary, on what object, with what observable effect. Noun stacks hide all five.

**Before:**
> We present a semantic-aware multi-layer acoustic injection mitigation framework.

**After:**
> Before the voice assistant passes audio to its wake-word model, our filter compares the MEMS microphone's output with the accelerometer in the same package; ultrasonic carriers that excite the microphone diaphragm leave no matching vibration in the accelerometer, so the filter drops those frames.

A precise nominal term of the field (*control-flow integrity*, *trusted execution environment*) is fine. The problem is the invented stack that names no actor.

## 4. Evidence-calibrated verbs and protected qualifiers

Pick the verb from the claim's level in [claim_ladder.yaml](../../../resources/claim_ladder.yaml), then attach every scope condition that `claim_scope` records.

| Evidence level | Typical verbs | Not allowed |
|---|---|---|
| formal_or_mechanized_proof | prove, guarantee (under stated model) | — |
| multi_setting_verified | demonstrate, consistently reduces | guarantee, eliminate |
| single_setting_verified | show, measure, observe, on device X | demonstrate in general, prevent |
| observational_or_correlational | is associated with, coincides with | causes, enables |
| unverified_mechanism_hypothesis | we hypothesize, one explanation is | explains, is due to |

**Before:** *EchoCheck eliminates LiDAR spoofing attacks.*
**After:** *On two LiDAR models and the 14 spoofing patterns in our test set, EchoCheck rejected every injected point cluster closer than 20 m; we did not evaluate attackers who can also suppress genuine returns.*

Qualifiers that come from the threat model or scope (*under a co-located relay*, *when the attacker cannot reflash the coprocessor*, *may*) are science. Do not remove them to sound confident. Remove only qualifiers that repeat each other without changing scope (*may potentially possibly*). That is E5 in the audit, and it applies only to redundant wording.

## 5. Quantitative fidelity (H1)

A reported number is a bundle: value, comparator, unit, denominator, baseline, and condition. Keep all six together, in the same relation as the observation.

- A lower bound stays a lower bound: *more than 3,000 relayed unlocks* never becomes *3,000 relayed unlocks*.
- A relative figure stays relative: *12% slower than the stock firmware on the PLC's scan cycle* is not *12 ms of overhead*.
- False-positive rate (FPR) uses benign events as its denominator: 31 of 7,750 benign commands over nine days. Estimating deployment precision also needs sensitivity and the attack base rate. Expected false-alert volume depends on benign traffic volume.
- Means carry spread and run count: *2.1 ± 0.3 ms (mean ± SD over 50 runs)*.
- A success rate names the measured population, sampling conditions and resource limit recorded in the evaluation.

**Before:** *HubShield blocks almost all prompt injections with negligible overhead.*
**After:** *HubShield blocked 482 of 500 injected tool calls (96.4%) from the adaptive attacker in §6.2, adding a median 38 ms per agent step on the hub's ARM SoC.*

When drafting from intents, copy numbers from the observation record, not from earlier prose. Run [verify_prose_fidelity.py](../../grounded-review-and-polish/scripts/verify_prose_fidelity.py) `diff` as deterministic structural/advisory lint after revision.

## 6. Zero invented mechanism (H2)

Do not add a data structure, algorithm step, complexity bound, or causal explanation that the evidence pack does not contain. Plausible inventions are the dangerous ones: *a Bloom filter*, *in O(1) time*, *because the attacker's carrier saturates the ADC*. If a sentence needs such a detail and the pack lacks it, write a visible placeholder such as `\TODO{RKA: lookup structure for allowlist?}` and raise it with the PI. A placeholder is honest; an invented mechanism is a false claim that reviewers will hold against the whole paper.

## 7. Design sections: Need, Mechanism, Property, Alternative

Introduce each design component in four moves.

1. **Need.** What fails or what attack succeeds without it.
2. **Mechanism.** How it works, with actors and timing (§3).
3. **Security or system property.** What the component guarantees or measurably provides, and under which assumption.
4. **Alternative and trade-off.** Why the simpler option does not work here, so the reviewer's *why not just X?* is already answered. In a defense paper, also say why the attacker cannot route around this choice.

**After (one paragraph):**
> LockStep measures elapsed time at the lock from challenge transmission to receipt of the authenticated response. A successful exchange meets the measured round-trip timing bound. If the response depends on the fresh challenge and signals propagate no faster than light, a round trip of time t places an upper bound ct/2 on separation. Processing delay makes this bound looser. The measured exchange alone cannot establish room-level proximity.

## 8. Abstract: four to five sentences, no body-only acronyms

Order: the real risk, the technical root cause of existing defenses' failure, the core mechanism, and results stated with their attacker conditions and costs. Define an unfamiliar term in the abstract if the reader needs it to follow the result. The abstract should be readable before the paper exists for the reader. `verify_prose_fidelity.py scan` flags abstract acronyms that are not defined there.

**Before:**
> We propose ATG-Net, a novel SIRF-based framework that leverages CMAF to achieve state-of-the-art robustness against attacks on autonomous vehicles.

**After:**
> Vehicle perception systems combine successive LiDAR observations into tracks, but evaluating each frame independently can conceal inconsistencies over time. EchoCheck compares each return with the signal predicted from the vehicle’s motion. On the two LiDAR models in our recorded test set, it rejected all anomalous clusters within 20 m. The check added 4.2 ms per frame on the tested processor.

## 9. Introduction: credit, then a checkable gap

Give prior work real credit first: what it solves, under which assumption. Then state the gap as a technical condition a reviewer can check, not as a verdict.

**Before:** *Existing defenses are limited and fail to address real-world threats.*
**After:** *Boot-time attestation verifies the initial firmware image. Our claim concerns a different interval: configuration changes after the verified boot. We compare the runtime record with the approved configuration and specify the interval for which records were available.*

Contributions: three or four bullets, each bound to a section and a result. Remove *We conduct extensive experiments*. Write instead: *We evaluate PLCGuard on three PLC families against the online-edit attacker of §3, detecting all 40 malicious uploads with no false alarm over a 30-day plant trace (§7.2).*

## 10. Threat model: delineate, do not defend

State the attacker's goal, capabilities, knowledge, and budget; the trusted computing base; and the exclusions, each with a reason grounded in reality. Write it as a definition, not an apology. The items are TM-1 to TM-8 in [threat-model-eval.md](./threat-model-eval.md).

**Before:** *We do not consider side channels, as they are out of scope. Our system may not defend against all attackers.*
**After:** *The attacker controls the home Wi-Fi network and any cloud-connected device in it, and knows HubShield's design and filtering rules. The hub's secure-boot chain and the TEE that holds HubShield's policy are trusted. Physical access to the hub is excluded: it changes the attacker from remote to resident, and a resident attacker can press the hub's reset button, which no software filter addresses.*

## 11. Evaluation: questions first, adaptive attacker before overhead

Open each subsection with the question it answers: *Can an attacker who knows the filter still hijack the agent?* Order follows the paper type in the skill file. For a defense: effectiveness including adaptive attacks, then overhead, then robustness and ablation, then deployment. Report the adaptive attacker's design, budget, and success curve, not only static attacks (AA-1 to AA-6).

Overhead must survive van der Kouwe's checks: name the platform and software versions, report the full benchmark suite or justify the subset, use the geometric mean for ratios, give variance, report memory and binary size as well as runtime, and give each individual overhead when comparing ratios of overheads (KOUWE-F4). As a separate writing practice, give absolute baseline measurements alongside percentages. KOUWE-B3 covers arithmetic: a rise from 5 s to 20 s is a 300% increase.

**Before:** *The overhead of PLCGuard is low (about 3%).*
**After:** *Across all 12 control programs in the benchmark set, PLCGuard raised the PLC scan cycle from 10.0 ms to 10.3 ms (geometric mean 3.1% overhead, maximum 5.4%, 100 runs each), and the monitor used 46 KB of the coprocessor's 256 KB RAM.*

## 12. Captions: takeaway first

The first sentence of a caption states what the reader should conclude. The second says how to read the figure.

**Before:** *Figure 6: Attack success rate versus distance.*
**After:** *Figure 6: The false-alarm rate falls below 5% on each of the three held-out devices. Each point represents 200 benign trials, and shaded bands show 95% confidence intervals.*

## 13. Two candidates and the finish

Where emphasis is a real choice (lead with the mechanism or with the risk), produce two candidates with the same meaning and let the PI choose. Then hand the unit to [grounded-review-and-polish](../../grounded-review-and-polish/SKILL.md). Review drives revision; the PI's `decided_by="pi"` decision accepts it.

## Paper-type contract adaptation

| Paper type | Reader question | Evidence and boundary |
|---|---|---|
| Attack | Under which assumptions does the claimed failure occur? | Specify observed effect, applicable setting, limitations, and disclosure status. |
| Measurement | What population does the sample represent? | State sampling frame, exclusions, missingness and uncertainty before interpreting prevalence. |
| SoK | What does the taxonomy reveal? | Tie each distinction to inclusion criteria, coding evidence and a counterexample. |
| Defense/System | Which property holds, and at what cost? | Pair scoped effectiveness with comparable baselines, resource use and assumptions. |

For related work, credit the closest result and specify where its scope ends. For a limitation or rebuttal, quote the bounded result and identify the question it leaves open. For disclosure, report verified dates and actions.
