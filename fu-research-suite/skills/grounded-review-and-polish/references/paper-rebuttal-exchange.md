# Paper and rebuttal handoff

Use this handoff when a section is ready to draft, an important assertion needs an independent check, or the PI requests review. A local copyedit can proceed from the supplied sentence.

## Freeze the question

Codex names the section, manuscript revision, protected wording, approved claim and scope versions, evidence locations and criteria for acceptance. Claude Code proposes alternative reader paths only when the choice affects what readers will take away. Once the PI has selected the meaning and target, Claude Code writes the paragraph or response. A sentence that only describes a planned method stays prospective. Its approved mechanics are sufficient to draft it.

Return the prose or a small diff with its base revision. Identify the evidence for abstract claims, quantitative results, citations and comparisons. Preserve the author's first assessment separately. For example, record what population the author thinks Table 2 covers before inviting a second interpretation.

## Give each reviewer the materials its task requires

| Reviewer task | Input at first judgment | Return |
|---|---|---|
| Check a citation | Exact manuscript sentence and qualifier, bibliographic identity and permitted source material. Withhold the author's support verdict and other reviews. | Page, table, row or passage inspected, the conditions it actually supports, and any part of the sentence outside them. If only an abstract is available, name the missing table or primary source. |
| Recompute a number | Frozen data, metric definition, filters, grouping, exclusions, baseline and interval method. Withhold the author's output table and analysis script for the first pass. | Independent calculation with numerator, denominator, unit and scope. Compare with the draft only after recording the result. Check aggregation and weighting before proposing a new value. |
| Read as a reviewer | The version to be submitted and public call or venue guidance. | A one-sentence restatement of the contribution, the most consequential reader question, and its manuscript location. |
| Respond to a real review | Original reviewer question and ID, submitted version, permitted response format and available evidence. | Direct answer with section or table location. Separate evidence in the submitted paper, new verified results, and work that remains proposed. Retain reviewer IDs when combining overlapping objections. |

Claude Code ordinarily writes and a fresh Codex session checks decisive evidence. Swap the two for Codex-authored prose. A coordinator that has already seen the earlier verdict gives the checker a cropped export and a fresh session. For a novelty claim, permit an independent search for a counterexample when sources are available. If both reviewers could only read the same abstract, report that shared limitation.

Recomputing a statistic from the frozen dataset to check a specified sentence is part of that named review. Keep it with its target and evidence receipt. Quick-EDA serves an open exploratory question. Rechecking prior evidence alone needs no new RKA experiment or mission. If resolving the question requires new data, a new protocol or a changed claim, surface that choice to the PI.

## Resolve the disagreement

For an illustration, suppose an approved result concerns two models of thermostat. A draft says “across all home devices.” Check the study population in the frozen table. Return a patch to restore “on the two thermostat models tested,” with the locator. No new PI decision is needed to propose that correction. If the PI wants to generalize across device classes, bring the evidence gap and consequences to the PI. An abstract describing the study in broad terms cannot settle the table's population.

For a replacement paragraph, include the existing seven-axis change report with the patch and check it against the [change-report schema](../../../resources/change_report_7axis.json). Compare the original and proposed spans. A review receipt records what the checker inspected; the change report records how the repair changes meaning. Protect accepted text and recheck the base revision before applying a selected patch. When reviewers prefer different sentence orders, compare their restatements to the approved paragraph intent. Preserve the author's wording when both orders work. Ask the PI when a proposed edit changes the contribution, measured outcome, venue commitment or scope of promised work.

For a substantive external check, attach the [review receipt](../../research-orchestrator/references/review-receipts.md) to the local authoring record. Record what the reviewer actually read, recomputed or could not access, and link any [finding](../../../resources/finding_schema.json). Keep an unavailable reviewer or same-family fallback visible. Continue approved drafting and local checks while its dependent claim awaits verification. Use the [panel guide](./panel-pc-rebuttal.md) for simulations and the response form.

When the PI asks only for prose, return the requested unit in that format and keep the review record local. If the author value and data appeared in one input, describe the check as a recomputation with the value visible. Claim a blind first pass only when a sealed result predates access to the author value.
