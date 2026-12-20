# First-Reading Check

For Writer-managed revisions, use only the clean reader snapshot in the [revision handoff](./writer-handoff.md). A raw TeX or Markdown index can expose source comments to readers. The dispatch example below is for separately authorized review outside Writer V0.

Every other simulated reader in the [grounded review skill](../SKILL.md) is given the whole manuscript. A first-reading reader is given the text only up to a chosen point, in a fresh context with no tools, and reports what it cannot follow there. The check runs only when someone asks for it.

## What it tests

E7 asks whether a passage assumes what the reader lacks at this point. A reviewer who has read the later sections already holds the later definition, so that reviewer cannot answer reliably. A reader that stopped at the checkpoint can.

The answer is a model's reaction to a controlled prefix. It is not a human reading. A reader that raises nothing is weak evidence: this model, with this profile, did not stop. The check finds candidate defects. It does not clear a text.

Use it for:

- E7 and E4 questions: a term, abbreviation, or mechanism used before the reader has it, or a reference whose actor or target the reader cannot identify;
- the accessibility question of the NSF secondary reviewer in the [panel guide](./panel-pc-rebuttal.md): what can a reader restate after the first two pages?
- a cold check of an abstract or introduction before a panel simulation.

## Run it

The reader is called by [dispatch_reader.py](../vendor/review-academic-writing/scripts/dispatch_reader.py), a pinned copy from review-academic-writing. It sends the prefix to the model service you choose, so apply the controlled-material pre-check first. [first_reading.py](../scripts/first_reading.py) calls no model.

```bash
SUITE_DIR="${HOME}/.gemini/config/plugins/fu-research-suite"
PROJECT_DIR="/absolute/path/to/manuscript-project"
REVIEW="$SUITE_DIR/skills/grounded-review-and-polish"
RUN="$PROJECT_DIR/authoring-ir/reviews/first-reading-r1"
python3 "$REVIEW/scripts/first_reading.py" index --manuscript "$PROJECT_DIR/paper/intro.md" --out "$RUN/index.json"
python3 "$REVIEW/scripts/first_reading.py" plan --index "$RUN/index.json" --section-ends --out "$RUN/plan.json"
python3 "$REVIEW/vendor/review-academic-writing/scripts/dispatch_reader.py" prefix-batch --plan "$RUN/plan.json" --profile "$RUN/profile.json" --index "$RUN/index.json" --events "$RUN/events" --runtime codex --model MODEL
python3 "$REVIEW/scripts/first_reading.py" collect --index "$RUN/index.json" --events "$RUN/events" --manuscript "$PROJECT_DIR/paper/intro.md" --maker-tool claude_code --maker-model MAKER_MODEL --maker-family claude --out-findings "$RUN/findings.json" --out-receipts "$RUN/receipts"
```

1. `index` splits the source into blocks (runs of nonblank lines) and records a snapshot id. Every later file refers to that id. Edit the manuscript and you start again from `index`.
2. `plan` chooses where readers stop. Give one schedule:
   - `--section-ends` stops at the end of each section. It finds sections from Markdown headings. A LaTeX `\section` is not a Markdown heading, so on LaTeX source it gives one checkpoint at the end of the text. Use one of the other two schedules there.
   - `--after-words N` stops at the end of the block that holds word N. Count the words on the first two pages of the PDF and pass that number.
   - `--through-block B0007` stops at the end of a block you name. Block ids are in `index.json`.
3. `prefix-batch` calls one reader per checkpoint and keeps every prompt and answer under `events/`. Choose `--runtime claude`, `codex`, or `http` (with `--config`). A rerun calls only the readers that have not passed.
4. `collect` writes `findings.json`, `findings.cannot-place.json`, and one receipt per checkpoint. It replaces no file.

## The model and the profile

The model is the PI's choice. The claude and codex runtimes refuse to run without `--model`. Pick a reader from a different model family than the Maker's. The receipt records both families, and it takes the reader's model from what the runtime reported back. The codex runtime reports none, so its receipts say `unknown` and cannot count as a cross-family check.

Copy [reader-profile.json](../vendor/review-academic-writing/assets/reader-profile.json) to `profile.json` and fill it from the Authoring IR's `reader:` line or from the venue or funder persona. Describe what this reader knows before opening the manuscript. Keep out everything the later text supplies: its terms, its contribution list, its results.

