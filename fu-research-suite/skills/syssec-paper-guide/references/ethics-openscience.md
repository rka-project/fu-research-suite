# Ethics, Disclosure, and Open Science

Use this reference at stage T4, and earlier whenever a study touches people, devices owned by others, or an unpatched vulnerability. Ethics work starts before the experiment, not when the appendix is due: an IRB determination or a vendor notification cannot be backdated.

Venue rules change every cycle. Each venue file starts with a `cfp_override_rule`; read the live CFP before deciding page counts, whether appendices count against the limit, what questions the ethics section must answer, and how anonymous artifact links work. Venue files: [S&P](../../../resources/venues/sp.yaml), [USENIX Security](../../../resources/venues/usenix.yaml), [CCS](../../../resources/venues/ccs.yaml), [NDSS](../../../resources/venues/ndss.yaml), [ICLR](../../../resources/venues/iclr.yaml), [NeurIPS](../../../resources/venues/neurips.yaml).

## The four Menlo principles, applied

The Menlo Report adapts the Belmont principles to research on information and communication technology. Use its four principles as the skeleton of the ethics analysis.

| Principle | Question to answer in the paper | IoT/CPS example |
|---|---|---|
| Respect for persons | Whose data, devices, or behavior does the study touch, and did they agree, or why was consent impracticable and how was that handled? | A measurement of exposed smart cameras collects banner metadata only and never opens a video stream |
| Beneficence | What harms could the study cause, to whom, how likely, and what mitigations lowered them? Do the benefits justify the remaining risk? | Laser-injection experiments on a car's LiDAR run on a closed track with the vehicle on rollers |
| Justice | Who bears the risk and who benefits? Are any groups singled out or excluded without reason? | A smart-lock study recruits renters as well as owners, since renters cannot change the lock |
| Respect for law and public interest | Which laws, terms of service, and contracts apply, and how is the work transparent and accountable? | Firmware is extracted only from devices the lab bought; no license key is bypassed on a third party's device |

Write the analysis as a list of stakeholders first (device owners, bystanders, vendors, platform operators, the public), then the harms and mitigations for each. A paragraph that says "we followed ethical guidelines" answers none of the four questions.

## Human subjects and IRB

- Anything that involves interaction with people, their identifiable data, or their behavior (user studies, surveys, crowdsourced labeling of personal data, traffic traces from real homes) needs an IRB determination before data collection. "Exempt" is a determination the IRB makes, not the authors.
- Report the determination and the protocol number in the camera-ready version (keep it anonymous at submission if the venue requires), consent procedure, compensation, data retention and deletion, and how identifiable data was minimized.
- Studies without human subjects still need a sentence saying so, and why, when the work touches deployed systems.
- Deception studies (phishing, social engineering) need explicit IRB approval for the deception and a debriefing plan.

Record the IRB determination as a journal note in RKA and cite it from the T4 decision, so the appendix and the evidence trail agree.

## Responsible disclosure workflow

Use the PI’s contemporaneous records to identify the authorized scope of the study, observations, affected versions, vendor notifications and responses, fixes and remaining restrictions on public release. Separate verified events from planned notifications. A new notification or an external disclosure is a separate PI decision. Cite the disclosure timeline and any assigned identifiers that can be shared.

## USENIX Security appendices and their analogues elsewhere

USENIX Security 2027 requires the Open Science appendix and strongly encourages an Ethics Considerations / Ethical Considerations appendix. At acceptance, shareable artifacts undergo mandatory availability verification; use stable archival hosting such as Zenodo for the Artifacts Available badge. A bare GitHub repository is insufficient.

At S&P 2027 complete Ethics Considerations in HotCRP at registration, plus the Generative AI usage field when applicable; prepare the camera-ready ethics section. CCS 2026 requires an Open Science appendix and an Ethical Considerations appendix when concerns exist. At NDSS 2027 address applicable risks; a standalone ethics section is optional. ICLR 2027 encourages ethics and reproducibility statements and requires an AI use statement. NeurIPS 2026 requires the Paper Checklist.

At T0 read the profile's cycle and disclosure rule. At T4 draft the actual disclosure for its destination. USENIX Cycle 2 uses the HotCRP AI Usage Statement. CCS distinguishes light editing from substantial generation. NDSS exempts routine copyediting. The NeurIPS checklist addresses methodological LLM use.

**Ethics Considerations, recommended structure:**

1. Stakeholders and what the study does to each.
2. Harms and mitigations, organized by the four principles.
3. IRB status, or why none was needed.
4. Disclosure timeline and vendor responses.
5. Decision to publish: why the benefits outweigh the residual risk, and what was withheld.

**Before:** *All experiments were conducted ethically and responsibly.*
**After (illustrative):** *We used recordings from devices owned by the lab. Our analysis retained event counts and excluded personal recordings. The two vendors received the findings on 3 March. One confirmed a fix within 60 days, while the second had not responded at the time of writing.*

**Open Science, recommended structure:** list each artifact (code, data, firmware images, testbed configuration, trained models), where it is available (an anonymous link at submission), and for anything withheld, the reason (unpatched vulnerability, personal data, third-party license). Promise only what will actually be released.

## Consistency checks before submission

- Account for relevant devices, data and participants in the applicable ethics discussion.
- For an empirical artifact link its observation_id (obs_...) to the exact bytes with add_evidence_locator; cite nonexperimental resources directly.
- The disclosure dates in the paper match the journal entries.
- Any statement about AI use in writing or experiments matches the venue's current policy and the lab's actual practice.

## Artifact evaluation checklist

Artifact evaluation is a separate track after acceptance for most security venues. Badge names differ by venue (USENIX and NDSS use Available, Functional, Reproduced; ACM venues such as CCS use their own badge set), so read the venue file and current call.

- [ ] Permanent public location with a DOI or archived release for the Available badge.
- [ ] README with hardware and software requirements, expected run time per experiment, and a "kick the tires" test that finishes in under an hour.
- [ ] For shareable measurements, map each figure or table to its data, analysis command, expected output and run time. For sensitive work, supply safe aggregate data or explain the access limits.
- [ ] For hardware-dependent studies, identify shareable recorded traces and the limits of offline reanalysis.
- [ ] Pinned versions (container image or lock file), and fixed seeds where randomness matters.
- [ ] Results from the artifact match the camera-ready numbers. Rerun before submitting and diff the outputs.
- [ ] Nothing that the disclosure embargo covers.

Each artifact script should cite the RKA run id that produced the paper's number, so the evaluator's result can be compared with the recorded observation.

For overall stage order and the gate that admits appendix text for drafting, see the skill file's T4 step and [prose-craft-syssec.md](./prose-craft-syssec.md).
