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

- **Claude Design.** Use a Claude Design artifact for visual alternatives and targeted layer comments. Save the chosen version, handoff or available export, including HTML, PPTX or PDF where offered. Claude Code can use interactive `/design` where supported. Check which elements remain editable after export. For production SVG, Codex may rebuild from the approved geometry and compare it against the preview. Design shares Claude usage limits; an unavailable session can hand off to local drawing. [Guide and usage](https://support.claude.com/en/articles/14604416-get-started-with-claude-design)
- **OpenAI and Figma.** Product Design can organize a brief, alternatives and critique. Use Codex with connected Figma and file edit access when shared layer editing is needed. Keep the selected frame/version, exported preview and editable source. [Product Design](https://openai.com/business/plugins/product-design/) · [Figma handoff](https://developers.openai.com/blog/building-frontend-uis-with-codex-and-figma)
- **Local.** Codex can produce SVG, draw.io, TikZ or a plotting program directly. Use an actual render at manuscript or proposal width. Preserve the PI's hand-edited source and compare a patch or versioned candidate before replacing accepted content.

## Verify a result panel

Codex normally freezes the input version, record-selection criteria, unit of analysis, denominator, estimator, aggregation and uncertainty method. Keep the plotting source, generated aggregate table, final PDF/SVG and target-width preview. For a new project, a declarative plotting specification can help separate data and styling. Keep established R, Matplotlib or LaTeX pipelines where they already work. A design service can adjust the arrangement around a result panel. Regenerate numerical marks from the frozen data whenever the source or statistic changes.

Assign Claude Code a separate first pass with the frozen data and metric definitions. Withhold the Maker's result and calculation script until the reviewer records the independently computed main comparison, denominator and interval. Then compare values, units, weights, missing-data filters and interval method. Record any inaccessible inputs explicitly. A discrepancy resolved by the approved definition can be repaired and rechecked. Show the PI both estimates and their interpretation if changing from per-device to per-event averaging would answer a different question.

## Verify what the reader actually sees

After export or reconstruction, give the Checker the approved brief and the final rendered page or panel at publication width. Ask for one sentence stating the message plus concrete findings on panel order, node/edge direction, legend-to-mark mapping, proposed status, units, axes, error bars, labels, clipping and caption. Inspect the visible pixels. Source-text inspection, a successful export or the availability of an image path alone earns no visual pass. Record which page or panel the Checker actually viewed alongside its version; record an unperformed visual check when the render could not be opened.

Claude-made design drafts can first be read by a fresh Codex reviewer. If Codex subsequently rebuilds the accepted design as SVG, a fresh Claude Code reviewer checks the final render against the approved brief, with the Claude origin of the layout retained. If Codex made the whole figure, Claude Code can independently read the complete result. Switch roles when the original producer differs. A fallback to the Maker's model is a self-check; retain any missing external check and continue other authorized work. Use the [local review receipt](../../research-orchestrator/references/review-receipts.md) for consequential checks and preserve the exact version of the final render.

The coordinator and Maker handle routine caption wording, verification or completion of source attribution, spacing, clipping, labels, swapped marks, incorrect units and a reversed edge directly when the approved source resolves them. Apply the authorized change or return a local patch for protected human text, then re-render; these repairs need no new PI decision. Keep unresolved attribution explicit and use an original text/layout card when artwork rights are unclear. If the correction changes a physical mechanism, trust boundary, headline claim, metric or a proposal's thrust dependency, show the affected alternatives to the PI. Archive the approved editable source, frozen export and caption with the Atlas card. Invalidate only affected checks when the PI or a coauthor edits the source.
