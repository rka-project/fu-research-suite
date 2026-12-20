# Fu Research & Authoring Suite

`fu-research-suite` is an Antigravity plugin for the Chenglong Fu Lab at UNC Charlotte (cybersecurity, IoT/CPS security, AI for security). It connects three activities that usually drift apart:

1. **Research orchestration.** Experiments, missions, and evidence are tracked in RKA Core 3.1.0. Heavy work goes to Codex CLI or Claude Code as headless executors.
2. **Semantic convergence.** Before realizing new manuscript or proposal prose, the PI and the agent settle what the work claims, how a reader will follow it, and which terms are fixed.
3. **Prose realization and grounded review.** Once a unit is admitted, the agent writes complete, high-craft prose. Review is anchored to exact spans and evidence, and every change reports what it did to meaning.

The design follows the RKA Writer framework (researcher-owned meaning, three decision loops, no silent rewrites) and adapts it to systems security papers (IEEE S&P, USENIX Security, CCS, NDSS, and security work at ICLR or NeurIPS) and to NSF CISE, SaTC, CAREER, and DARPA proposals.

**Writer-managed manuscripts.** The [revision handoff](./skills/grounded-review-and-polish/references/writer-handoff.md) takes precedence over the standalone workflows below. Use Writer's read-only projections, preserve one admitted intent per sentence and return a candidate for review. The proposed exchange places no new dependency on standalone users. The current scripts accept their native files only.

### Revise an existing draft

Bring the current manuscript and the approved materials that changed. The editor maps each relevant source passage to an existing span, preserves neighboring prose and collaborator edits, and returns a patch or a separate candidate. For substantive restructuring the PI first sees both a local fix and a short alternative outline. The [revision workflow](./skills/grounded-review-and-polish/references/revise-existing-manuscript.md) includes a version-checked TeX/Markdown preview CLI.

## Workflow lanes

| Lane | Entry and output |
|---|---|
| Realize | New prose goes through the typed Target Admission Gate. Write the approved sentence intents in full. |
| Advise / Polish | Start read-only review immediately on existing drafts or rebuttals. Mark absent IR context unassessed. Protect propositions, quantities, comparators and citations in each local patch and attach the seven-axis change report. |
| Explore | Label the exploratory memo as non-manuscript. Separate observations, literature premises, hypotheses and proposed work. |
| Quick-EDA | Inspect existing data read-only and note provenance. Promote a durable finding or manuscript evidence to a formal experiment, mission and audit. |

### Choosing a direction with the PI

When a consequential choice is open, show the PI two small, comparable samples before producing a full draft or drawing. For a paper use two opening sentences, for a proposal two argument outlines, and for a figure two labeled wireframes. Compare the payoff and rework for each, recommend one, then wait for A, B or a combined direction. Carry forward established constraints and already approved decisions. [Interaction examples and guidance](./skills/research-orchestrator/references/pi-choice.md)

