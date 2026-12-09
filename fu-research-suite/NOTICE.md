# NOTICE

## License of this plugin

All original content in `fu-research-suite` (skills, references, rules, resource files, scripts, and the logo) is © 2026 Chenglong Fu Lab (UNC Charlotte). All rights reserved unless the lab specifies otherwise. The third-party material and sources listed below remain under their own terms.

## Design alignment

**RKA Writer** (rka-project, `rka-writer`; MIT License, Copyright (c) 2025 infinitywings). The suite's authoring model follows the RKA Writer design documents. That model covers:

- the separation of research, authoring, and document truth;
- the three decision loops: scientific meaning, reader path, and expression;
- semantic admission before agent prose;
- Term Proposals and Term Locks;
- the researcher-owned Author Style Profile;
- grounded expression review E1 to E7, with H1 and H2 regression boundaries;
- routing to the smallest responsible layer;
- the 7-axis semantic change report;
- the stop and reopen rules.

The suite re-expresses these ideas in its own words and examples for systems security papers and grant proposals. RKA Core is the research record system the suite calls through its public MCP operations.

## Data

**Fig1-Atlas** (MIT License, Copyright (c) 2026 Fig1 Atlas contributors). [fig1_security_subset.jsonl](./resources/fig1_security_subset.jsonl) is a filtered subset of Fig1-Atlas metadata and annotations. It holds titles, venues, roles, claims, layout descriptions, tags, and arXiv or OpenReview links. It contains no figure images. Figures remain under their original papers' licenses, and the suite uses the metadata to study layout, never to reproduce artwork. The search script works entirely offline and reads no access tokens.

## Published methods and public guidance

The pitfall files, checklists, and gates cite and paraphrase these public works. No text was copied from them.

- D. Arp, E. Quiring, F. Pendlebury, A. Warnecke, F. Pierazzi, C. Wressnegger, L. Cavallaro, and K. Rieck. "Dos and Don'ts of Machine Learning in Computer Security." USENIX Security Symposium, 2022. Source of the pitfalls P1 to P10 in [arp22_ml_sec.yaml](./resources/pitfalls/arp22_ml_sec.yaml).
- E. van der Kouwe, G. Heiser, D. Andriesse, H. Bos, and C. Giuffrida. "SoK: Benchmarking Flaws in Systems Security." IEEE European Symposium on Security and Privacy (EuroS&P), 2019. Source of the flaw categories in [kouwe19_bench.yaml](./resources/pitfalls/kouwe19_bench.yaml).
- G. Heiser, "Systems Benchmarking Crimes", a public web page that predates and informs the SoK above.
- The Heilmeier Catechism, as published by DARPA. The suite uses its eight questions.
- The NSF Proposal and Award Policies and Procedures Guide (PAPPG) and public NSF program solicitations, including SaTC and CAREER. These are summarized as fallback profiles; the live solicitation always governs.
- The Menlo Report, "Ethical Principles Guiding Information and Communication Technology Research" (U.S. Department of Homeland Security, 2012). The ethics guidance is organized around its principles.
- Venue calls for papers for IEEE S&P, USENIX Security, ACM CCS, NDSS, ICLR, and NeurIPS. These are summarized as fallback profiles; the current CFP always governs.

## Ideas-only inspiration

The following open-source projects were read during design. The suite borrows ideas from them, not text or code. Each is credited here regardless.

| Project | License (from its LICENSE file) | Ideas that informed the suite |
|---|---|---|
| ARIS, Auto-claude-code-research-in-sleep (wanshuiyin) | MIT, Copyright (c) 2026 wanshuiyin | Kill-argument attack and defense threads, experiment-honesty auditing, the principle that a loop can drive but cannot acquit, systems-paper structure |
| Best-Paper-Writing-Skill | CC BY 4.0, Copyright (c) 2026 the contributors of that project | Section-level argument moves and prose-craft topics. No exemplar quotations are included. |
| academic-humanizer (AIScientists-Dev) | MIT, Copyright (c) 2026 AIScientists-Dev | Protecting the author's voice and technical terminology during editing |
| claude-code-my-workflow (Pedro H. C. Sant'Anna) | MIT, Copyright (c) 2026 Pedro H. C. Sant'Anna | Typed review findings, fresh-context reviewer variance, review adjudication, the "program call wins" rule for proposals |

## Clean-room statement

Two further collections were examined only at the level of their license terms and a high-level summary of their scope. No text, rubric, checklist, or code from either appears in this plugin.

- `supervisor-skills`, licensed CC BY-NC-SA 4.0.
- `Claude-Skills`, licensed MIT with the Commons Clause.

All checklists, personas, rubrics, examples, and scripts in this plugin were written from scratch. Where the suite shares an idea with those collections, such as an early fatal-flaw screen or the Heilmeier questions, the idea comes from public sources listed above or from general research practice, and the wording is original.

The plugin contains no instructions from any third-party scientific-skills collection that ask an agent to cite that collection's own papers in a user's manuscript or proposal. Nothing in this plugin adds references to a bibliography except those the PI selects.

## Examples

All worked examples in this plugin are invented for teaching. They include:

- the BLE smart-lock relay attack;
- the PLC firmware integrity monitor;
- acoustic injection on MEMS microphones;
- the LiDAR spoofing defense;
- the smart-home LLM-agent prompt-injection filter.

Their numbers are illustrative. They are not results from any real paper, system, or the lab's own work.

## Fig1-Atlas upstream notice

Source snapshot: [81c9017](https://github.com/pengzhangzhi/Fig1-Atlas/blob/81c9017ecfc898fbd98cc19e0574fa9b594656b7/LICENSE). The notice below pertains to the upstream material.

MIT License

Copyright (c) 2026 Fig1 Atlas contributors

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.

This license covers the code and the project-written annotations (roles, claims,
layouts, descriptions) in this repository. Figures, captions and abstracts remain
the property of their authors and are used under each paper's own license, which
is recorded in data/papers/<id>/meta.json.
