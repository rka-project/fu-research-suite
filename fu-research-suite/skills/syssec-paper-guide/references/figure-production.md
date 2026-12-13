# Producing and checking a paper figure or proposal roadmap

Start with the approved reader question, target revision and intended column width. A results panel requires frozen data and a reproducible plotting source. A conceptual panel requires approved entities, directed relations, and a legend that distinguishes observations, estimates and proposed work. A Figure 1 can require both.

## Turn an Atlas template into the project's own panels

Use the [search guide](./fig1-roles-security.md) to find two or three sufficiently different candidates when a choice is still open. Begin with the installed index. Expand to the pinned local Atlas only as needed. For each useful candidate, keep this compact card beside the figure's editable source:

| Card field | Worked example for a proposed sensor-method schematic |
|---|---|
| Reader question and approved intent | How can the reader tell an observed sample from an estimate at a missing time? Use the accepted intent/version from the actual project. |
| Query, match and source | `--role problem-setup --query "time series"`; `icml26-0056`, `scored`, `fallback=false`. Use the fixed Atlas revision and original paper URL returned by the metadata join. |
| Borrowed layout and attribution | Two stacked panels sharing a time axis. The source record reports CC BY 4.0 and an empty QC list. Use original marks and labels; credit the source when adapting its layout. |
| Replace each panel | Top: observed timestamps as filled dots, with a clearly visible gap. Bottom: the same time positions, with the estimate marked by an open dot. Legend names observed and estimated symbols. |
| Content boundary | Illustrative method only. No true trajectory, measured gain or numerical performance has been supplied. A genuine result would need referenced data. |
| Alternative and decision | `iclr26-5097` illustrates a left-to-right pipeline. Our own version could show only the approved input, estimation and use stages; its source record lists CC BY-NC-SA 4.0. Use this if the PI wants to lead with the method's execution. |

These examples borrow a spatial relation. They supply no evidence for the sensor method. A cross-topic or explicit `role_fallback` is useful as a composition candidate and should be labeled accordingly. Once the PI selects the question and role, proceed through equivalent layouts without further approvals. If the brief also fixes the layout or requests a local patch, start drawing. If the message is settled but the visual approach would require a costly redraw, first show [two low-fidelity wireframes](../../research-orchestrator/references/pi-choice.md), compare them, and wait before rendering either.

## Brief, editable source and design handoff

Give the visual Maker the target version, approved takeaway, format and final width, panel list, fixed terms, nodes and directed edges, legend semantics, factual or proposed status, forbidden implications and caption draft. Define which features can vary, such as spacing, type hierarchy and legend placement. Use text-only layout cards and original assets by default. Apply the project's existing disclosure permissions when sending materials outside the workspace. A designer usually only needs a redacted brief and geometry.

For the example above, ask for two single-column sketches sharing the same time scale. Keep observations filled, estimates open and gaps empty. Request a one-sentence reader takeaway, editable shapes or source and a rendered preview at the specified width. Label the example schematic. Reuse the project's approved visual style, including accessible marker shapes in grayscale.