Codex and Claude Code exchange the project ID, journal handoff ID and exact artifact revision at the important handovers. Standalone drafting can cover complete paragraphs. Core records evidence and consequential outcomes. [RKA handoff and recovery](./skills/research-orchestrator/references/rka-3.1-playbook.md#lightweight-handoff-between-agents)

## Architecture

### Three truths

| Domain | Owns | Lives in |
|---|---|---|
| Research truth | Claims and scope versions, experiments, runs, observations, evidence locators, literature, decisions, audits | RKA Core 3.1.0, through `rka_query` and `rka_execute` |
| Authoring truth | Paper or grant question, bounded claim portfolio, Evidence Uses and warrants, Spine, outline, Paragraph Contracts, Sentence Intents, Term Locks, style guidance | Writer for managed manuscripts, otherwise the [local Authoring IR](./skills/research-orchestrator/references/authoring-ir-guide.md) |
| Document truth | The actual LaTeX or Markdown bytes, including every human edit | The manuscript repository |

Authoring truth refers to research truth by RKA id. It never copies a result into a second store. Document truth may run ahead of authoring truth when the PI edits by hand. Those edits are reconciled, never overwritten.

### Three loops and the admission gate

```
Loop A  Scientific Meaning   question -> bounded claims -> Evidence Uses + warrants
Loop B  Reader Path          Spine + Figure 1 role -> outline -> Paragraph Contracts + Sentence Intents
Loop C  Expression Lock      concept distinctions -> Term Locks; Author Style Profile
                    |
            Target Admission Gate  (dependencies ready, PI confirmed)
                    |
            Agent prose realization (domain prose-craft playbook)
                    |
            Grounded review (E1-E7, H1, H2, domain pitfalls, 7-axis change report)
                    |
            Accepted manuscript (human edits preserved)
```

The loops are not a linear wizard. The PI can move between them, and a finding at review time can send work back to any loop. An evidence gap goes back to Loop A as a narrower `set_claim_scope` or a new experiment through `create_mission`. Wording never fills it.

### Executors

When the suite runs in Antigravity, the host can delegate research work to Codex and Claude Code. In a Codex-led session, Codex coordinates task versions, evidence checks and release gates. Choose a checker who did not produce the artifact under review.

| Workflow | What changes hands |
|---|---|
| [Paper or rebuttal](./skills/grounded-review-and-polish/references/paper-rebuttal-exchange.md) | Claude Code writes approved prose. Codex checks the exact claim against primary evidence. Swap roles for a Codex-authored draft. |
| [Proposal](./skills/grant-proposal-guide/references/proposal-exchange.md) | Claude drafts the scientific story. A fresh reader reviews the submission view. Codex checks the dated call, PDF and cross-section commitments separately. |
| [Scientific figures](./skills/syssec-paper-guide/references/figure-production.md) | Codex plots from frozen data. Claude recomputes and reads the export. For Figure 1, use Atlas layouts to create original panels and independently inspect the exact rendered revision. Once a draft compiles, `page_check.py` puts every rendered page before a checker from another model family. |
| [Review receipt](./skills/research-orchestrator/references/review-receipts.md) | Keep actual tool/model, input version, checked sources, verdict and disposition locally. A fallback or absent reviewer remains visible. |

[Formal executor dispatch](./skills/research-orchestrator/references/executor-dispatch.md) uses the existing [handoff](./resources/executor_handoff_schema.json) and RKA Core mission state. Routine reviews and inline edits can proceed without opening a mission.

## Install into Antigravity

Requirements: Python 3 (standard library only; no pip packages), an RKA Core 3.1.0 MCP server configured in Antigravity, and authenticated Codex CLI and Claude Code installations if you plan to dispatch missions.

```bash
mkdir -p ~/.gemini/config/plugins
cp -R fu-research-suite ~/.gemini/config/plugins/
chmod +x ~/.gemini/config/plugins/fu-research-suite/skills/*/scripts/*.py
```

The plugin then lives at `~/.gemini/config/plugins/fu-research-suite/`. Restart Antigravity, or enable the plugin in its plugin settings if it does not load automatically. [rules/AGENTS.md](./rules/AGENTS.md) is always on while the plugin is enabled. It is short by design. Skills load only when their description matches the task.

To let an executor read the same guidance, pass the plugin directory with `--add-dir` in a Claude Code dispatch, or reference the skill files in the Codex prompt. See [executor-dispatch.md](./skills/research-orchestrator/references/executor-dispatch.md) for the exact command shapes.

## Skills

| Skill | Use it for | Key references |
|---|---|---|
| [research-orchestrator](./skills/research-orchestrator/SKILL.md) | Portfolio review, missions, executor dispatch, admission control, upstream impact review | [rka-3.1-playbook.md](./skills/research-orchestrator/references/rka-3.1-playbook.md), [executor-dispatch.md](./skills/research-orchestrator/references/executor-dispatch.md), [authoring-ir-guide.md](./skills/research-orchestrator/references/authoring-ir-guide.md) |
| [syssec-paper-guide](./skills/syssec-paper-guide/SKILL.md) | Security papers from paper type and threat model through evaluation, appendices, Figure 1, and admitted drafting (stages T0 to T5) | [prose-craft-syssec.md](./skills/syssec-paper-guide/references/prose-craft-syssec.md), [threat-model-eval.md](./skills/syssec-paper-guide/references/threat-model-eval.md), [ethics-openscience.md](./skills/syssec-paper-guide/references/ethics-openscience.md), [fig1-roles-security.md](./skills/syssec-paper-guide/references/fig1-roles-security.md) |
| [grant-proposal-guide](./skills/grant-proposal-guide/SKILL.md) | NSF and DARPA proposals from solicitation intake through Thrust architecture, drafting, coherence, panel simulation, and compliance lint (stages G0 to G6) | [prose-craft-grants.md](./skills/grant-proposal-guide/references/prose-craft-grants.md), [nsf-satc-career.md](./skills/grant-proposal-guide/references/nsf-satc-career.md), [darpa-coherence.md](./skills/grant-proposal-guide/references/darpa-coherence.md) |
| [grounded-review-and-polish](./skills/grounded-review-and-polish/SKILL.md) | Anchored review, meaning-preserving revision, fidelity checks, PC and panel simulation, first-reading check, rebuttals | [term-and-style.md](./skills/grounded-review-and-polish/references/term-and-style.md), [panel-pc-rebuttal.md](./skills/grounded-review-and-polish/references/panel-pc-rebuttal.md), [first-reading-check.md](./skills/grounded-review-and-polish/references/first-reading-check.md) |

## Shared resources

Machine-read profiles and term-lock exports require JSON only. The .yaml extension is historical.

| File | Contents |
|---|---|
| [claim_ladder.yaml](./resources/claim_ladder.yaml) | Evidence levels mapped to allowed verbs, prohibited verbs, and required scope conditions |
| [expression_audit_e1_e7.yaml](./resources/expression_audit_e1_e7.yaml) | Grounded checks E1 to E7, H1, H2, and the layer routing table |
| [change_report_7axis.json](./resources/change_report_7axis.json) | Schema for the 7-axis semantic change report attached to every patch |
| [finding_schema.json](./resources/finding_schema.json) | Schema for typed review findings |
| [executor_handoff_schema.json](./resources/executor_handoff_schema.json) | Schema for headless executor reports |
| [fig1_security_subset.jsonl](./resources/fig1_security_subset.jsonl) | Offline Figure 1 exemplar metadata (no images) |
| [figure_gallery_index.jsonl](./resources/figure_gallery_index.jsonl) | Offline gallery exemplar metadata for `fig1_search.py --gallery` (no images, no layout descriptions) |
| [arp22_ml_sec.yaml](./resources/pitfalls/arp22_ml_sec.yaml) | ML-for-security pitfalls P1 to P10 with audit-dimension mappings |
| [kouwe19_bench.yaml](./resources/pitfalls/kouwe19_bench.yaml) | Benchmarking flaws A1 to F4 and benchmarking crimes |
| [grant_antipatterns.yaml](./resources/pitfalls/grant_antipatterns.yaml) | Proposal antipatterns GA-01 to GA-14 |
| Venues: [sp](./resources/venues/sp.yaml), [usenix](./resources/venues/usenix.yaml), [ccs](./resources/venues/ccs.yaml), [ndss](./resources/venues/ndss.yaml), [iclr](./resources/venues/iclr.yaml), [neurips](./resources/venues/neurips.yaml), [jae](./resources/venues/jae.yaml) | Required sections, review dimensions, reviewer personas |
| Funders: [nsf_pappg](./resources/funders/nsf_pappg.yaml), [nsf_satc](./resources/funders/nsf_satc.yaml), [nsf_career](./resources/funders/nsf_career.yaml), [darpa](./resources/funders/darpa.yaml) | Required documents, review criteria, panel personas |

Every venue and funder file opens with `cfp_override_rule`. Always verify the current CFP or solicitation first, because live call rules override these static defaults.

## Scripts

All scripts use only the Python standard library and support `--help`. The suite's own scripts make no network calls. The vendored `dispatch_reader.py` calls the model you name, and only when you run it.

### fig1_search.py

[fig1_search.py](./skills/syssec-paper-guide/scripts/fig1_search.py) searches 324 ML-venue AI-security and general layout exemplars (ICLR/ICML/NeurIPS 2026) offline. Security-flagged records rank first unless `--all` is passed. `--gallery` adds 3,449 metadata-only records from [topconf-paper-figure-gallery](https://github.com/qwdwqfwq/topconf-paper-figure-gallery/tree/bf42ab854620603a6c92f43aee032efe0f346994) (ICLR, ICML, NeurIPS, CVPR, ACL and AAAI, 2023 to 2026), which have tier and award marks and no layout descriptions. The [search guide](./skills/syssec-paper-guide/references/fig1-roles-security.md#add-the-gallery-index) says when to add it. [build_gallery_index.py](./skills/syssec-paper-guide/scripts/build_gallery_index.py) rebuilds that index from a local copy of the gallery's `data/figures.json`.

```bash
SUITE_DIR="${HOME}/.gemini/config/plugins/fu-research-suite"
python3 "$SUITE_DIR/skills/syssec-paper-guide/scripts/fig1_search.py" [--role ROLE] [--query TEXT] [--tags t1,t2] [--top N] [--gallery] [--corpus extra.jsonl ...] [--all] [--json]
python3 "$SUITE_DIR/skills/syssec-paper-guide/scripts/fig1_search.py" --show ID [--gallery] [--json]
python3 "$SUITE_DIR/skills/syssec-paper-guide/scripts/fig1_search.py" --list-roles [--gallery]
```

Roles: `problem-setup`, `prior-vs-ours`, `concept`, `overview-framework`, `pipeline`, `teaser-result`, `analysis-finding`, `before-after`.

### verify_prose_fidelity.py

[verify_prose_fidelity.py](./skills/grounded-review-and-polish/scripts/verify_prose_fidelity.py) runs deterministic structural/advisory lint.

```bash
SUITE_DIR="${HOME}/.gemini/config/plugins/fu-research-suite"
PROJECT_DIR="/absolute/path/to/manuscript-project"
python3 "$SUITE_DIR/skills/grounded-review-and-polish/scripts/verify_prose_fidelity.py" diff --before "$PROJECT_DIR/old.tex" --after "$PROJECT_DIR/new.tex" [--term-locks "$PROJECT_DIR/locks.json"] [--json]
python3 "$SUITE_DIR/skills/grounded-review-and-polish/scripts/verify_prose_fidelity.py" scan "$PROJECT_DIR/draft.tex" [--venue VENUE] [--paper-type TYPE] [--funder FUNDER] [--document-type project_summary|project_description] [--fail-on LEVEL] [--term-locks "$PROJECT_DIR/locks.json"] [--json]
```

- `diff` flags H1 quantitative drift (numbers with comparators or units), mutated citation keys (`\cite*{}` and `[@key]`), changed `\ref` or `\label`, Term Lock violations, and new unresolved `\TODO`, TBD, or FIXME markers.
- `scan` flags unresolved placeholders, E6 chat residue, undefined acronyms introduced in the abstract, unreferenced figure and table labels, and venue-required sections missing from the draft.
- Use `--document-type project_summary` to check the three NSF Summary headings, and `--document-type project_description` for Description checks. Inspect submission-wide and portal requirements separately. The DARPA profile gives advisory coverage prompts. Use `--paper-type` for venue applicability.
- The term-lock file format is documented in [term-and-style.md](./skills/grounded-review-and-polish/references/term-and-style.md).
- Exit codes: 0 means below the severity threshold (default MAJOR), 1 means the threshold was reached, 2 means a usage or input error.

### validate_findings.py

[validate_findings.py](./skills/grounded-review-and-polish/scripts/validate_findings.py) validates a findings file against the finding schema. With `--manuscript` the validator distinguishes exact, normalized, structural and quarantined anchors. Inspect all quarantined findings. Use `--change-report` to validate all seven axes and the unknown/review rule.

```bash
SUITE_DIR="${HOME}/.gemini/config/plugins/fu-research-suite"
PROJECT_DIR="/absolute/path/to/manuscript-project"
python3 "$SUITE_DIR/skills/grounded-review-and-polish/scripts/validate_findings.py" "$PROJECT_DIR/findings.json" [--manuscript "$PROJECT_DIR/draft.tex"] [--schema PATH] [--json]
```

Exit codes: 0 means valid, 1 means invalid, 2 means an input error.

### first_reading.py

[first_reading.py](./skills/grounded-review-and-polish/scripts/first_reading.py) prepares a first-reading check and collects its results. A reader is shown the manuscript only up to a checkpoint and reports what it cannot follow there. The script calls no model. The readers are called by the vendored [dispatch_reader.py](./skills/grounded-review-and-polish/vendor/review-academic-writing/scripts/dispatch_reader.py), a pinned copy from [review-academic-writing](https://github.com/rka-project/review-academic-writing). The [first-reading guide](./skills/grounded-review-and-polish/references/first-reading-check.md) gives the four commands in order.

```bash
SUITE_DIR="${HOME}/.gemini/config/plugins/fu-research-suite"
PROJECT_DIR="/absolute/path/to/manuscript-project"
python3 "$SUITE_DIR/skills/grounded-review-and-polish/scripts/first_reading.py" index --manuscript "$PROJECT_DIR/draft.md" --out "$PROJECT_DIR/index.json"
python3 "$SUITE_DIR/skills/grounded-review-and-polish/scripts/first_reading.py" plan --index "$PROJECT_DIR/index.json" --out "$PROJECT_DIR/plan.json" (--section-ends [--max-level N] | --after-words N [N ...] | --through-block B0007 [B0012 ...] | --contracts PATH --map MAP.json [--include-unapproved])
python3 "$SUITE_DIR/skills/grounded-review-and-polish/scripts/first_reading.py" collect --index "$PROJECT_DIR/index.json" --events "$PROJECT_DIR/events" --manuscript "$PROJECT_DIR/draft.md" --maker-tool TOOL --maker-model MODEL --maker-family gpt|claude|gemini|other|unknown --out-findings "$PROJECT_DIR/findings.json" --out-receipts "$PROJECT_DIR/receipts" [--plan "$PROJECT_DIR/plan.json" --contracts PATH]
```

- `plan` writes the plan file that `dispatch_reader.py prefix-batch --plan` accepts. `--section-ends` finds sections from Markdown headings; on LaTeX source use `--after-words` or `--through-block`.
- `collect` writes draft findings, the readers' `cannot_place` leads, and one review receipt per checkpoint. It checks them with `validate_findings.py` and `validate_review_receipt.py` first and writes nothing if they are rejected.
- `plan --contracts PATH --map MAP.json` stops one reader before and one at the end of each approved Paragraph Contract's paragraph. `PATH` is a contracts directory or a `bundle.json`; the map names each contract's index block. With `--plan` and `--contracts`, `collect` also writes `<findings stem>.contract-sheet.json`, which lays each contract beside the readers' understanding at its entry and exit. The script fills no verdict.
- No command replaces an existing file. Exit codes: 0 means done, 2 means an input or usage error.

### page_check.py

[page_check.py](./skills/grounded-review-and-polish/scripts/page_check.py) prepares a visual check of whole pages and collects its results. A checker is shown the rendered pages of a compiled PDF and reports what a reader can point at: text too small to read, overlapping labels, a table past the margin, a stranded heading. It gives no score. Run it whenever a compiled draft exists. The script calls no model. The checker is called by the vendored `dispatch_reader.py visual`. The [figure guide](./skills/syssec-paper-guide/references/figure-production.md) gives the commands in order.

```bash
SUITE_DIR="${HOME}/.gemini/config/plugins/fu-research-suite"
PROJECT_DIR="/absolute/path/to/manuscript-project"
python3 "$SUITE_DIR/skills/grounded-review-and-polish/scripts/page_check.py" render --pdf "$PROJECT_DIR/paper.pdf" --out-dir "$PROJECT_DIR/pages" [--dpi 110] [--pages 1-12]
python3 "$SUITE_DIR/skills/grounded-review-and-polish/scripts/page_check.py" render --images "$PROJECT_DIR/pages" [--pdf "$PROJECT_DIR/paper.pdf"]
python3 "$SUITE_DIR/skills/grounded-review-and-polish/scripts/page_check.py" facts --pdf "$PROJECT_DIR/paper.pdf" --out "$PROJECT_DIR/facts.json" [--latex-log "$PROJECT_DIR/paper.log"] [--page-limit N]
python3 "$SUITE_DIR/skills/grounded-review-and-polish/scripts/page_check.py" packets --pages "$PROJECT_DIR/pages/pages.json" --out-dir "$PROJECT_DIR/check" [--brief "$PROJECT_DIR/brief.txt"] [--pages-per-call 1|2]
python3 "$SUITE_DIR/skills/grounded-review-and-polish/scripts/page_check.py" collect --pages "$PROJECT_DIR/pages/pages.json" --packets "$PROJECT_DIR/check" --events "$PROJECT_DIR/check/events" --maker-tool TOOL --maker-model MODEL --maker-family gpt|claude|gemini|other|unknown --out-observations "$PROJECT_DIR/observations.json" --out-receipts "$PROJECT_DIR/receipts"
```

- `render` needs `pdftoppm` from poppler and writes the page images and `pages.json`. `render --images` indexes page images rendered some other way; each file name ends in its page number.
- `facts` records the page count, fonts that are not embedded, Type 3 fonts, and overfull boxes from a LaTeX log. It uses `pdfinfo` and `pdffonts` when they are present and says `not_checked` when they are not.
- `packets` writes one packet per page and `commands.txt`, one `dispatch_reader.py visual` line per packet. Replace `RUNTIME_AND_MODEL` in each line with `--runtime ... --model ...`. The lines can run in parallel.
- `collect` writes the observations and one `visual_checker` review receipt per packet. It uses an answer only when the call's record shows that the packet's page images were sent. Any other packet gets a `not_assessed` receipt. It checks the receipts with `validate_review_receipt.py` first and writes nothing if one is rejected.
- No command replaces an existing file. Exit codes: 0 means done, 2 means an input or usage error.

Admission is a PI-guided workflow. The scripts do not prove semantic equivalence or submission readiness. Macro expansion, alignment after large rewrites, and metric interpretation can require manual inspection. No corpus-wide false-positive or false-negative rate has been measured.

## Quick-start flows

**Portfolio check.** Ask: "Review my RKA portfolio and tell me which project needs a decision first." The orchestrator calls `portfolio_overview`, then `status` and `checkpoints` on the project that needs attention, and brings one decision to you.

**Security paper.**

1. Pick the type and venue, recorded as a decision (T0).
2. Run the threat-model gate and write its items into `set_claim_scope` (T1).
3. Write the evaluation criteria into `create_experiment` and dispatch runs (T2).
4. Converge the three loops with the PI, one question at a time. The agent then drafts each admitted unit (T3).
5. Draft the appendices (T4) and run grounded review (T5).

**NSF SaTC or CAREER proposal.**

1. Ingest the solicitation into a compliance matrix (G0) and choose the mechanism with the PI (G1).
2. Settle the Thrust architecture and Claims–Aims–Evidence matrix (G2). This is the main stop point.
3. Draft admitted sections (G3).
4. Run the coherence check (G4), the red-team panel (G5), and the compliance lint (G6).

**Polish or rebuttal.** Hand the draft to the review skill. It runs `scan` and, when simulation is requested, fresh-context personas and adjudication, and routes each confirmed finding to the smallest responsible layer. For rebuttals it starts from the question each reviewer's decision depends on.

## Design principles

- **The PI owns meaning.** The agent proposes options and organizes evidence. The PI selects, edits, locks, and approves.
- **Realize** uses the typed Target Admission Gate; `authoring-ir/bundle.json` suffices for a single section.
- **No silent rewrites.** Human edits are preserved byte for byte. Upstream changes trigger impact review, never regeneration.
- **Grounded review, not word policing.** There are no AI-word blacklists, dash bans, or sentence-length quotas. `Pass / No change` is a valid outcome.
- **Human H1/H2 review.** Comparators, units, denominators, and bounds survive every edit, and no mechanism or complexity claim appears without evidence.
- **Maker is not Checker, and DRIVE != ACQUIT.** Automated checks and simulated reviewers drive revision. Submission sign-off is a PI decision. See the [RKA playbook](./skills/research-orchestrator/references/rka-3.1-playbook.md) for its full call shape.
- **The live call wins.** Static venue and funder profiles only say where to look.

## License and attributions

See [NOTICE.md](./NOTICE.md) for attributions, the clean-room statement, and the license of this plugin's original content.
