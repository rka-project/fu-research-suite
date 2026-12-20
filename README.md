# Fu Research & Authoring Suite

An Antigravity plugin for PI-led systems research, academic writing and scientific figures. It works with [RKA Core](https://github.com/rka-project/rka-core), and follows the authoring principles of [RKA Writer](https://github.com/rka-project/rka-writer).

For a Writer-managed manuscript, follow the [revision handoff](fu-research-suite/skills/grounded-review-and-polish/references/writer-handoff.md) before using the standalone workflows below. Proposal Desk tracks requests. Writer owns admission and author decisions. The Suite contributes domain guidance, exact local previews and checks. Independent reader findings come from review-academic-writing. The shared envelope is proposed. The existing preview CLI works today with native `revision.json` plans.

When a consequential choice is open, the suite shows two small samples based on the same material: two opening sentences for a paper, two argument outlines for a proposal, or two wireframes for a figure. It compares what each gains and costs, recommends one, and waits for the PI before substantial production. Approved prose and specified small edits proceed directly.

At a cross-agent handoff, the coordinator records the bounded claim, evidence location, open question and artifact revision in RKA. The next agent gets the project and journal IDs. Drafts and routine sentence edits stay in the manuscript workspace. Reviewers can check a frozen claim, recompute a metric or inspect the actual figure render, and the coordinator links material findings back to the handoff.

### Revise an existing draft

Bring the current manuscript and the approved materials that changed. The editor maps each relevant source passage to an existing span, preserves neighboring prose and collaborator edits, and returns a patch or a separate candidate. For substantive restructuring the PI first sees both a local fix and a short alternative outline. The [revision workflow](fu-research-suite/skills/grounded-review-and-polish/references/revise-existing-manuscript.md) includes a version-checked TeX/Markdown preview CLI.

## Install

From a clone of this repository, copy the `fu-research-suite/` directory into your Antigravity global plugins directory. For a fresh macOS installation:

```sh
mkdir -p "$HOME/.gemini/config/plugins"
cp -R fu-research-suite "$HOME/.gemini/config/plugins/"
```

For an upgrade, first move the previously installed plugin to a backup directory outside the discovery path, then copy the new one in its place. The local figure/search and validation scripts use Python's standard library. The optional [first-reading check](fu-research-suite/skills/grounded-review-and-polish/references/first-reading-check.md) shows a reader the manuscript only up to a chosen point; its `first_reading.py` plans the checkpoints and writes findings and review receipts, and a pinned copy of the reader scripts from [review-academic-writing](https://github.com/rka-project/review-academic-writing) calls the model you name. The page check in the [figure guide](fu-research-suite/skills/syssec-paper-guide/references/figure-production.md) shows a checker the rendered pages of a compiled PDF; its `page_check.py` writes the observations and review receipts, and uses poppler's `pdftoppm` when it is installed; run it whenever a compiled draft exists. The figure search reads a 324-record index by default, and `fig1_search.py --gallery` adds a metadata-only index of 3,449 figures from [topconf-paper-figure-gallery](https://github.com/qwdwqfwq/topconf-paper-figure-gallery/tree/bf42ab854620603a6c92f43aee032efe0f346994). RKA handoffs need a configured RKA Core 3.1 MCP connection. External Codex or Claude calls require access to the selected client.

## What is here

| Path | Contents |
|---|---|
| [fu-research-suite/](fu-research-suite/) | Installable plugin, four skills, shared rules, validators and references |
| [tests/](tests/) | Offline compatibility and behavioral regressions for the shipped files |
| [integration/sparse_handoff.py](integration/sparse_handoff.py) | Optional RKA Core integration rehearsal using a disposable database and separate deterministic worker processes |
| [evals/](evals/) | Planted-defect sets for the page check and the contract reading check, with the harness that runs and scores them; results stay local |

Run `python3 tests/test_suite.py` from the repository root. To run the optional integration rehearsal, use the interpreter of an installed RKA Core 3.1.0 environment: `python -B integration/sparse_handoff.py`. It uses the real Core MCP handlers and SQLite in a temporary project and disables network access.

[Plugin guide](fu-research-suite/README.md) · [Copyright, credits, and third-party terms](fu-research-suite/NOTICE.md)
