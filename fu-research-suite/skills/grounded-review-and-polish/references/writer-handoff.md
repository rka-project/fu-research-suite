# Manuscript revisions managed by RKA Writer

Use this path when the project designates Writer as the authority for a manuscript.
It overrides the Suite's standalone authoring, direct polish, style and dispatch
instructions for that manuscript. Standalone projects can still use the
[local IR](../../research-orchestrator/references/authoring-ir-guide.md) and
[existing revision workflow](./revise-existing-manuscript.md).

**Design status.** The proposed exchange is defined in
`rka-project/rka-writer:docs/contracts/revision-handoff-v1/README.md` and its
`handoff.schema.json`. The Suite's current scripts operate on native files.
They neither parse the exchange nor enforce Writer admission. A coordinator
must check those bindings separately. V0 makes no model calls.

## Who decides

- Proposal Desk groups collaborator requests, tracks who can resolve them and
  records delivery. A `request` can lead to clarification or no change.
- RKA Core supplies research records and scope versions. A collaborator's
  request cannot establish a scientific result.
- Writer binds researcher decisions to the actual manuscript revision. Use
  its read-only record, projected term locks and single line of style guidance.
  Return missing evidence, conflicting instructions and changed dependencies
  to Writer. Preserve intervening human edits. Never update a second IR.
- The Suite supplies domain guidance, makes local candidates and reports
  checks. Independent review belongs to review-academic-writing. Writer keeps
  the author's disposition in the paper's review ledger. Git or Overleaf
  establishes which text actually landed.

## From admission to preview

1. Check `schema_version` (`rka.revision-handoff/1`), `kind`, `producer` and
   message `id`. Resolve `parents` as message IDs. Match `project_id`,
   `paper_id`, `round_id`, `base_revision` and `manifest_sha256` to the active
   workspace and frozen inputs. Use the optional `core_project_id` for Core
   access only. Reject a reused ID with different contents.
2. Resolve `payload.record` and `payload.bindings` in Writer's `admission` against
   the approved intent versions. Confirm scope, evidence uses, protected spans and
   terms. The writer works one admitted intent per sentence, even if several
   edits share a preview. Every split or merge needs Writer's remap and lineage.
   Meaning changes require an explicit researcher decision. With missing,
   stale or ambiguous authority, inspect the affected text only. Do not
   substitute a legacy span, a free-text approval reference or a section grant.
3. For the supplied replacements, prepare the existing
   [`revision.json` v1 plan](./revise-existing-manuscript.md#text-file-candidates).
   Keep `version: 1`, the `sources` map keyed by source ID with `path`, `sha256`
   and `locator`, and `targets` with `path`, `base_sha256` and `edits`. Each edit
   keeps `old`, `new` and `source_ids`. Use packet-relative paths, exact UTF-8
   spans and SHA-256 of the original bytes. Keep evidence IDs distinct from
   feedback and intent IDs. Admission defines the allowed meaning. A concrete
   plan and its resulting text still need review. Match the SHA-256 of the
   entire UTF-8 `old` span. Keep bytes outside the half-open interval
   `[editable_start, editable_end)` inside it unchanged.
4. Use a fresh private output directory. Run the current preview tool on the
   frozen packet. Only after it succeeds, repeat the raw comparison for each
   changed file.

```sh
TOOLS="$SUITE_DIR/skills/grounded-review-and-polish/scripts"
python3 "$TOOLS/preview_revision.py" revision.json --root packet --candidate-dir candidate > changes.diff || exit "$?"
python3 "$TOOLS/verify_prose_fidelity.py" diff --before packet/main.tex --after candidate/main.tex --term-locks term_locks.json --json > raw-main.json
```

Preview validates source and target hashes, rejects missing, ambiguous or
overlapping spans and writes only changed files. Never use `--apply` here.
On a stale base, preserve the newer text and request fresh bindings. On any
preview failure, discard the attempted output from consideration.

5. Return a `preview` linked to the admission. In `edits`, associate every
   packet-relative target and zero-based edit index with its exact intent
   versions. Match the replayed files and diff. Each entry below is one
   local file reference `{path, sha256}`. Hash the exact artifact bytes.

| Payload entry | Artifact |
|---|---|
| `plan` | Native `revision.json` used for this preview |
| `candidate_manifest` | Manifest identifying the output files and their hashes |
| `diff` | Unified diff against the recorded base |
| `raw_checks` | One file collecting the original checks, including failures and unassessed coverage |

## What a check can establish

Keep the unfiltered report. A second `diff --revision-plan` pass may downgrade
a declared change from CRITICAL to INFO without verifying the plan's hashes.
For example, changing “below 12 ms” to “12 ms” still changes the claim.
Even a clean raw comparison can miss a change from planned to completed work.
Return unresolved meaning and unknown axes for review. Use the existing
[seven-axis report](../../../resources/change_report_7axis.json) and
[review receipts](../../research-orchestrator/references/review-receipts.md)
as supporting records. A successful command never grants acceptance.

Writer checks intent comments on private source. The Suite's TeX lint strips
comments while the first-reading index can retain them. For a separately
authorized independent review, index only Writer's clean reader snapshot.
Keep the private source map, evidence, decisions and earlier findings out of
the blind packet. Map reader anchors back through Writer's exact revision
mapping. A normalized reader offset cannot serve as a source byte offset.
Keep ambiguous matches pending.

Read the actual `review` verdict, coverage and exclusions before returning to
Writer for `disposition`. A completed audit may report changed or undetermined
meaning. Neither a preview nor a review authorizes a shared edit, a Core
write or a `delivery` message claiming the revision was applied.