## Fencing

The reader receives the prompt, the profile, and the prefix. It receives no Authoring IR, no RKA record, no earlier finding, and no other reader's answer. This is the fencing rule of the panel guide, enforced by what the packet contains. The claude runtime runs with tools disabled, the codex runtime rejects a call in which the model ran a command, and the http runtime sends one bare request. None of these is an operating-system sandbox.

## What the coordinator does next

The findings are drafts. `collect` fills the mechanical fields and leaves the judgment open.

- `category` is `EXPR-E7` for a missing prerequisite or a retrieval burden, `EXPR-E4` for an ambiguous reference, and `OTHER` otherwise.
- `responsible_layer` is a starting value taken from the reader's category. Revise it when you route the finding.
- `severity` is `MAJOR` or `MINOR`. It is never `CRITICAL`: a prefix reader cannot establish that a scientific claim is misstated.
- `exact_quote` is the reader's quote. When that quote occurs more than once in the manuscript, `collect` widens it by whole words until it occurs once, and `location` keeps the reader's own words.
- `repair_options` holds one placeholder that says no repair was assessed.

For each finding, read the later text. If the answer appears there, decide whether a first reader needs it earlier. When they do, the finding usually belongs to `discourse`: move or surface the answer. Add the smallest repair, or set `disposition: "no_change"`. Then adjudicate as the panel guide describes. Entries in `findings.cannot-place.json` are leads, not findings.

Run [validate_findings.py](../scripts/validate_findings.py) with `--manuscript` on the findings file. Check each receipt with [validate_review_receipt.py](../../research-orchestrator/scripts/validate_review_receipt.py), described in the [receipt guide](../../research-orchestrator/references/review-receipts.md). A reader that failed or was left out has a `not_assessed` receipt that names the next action.

## Test a paragraph contract

A [Paragraph Contract](../../research-orchestrator/references/authoring-ir-guide.md) says what the reader holds when a paragraph starts and what they leave with. A reader stopped just before the paragraph tests the first; a reader stopped at its end tests the second.

This check stays optional. On the invented text in the repository's `evals/`, one model's readers raised about thirty items per pass on a text in which every contract holds, most of them cannot-place entries. They raised about three times as many when five contracts were broken, and the broken ones were among them. So the check finds a broken contract, but it does not tell you by itself which items point at one. Use it on the few paragraphs whose contracts you doubt, and read the contract sheet.

Write a map file that names the index block of each contract's paragraph: `{"eval-p1": "B0012"}`. Then replace the `plan` and `collect` commands above:

```bash
python3 "$REVIEW/scripts/first_reading.py" plan --index "$RUN/index.json" --contracts "$PROJECT_DIR/authoring-ir/contracts" --map "$RUN/map.json" --out "$RUN/plan.json"
python3 "$REVIEW/scripts/first_reading.py" collect --index "$RUN/index.json" --events "$RUN/events" --manuscript "$PROJECT_DIR/paper/intro.md" --maker-tool claude_code --maker-model MAKER_MODEL --maker-family claude --out-findings "$RUN/findings.json" --out-receipts "$RUN/receipts" --plan "$RUN/plan.json" --contracts "$PROJECT_DIR/authoring-ir/contracts"
```

`--contracts` takes the contracts directory or a `bundle.json` whose `contracts` is a list of contract records. Only `approved` contracts are used unless you add `--include-unapproved`. `plan` reports the contracts it used and skipped. A paragraph in the first block gets no entry checkpoint. Where one paragraph's exit is the next one's entry, one reader serves both.

The reader never sees a contract. `collect` also writes `findings.contract-sheet.json`: per contract, its `entry_knowledge`, `reader_question`, `takeaway`, and `hand_off` beside the reader's `understanding`, `cannot_place` entries, and finding ids at entry and at exit. Findings raised there carry `basis_id` `contract:<id>@v<version>:<entry|exit>`.

The script fills no verdict. Compare each pair yourself and set `comparison`. A reader who lacks the entry knowledge usually sends work back to Loop B: the Spine or an earlier paragraph's hand-off. Record the mismatch as a `discourse` finding whose `basis_id` is the contract.
