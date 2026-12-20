# Revise an existing manuscript from existing materials

For Writer-managed revisions, follow the [revision handoff](./writer-handoff.md) first. Use only the candidate route below. The standalone split example requires a recorded intent remap in Writer. Keep the raw fidelity report even when you also supply a plan.

Start with the author's current manuscript, including uncommitted coauthor edits. Identify its version, the relevant section and neighbors, the new materials, and which decisions the PI has approved. A newer slide deck may explain the intended mechanism without establishing a new experimental result or authorizing a different layout. For one pasted sentence, do the same work inline.

**Default: local revision.** Preserve the surrounding paragraphs, section structure, established terms, collaborator-reviewed figure style and manually edited sentences. Match each proposed change to an original span and a particular source passage, figure panel, table cell or explicit PI instruction. Classify what that material actually establishes. Keep planned work prospective, exact denominators attached, and design goals separate from measurements. If the sources agree with existing wording, leave it in place.

1. **Inventory.** Identify the authoritative manuscript and evidence revision for this pass. If the latest deck, code and draft differ, write down the discrepancy and select the authority appropriate to the question. A measured value comes from the data; a PI choice about framing comes from the PI. An old example supplies neither by itself.
2. **Map and edit.** Keep a private map: target span → cited source/locator → fact or intent that changed → smallest sufficient repair. Work on what the supplied material supports, parking just the unresolved proposition. Show before/after or a local diff by default; if the user asks for just the revised text, return that text. Read the result between the original neighboring sentences to check flow. Keep explanations, evidence IDs and verification logs outside the clean prose.
3. **When local editing stops working.** If the old paragraph's premise, reader path, or collaborator commitment has changed, show [two small comparable options](../../research-orchestrator/references/pi-choice.md) before restructuring: a local correction and a short alternative argument skeleton using the same facts. Explain which problem each solves and what would need re-review. If the PI already specified a reorganization, implement that scope directly. An approved local repair does not authorize a global rewrite.
4. **Validate and hand back.** Check quantities, qualifiers, citations and references; explain any intentional changes to protected quantities via a `revision.json` plan passed to `verify_prose_fidelity.py diff --revision-plan`. Check affected cross-references and the final rendered page when layout is at stake. For local revisions, the Coordinator handles single-sentence evidenced updates directly; escalate to a Cross-Family Checker only at the three high-leverage gates (decisive paper claims, proposal cold read, rendered figure audit) using a stripped [RKA handoff](../../research-orchestrator/references/rka-3.1-playbook.md#lightweight-handoff-between-agents).

### Text-file candidates

The [preview tool](../scripts/preview_revision.py) can build local TeX/Markdown candidates without touching originals. Stage the authorized sources and target files under one directory. Use exact UTF-8 spans (including existing line endings); use surrounding text to disambiguate a repeated sentence. Compute each SHA-256 from the actual file bytes. For PDFs and slide decks also give a human-readable page, panel or source anchor. The hash identifies the source bytes; the editor and reviewer verify that its content supports the change.

```json
{
  "version": 1,
  "sources": {
    "S1": {"path": "slides/approved-notes.txt", "sha256": "<actual source SHA-256>", "locator": "slide 6, delivery evidence"}
  },
  "targets": [{
    "path": "paper/intro.tex", "base_sha256": "<actual manuscript SHA-256>",
    "edits": [{
      "old": "The receipt confirms that work finished.",
      "new": "The receipt confirms delivery. Completion remains unverified.",
      "source_ids": ["S1"]
    }]
  }]
}
```

```sh
python3 "$SUITE_DIR/skills/grounded-review-and-polish/scripts/preview_revision.py" revision.json --root packet --candidate-dir candidate-r2
# Standalone only, after approval. Each file is swapped separately.
python3 "$SUITE_DIR/skills/grounded-review-and-polish/scripts/preview_revision.py" revision.json --root packet --apply
# Compare declared and undeclared changes. A declaration alone cannot verify support.
python3 "$SUITE_DIR/skills/grounded-review-and-polish/scripts/verify_prose_fidelity.py" diff --before before.tex --after after.tex --revision-plan revision.json --json
```

With `--candidate-dir`, the new directory contains just the changed files at their relative paths for comparison or overlay; `--apply` (mutually exclusive with `--candidate-dir`) atomically swaps the approved target files in place only if every source and target SHA-256 still matches. The CLI also prints a unified diff. Exit 1 means a stale revision or ambiguous/overlapping span. Re-read the live material, preserve intervening coauthor edits, and remake only the affected plan. Exit 2 covers invalid inputs or an occupied output path. Before applying an authorized change, recheck the live target and source hashes. A request for preview permits a preview only.

For Word or other native documents, work in a copy or a tracked-changes session with paragraph anchors and verify the rendered document. For Overleaf, follow the project's established sync policy. The text-file tool does not interpret DOCX, PDF or project histories.