- **Claude Design.** Use a Claude Design artifact for visual alternatives and targeted layer comments. Save the chosen version, handoff or available export (HTML, PPTX or PDF). Check which elements remain editable after export; if rebuilt into production SVG by the Coordinator or a Heavy Executor, compare against the preview. [Guide and usage](https://support.claude.com/en/articles/14604416-get-started-with-claude-design)
- **OpenAI and Figma.** Product Design can organize a brief, alternatives and critique. Use a Figma-connected Heavy Executor when shared layer editing is needed. Keep the selected frame/version, exported preview and editable source. [Product Design](https://openai.com/business/plugins/product-design/) · [Figma handoff](https://developers.openai.com/blog/building-frontend-uis-with-codex-and-figma)
- **Local.** The Coordinator or a Heavy Executor can produce SVG, draw.io, TikZ or a plotting program directly. Render at target column width, preserve PI hand-edited sources, and compare candidates before replacing accepted content.

## Verify a result panel

The Coordinator freezes input version, selection criteria, unit of analysis, denominator, estimator, aggregation and uncertainty method, keeping plotting source, aggregate table, final PDF/SVG and target-width preview. Regenerate marks from frozen data whenever source or statistic changes.

Assign an isolated **Cross-Family Checker** a first pass with frozen data and metric definitions (withholding Maker outputs and scripts) to recompute the main comparison, denominator and interval before comparing values, units, weights, filters and interval method. Record inaccessible inputs explicitly; show the PI competing averages (e.g., per-device vs per-event) if they answer different questions.

## Verify what the reader actually sees

After export or reconstruction, give the Checker the approved brief and the final rendered page or panel at publication width. Ask for one sentence stating the message plus concrete findings on panel order, node/edge direction, legend-to-mark mapping, proposed status, units, axes, error bars, labels, clipping and caption. Inspect the visible pixels. Source-text inspection, a successful export or the availability of an image path alone earns no visual pass. Record which page or panel the Checker actually viewed alongside its version; record an unperformed visual check when the render could not be opened.

For Gate 3 visual verification, route the exported render and brief to a **Cross-Family Checker** outside the Maker's model family (including when a layout is rebuilt into production SVG). Record the exact render artifact, page/panel locator, pixel findings and any unavailable/same-family fallback in a [review receipt](../../research-orchestrator/references/review-receipts.md) while unaffected work proceeds.

The coordinator and Maker handle routine caption wording, verification or completion of source attribution, spacing, clipping, labels, swapped marks, incorrect units and a reversed edge directly when the approved source resolves them. Apply the authorized change or return a local patch for protected human text, then re-render; these repairs need no new PI decision. Keep unresolved attribution explicit and use an original text/layout card when artwork rights are unclear. If the correction changes a physical mechanism, trust boundary, headline claim, metric or a proposal's thrust dependency, show the affected alternatives to the PI. Archive the approved editable source, frozen export and caption with the Atlas card. Invalidate only affected checks when the PI or a coauthor edits the source.

## Check whole pages

The check above looks at one figure. Once a compiled draft exists, the same Gate 3 rule can be applied to every page: text in a figure too small to read at print size, overlapping labels, a table past the margin, a stranded heading, a distinction that only color carries. Run it whenever a compiled draft exists, and again after a change that moves figures or tables. It costs one call per page. On the planted pages in the repository's `evals/`, one model found each of eight planted problems in three runs of three and reported only minor points on the clean pages. That is one model on one invented paper, so read every observation against the page before you act on it.

```bash
SUITE_DIR="${HOME}/.gemini/config/plugins/fu-research-suite"
PROJECT_DIR="/absolute/path/to/manuscript-project"
PC="$SUITE_DIR/skills/grounded-review-and-polish/scripts/page_check.py"
RUN="$PROJECT_DIR/authoring-ir/reviews/page-check-r1"
python3 "$PC" render --pdf "$PROJECT_DIR/paper.pdf" --out-dir "$RUN/pages"
python3 "$PC" facts --pdf "$PROJECT_DIR/paper.pdf" --latex-log "$PROJECT_DIR/paper.log" --page-limit 13 --out "$RUN/facts.json"
python3 "$PC" packets --pages "$RUN/pages/pages.json" --out-dir "$RUN/check" --brief "$RUN/brief.txt"
# Replace RUNTIME_AND_MODEL in each line of $RUN/check/commands.txt, then run the lines. They can run in parallel.
python3 "$PC" collect --pages "$RUN/pages/pages.json" --packets "$RUN/check" --events "$RUN/check/events" --maker-tool claude_code --maker-model MAKER_MODEL --maker-family claude --out-observations "$RUN/observations.json" --out-receipts "$RUN/receipts"
```

Each line of `commands.txt` sends one page image to the checker through the pinned `dispatch_reader.py visual`. Choose a checker from another model family than the Maker's. `--brief` is optional text for the checker: the approved reader question, the column width, fixed terms, or the layout note of the exemplar a figure was built from.

`collect` writes two outputs. `observations.json` lists what the checker could point at, each with its page, place, kind and the page image's hash. `receipts/` holds one [review receipt](../../research-orchestrator/references/review-receipts.md) per page. A receipt counts only when the call's record shows that the page image was sent, and it names the page and the image hash.

The check gives no score and no opinion on whether a page is attractive. A page with no observation is weak evidence: this checker reported nothing. Measured items (page count, fonts that are not embedded, Type 3 fonts, overfull boxes) come from `facts.json`, which no model writes. Without poppler, render the pages some other way and pass `render --images`.
