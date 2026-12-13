# Independent review receipts

Use a receipt when requesting or relying on an external check of a named target. Inline polish can return its ordinary local diff. Store one JSON file per attempted review in local Authoring IR (for example `authoring-ir/reviews/F-014-attempt-1.json`). A retry gets a new filename. Keep the receipt alongside the author's private decision and the adjudication log; send the reviewer only the task card and allowed snapshot. Cite existing finding and RKA IDs by reference. The receipt describes work on an artifact and grants no permission to change the artifact.

## Prepare the packet

Give each checker one target, the revision or hash of all inputs it depends on, a role, the question to resolve, allowed source access and an acceptance criterion. Record the primary author's judgement privately before dispatch. A scientific checker may see the claim it must assess; a numeric checker first gets the data and metric definition without the primary script/result. A fresh panel reader receives the submission snapshot and public call. A visual checker must actually inspect a rendered figure at its intended publication size. A new session with shared author reasoning uses `first_pass: "shared"`. Use `isolated` only for a fresh context with earlier verdicts, private author arguments and historical review comments excluded from the first decision. Track scientist-authored, PI-approved meaning separately from the identity of the agent that produced the particular target revision.

## Complete the receipt

The [schema](../../../resources/review_receipt_v1.json) is version 1. Distinguish the requested tool/model from the actual reviewer on its returned envelope. Use an exact requested model ID when pinned, or JSON null when the service chooses. Record `actual_model: "unknown"` if a reviewer ran but its model was undisclosed; never fill in the request as evidence that it ran. Record `maker_family` for the reviewed artifact and `reviewer_family` for the actual reviewer using `gpt`, `claude`, `gemini`, `other` or `unknown`. Identity comes from observed provenance. Different tools hosting the same family and unidentified models cannot satisfy the cross-family check. A fresh Claude reader of Claude-authored prose can return useful panel feedback.

One row in `evidence_checked` gives the inspection method, an exact locator, and what the reviewer actually found. Use `source_read` for a citation or call clause, `recomputed` for an independent calculation, `render_read` for the viewed final export and `document_read` for direct reading of the named submission or application materials. For a numerical discrepancy record data revision, row selection, denominator, unit and the reproduced value in the locator/result. Record an inspected abstract with the abstract locator; when the question requires a full-text table, the conclusion remains `insufficient_evidence`. Reading SVG source or a caption does not qualify as `render_read`.

A successful process may leave a scientific question unresolved. `supported` affirms the exact scoped proposition, `bounded` identifies the smaller supported scope in `scope_limit`, and `contradicted` identifies concrete conflicting evidence. `insufficient_evidence` and `not_assessed` require a reason and a specific next action. These receipts help schedule missing work and remain valid records. For a quota failure before review, use `run_status: "unavailable"`, null actual tool and model, `unknown` reviewer family/first pass, empty evidence, and `not_assessed`. Use `partial` for an interrupted review that produced some evidence and still needs completion. Local work may continue on approved targets. If a substitute runs, preserve the unavailable attempt and record another receipt with the actual substitute. A model ID differing from the pinned literal request is reported explicitly; resolve aliases from the envelope without guessing.

The following example uses synthetic input. The primary model requested a check of a central latency claim. The reviewer could open the abstract but did not find the table.

```json
{
  "schema_version": 1,
  "target": "paper/Results/S2",
  "input_revision": "paper-r12+references-r3",
  "role": "citation_checker",
  "requested_tool": "claude_code",
  "requested_model": null,
  "actual_tool": "claude_code",
  "actual_model": "claude-opus-5-5",
  "maker_family": "gpt",
  "reviewer_family": "claude",
  "first_pass": "isolated",
  "run_status": "completed",
  "evidence_checked": [
    {"kind": "source_read", "locator": "fixture.pdf p1, Abstract", "result": "Names the latency metric but gives no estimate."}
  ],
  "verdict": "insufficient_evidence",
  "reason": "The full-text table for the quoted estimate was unavailable.",
  "next_action": "Retrieve the approved full text and check Table 2.",
  "finding_ids": ["F-014"]
}
```

## Check and reconcile

Use the [read-only receipt validator](../scripts/validate_review_receipt.py). For a current decision, explicitly compare the intended target, exact composite revision, and role. Without these arguments, the CLI only checks the historical receipt. A pass on recorded structure cannot prove that a source was opened, data were recalculated or a model ran. Inspect the referenced locator/outputs and actual session or envelope before accepting a material conclusion.

```bash
SUITE_DIR="${HOME}/.gemini/config/plugins/fu-research-suite"
python3 "$SUITE_DIR/skills/research-orchestrator/scripts/validate_review_receipt.py" \
  authoring-ir/reviews/F-014-attempt-1.json --target paper/Results/S2 \
  --input-revision paper-r12+references-r3 --role citation_checker --json
```

For a required independent check add `--require-independent`. This requires a completed, isolated cross-family review with an observed reviewer model and a decisive verdict grounded in the role's evidence. The validator maps recognizable provider prefixes (`gpt`/`o1`/`o3`/`o4`/`codex`/`astra`/`chatgpt`, `claude`/`opus`/`sonnet`/`haiku`/`fable`, `gemini`) to their family so alias IDs cannot spoof `reviewer_family`. For `visual_checker` (`render_read`), decisive verdicts must include a concrete render locator (file extension, `sha256:`, page, or panel) and descriptive pixel/legend findings rather than bare `"Looks good"` or `"LGTM"` stamps. A contradiction satisfies the fact that the independent review happened; it is a finding to resolve. The JSON output grades the check in `independence`. `confirmed` is the case above. `unconfirmed` means the reviewer ran on a tool whose stock backend serves one model family (`codex`, `claude_code`), the request pinned a model of that family, and the runtime did not report the model it used, so the receipt keeps `actual_model: "unknown"` and `reviewer_family: "unknown"`. Codex run with `--ephemeral` is this case: it leaves no session record to read the model from, and that is the price of leaving no copy of the manuscript behind. `--require-independent` rejects an `unconfirmed` check unless `--allow-unconfirmed-model` is also given; report the grade wherever the check is cited. Every other receipt is `none`. Add `--require-supported` when only full support for the current target is acceptable. JSON output reports schema/semantic validity, observed route, recorded verdict, matches against supplied context, and the results of the requested gates. Exit 0 means the requested checks passed, 1 is an invalid receipt or failed gate, and 2 is an input/usage error.

On a disagreement, keep each first decision and inspect the conflicting sources. Link an optional `disposition` (action, reason, affected_revision and pi_decision) plus existing `finding_ids` or `rka_refs`. A previously approved scope narrowing, typo, restored qualifier or mislabeled unit can go straight to a local patch. Refer changes in research meaning, commitments or submission authority to the PI. Revalidate only affected targets after a revision. Keep old receipts attached to the old input.

For a formal mission, record actual research evidence and execution audits in RKA using the existing [RKA playbook](./rka-3.1-playbook.md). RKA's `independent` compares registered tool identities. The receipt separately describes model family, first-pass material and checks performed. The v1.1 finding and executor schemas remain the transport contracts for their respective operations. Manuscript text and reviewer debates stay out of Core notes. Partial or blocked work uses a progress note, status update or checkpoint; reserve `submit_report` for verified closure.
