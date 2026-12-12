# Figure 1 Roles for Security Papers

Figure 1 is the one image most reviewers look at before reading the introduction. Choose its role in Loop B, together with the narrative spine, because the role decides which claim the paper leads with. The figure is drawn after the claim it shows is admitted; a Figure 1 for an unadmitted claim is prose by other means.

## The eight roles

| Role | What the figure does | Best when the paper's hardest sell is |
|---|---|---|
| `problem-setup` | Shows the threat or failure in the world: who attacks what, through which channel | That the threat is real and reachable |
| `prior-vs-ours` | Puts the prior approach and yours side by side on the same input | Why existing defenses or attacks fall short |
| `concept` | Shows the single insight that makes the mechanism work | A non-obvious idea that the reader must accept before the design |
| `overview-framework` | Maps the system or benchmark's components and their relations | Breadth: a framework, benchmark, or SoK taxonomy |
| `pipeline` | Shows the stages of the method in execution order | A multi-stage mechanism whose order matters |
| `teaser-result` | Puts the headline number or curve up front | A result that is surprising on its own |
| `analysis-finding` | Shows an empirical pattern the paper discovered | A measurement or analysis finding |
| `before-after` | Shows the same scene or output without and with the method or attack | An effect that is visible, such as a removed phantom obstacle |

## Security guidance per role

**problem-setup.** Draw the trust boundary and the attacker's channel explicitly: the laser, the ultrasonic carrier, the relay radios, the malicious web page the agent reads. Mark what the attacker controls in one color and what the victim trusts in another. Keep the attacker's capabilities identical to TM-3 in [threat-model-eval.md](./threat-model-eval.md); a figure that shows the attacker touching the device when the threat model says remote is a TM-7 problem in pictures. Record examples: `iclr26-0597` (a model that looks benign while answering hidden requests) and `iclr26-2640` (a visual instruction injected into an interface a computer-use agent reads).

**prior-vs-ours.** Use the same input and the same attacker for both panels, or the comparison is unfair in exactly the way reviewers look for (D3 in [kouwe19_bench.yaml](../../../resources/pitfalls/kouwe19_bench.yaml)). Show the specific condition where the prior method fails, matching the checkable gap in the introduction. Example: `iclr26-1365`, which contrasts a fixed adversarial-token position with distributed placement.

**concept.** One idea, one panel. For a defense, the concept is usually a quantity the attacker cannot control, such as an accelerometer that does not respond to an ultrasonic carrier. Examples: `iclr26-3870` (swapping modules between compromised models breaks each backdoor shortcut) and `iclr26-1816` (poisoned inputs align with only a narrow part of a label's neighborhood).

**overview-framework.** Best for systems with several cooperating components, benchmarks, and SoK papers. Label the TCB boundary. Mark which components are new. Examples: `iclr26-1144` (a jailbreak benchmark that unifies data, attacks, models, and defenses) and `iclr26-0242` (an agent cybersecurity benchmark from real projects).

**pipeline.** Number the stages and keep the names identical to the Term Locks and section headings. For an attack, show where the attacker acts in the pipeline; for a defense, show where the check runs and on which processor. Examples: `iclr26-2075` (attacker and defender icons along one pipeline) and `iclr26-0253` (a two-phase watermark workflow).

**teaser-result.** Use only for a result at `multi_setting_verified` or above in [claim_ladder.yaml](../../../resources/claim_ladder.yaml), and put the attacker condition on the axis or in the caption. A teaser that shows only non-adaptive attacks invites the first rejection reason reviewers reach for. Examples: `iclr26-5037` (a simple adaptive attack on a monitor collapses protocol safety) and `iclr26-4070` (an optimized attack makes harmful activations look harmless).

**analysis-finding.** The main role for measurement papers. Show the pattern and its denominator; a trend without sample sizes fails H1 just as prose does. Example: `iclr26-0124` (coarse shuffling leaves a source inference attack above chance; finer shuffling does not).

**before-after.** Strong for physical attacks and their countermeasures, since the effect is visible: the phantom obstacle, the reconstructed point cloud, the cleaned audio. Use the same scene in both panels. Examples: `neurips26-2031` (a jammed LiDAR point cloud restored) and `neurips26-0128` (an image edit that fails once the image is protected).

## Role by paper type

| Paper type | First choice | Common second | Avoid |
|---|---|---|---|
| Attack | `problem-setup` | `before-after`, `teaser-result` | `overview-framework` unless the attack has many components |
| Defense | `concept` or `prior-vs-ours` | `pipeline` | `teaser-result` without the adaptive attacker |
| Measurement | `analysis-finding` | `problem-setup` | `pipeline` that shows only the crawler |
| System | `overview-framework` | `pipeline` | `concept` if the novelty is engineering breadth |
| SoK | `overview-framework` (taxonomy) | `analysis-finding` | `teaser-result` |
| ML-for-security | `prior-vs-ours` | `analysis-finding` for drift or spurious features | Accuracy bars without base rate (P8) |

## Choosing the role in Loop B

1. Name the one claim the reviewer must believe before page 2. It is usually the paper's first contribution bullet.
2. Ask which kind of doubt blocks that claim: is the threat real, is the prior work really insufficient, is the idea sound, or is the effect large? Each doubt maps to a role in the table above.
3. Search for exemplars of that role (below), study promising layouts, and use [two wireframes](../../research-orchestrator/references/pi-choice.md) when the choice has material consequences.
4. Write a figure brief: role, claim (one sentence that becomes the caption's first sentence), panels, what each panel shows, the attacker and trust boundary marks, and the RKA observation ids behind any numbers.
5. Reuse a versioned role and takeaway the PI already approved. Present candidate briefs when the choice changes what readers should conclude. Record a new choice with the Loop B approval.

For the layout card, design brief, data and rendering checks, follow [Figure production and independent review](./figure-production.md). Write the caption by the takeaway-first rule in [prose-craft-syssec.md](./prose-craft-syssec.md) §12.

## Searching exemplars

[fig1_search.py](../scripts/fig1_search.py) searches 324 ML-venue AI-security and general layout exemplars (ICLR/ICML/NeurIPS 2026). It reads only local files and makes no network calls. Use the installed script path below.

```bash
SUITE_DIR="${HOME}/.gemini/config/plugins/fu-research-suite"
python3 "$SUITE_DIR/skills/syssec-paper-guide/scripts/fig1_search.py" [--role ROLE] [--query TEXT] [--tags t1,t2] [--top N] [--gallery] [--corpus extra.jsonl ...] [--all] [--json]
python3 "$SUITE_DIR/skills/syssec-paper-guide/scripts/fig1_search.py" --show ID [--gallery] [--json]
python3 "$SUITE_DIR/skills/syssec-paper-guide/scripts/fig1_search.py" --list-roles [--gallery]
```

- `--role` takes one of the eight role names. `--query` matches title, claim, tags, and panel description. `--tags` takes a comma-separated list.
- Security-flagged records rank first. Pass `--all` to rank all records equally, which helps when the closest layout comes from a non-security paper.
- `--corpus` adds local JSONL files in the same record format (id, title, venue, year, tier, role, role2, claim, layout, tags, style, panel_description, security, links).
- `--show ID` prints the full record, including layout, panel description, and arXiv or OpenReview links.
- `--json` returns results, fallback and match_mode. A zero-match text search exits 1 unless explicit --allow-role-fallback finds an exemplar of the requested role.

Search the default corpus, or add local S&P/USENIX metadata:

```bash
SUITE_DIR="${HOME}/.gemini/config/plugins/fu-research-suite"
PROJECT_DIR="/absolute/path/to/manuscript-project"
python3 "$SUITE_DIR/skills/syssec-paper-guide/scripts/fig1_search.py" --query "prompt injection" --top 5
python3 "$SUITE_DIR/skills/syssec-paper-guide/scripts/fig1_search.py" --corpus "$PROJECT_DIR/sp-usenix.jsonl" --query "firmware" --top 3
python3 "$SUITE_DIR/skills/syssec-paper-guide/scripts/fig1_search.py" --show neurips26-2031
```

Results are for studying layout, panel count, and how the claim is placed. Do not copy a figure or its visual design. Records describe other papers; cite the paper itself if a layout choice is discussed in text.

## Add the gallery index

`--gallery` adds 3,449 records built from [topconf-paper-figure-gallery](https://github.com/qwdwqfwq/topconf-paper-figure-gallery/tree/bf42ab854620603a6c92f43aee032efe0f346994) metadata. Without the flag the search reads only the installed 324-record index and any `--corpus` files.

Add it when you need breadth. The gallery covers CVPR, ACL and AAAI as well as ICLR, ICML and NeurIPS, from 2023 to 2026. 1,043 records carry a tier mark (`oral` or `spotlight`) and 17 carry an award mark (`best` or `honorable`). Both marks are also tags, so `--tags best` finds the 11 best-paper figures.

```bash
SUITE_DIR="${HOME}/.gemini/config/plugins/fu-research-suite"
python3 "$SUITE_DIR/skills/syssec-paper-guide/scripts/fig1_search.py" --gallery --role pipeline --query "diffusion" --all --top 5
python3 "$SUITE_DIR/skills/syssec-paper-guide/scripts/fig1_search.py" --gallery --tags best --all
python3 "$SUITE_DIR/skills/syssec-paper-guide/scripts/fig1_search.py" --gallery --show tcfg-iclr2023-03
```

A gallery ID starts with `tcfg-`. A gallery record differs from the records above in four ways.

- **It has no layout description.** The record holds the title, venue, authors, links, and the figure's width and height. It has the tag `wide` when the figure is at least twice as wide as it is tall, and `tall` when its width is at most 0.8 of its height. It holds no claim, layout, or panel description, and its `annotation` field is `none`. The brief listing marks it `[no layout note]`. Open `links.gallery_image` or the paper to study the figure, and write the layout line of the card yourself.
- **It has a role only where the gallery's own label lines up.** `gallery_pattern` keeps the gallery's label. `pipeline` maps to `pipeline`, `architecture` and `framework` to `overview-framework`, `conceptual` to `concept`, `comparison` to `prior-vs-ours`, and `results` to `analysis-finding`. The mapping follows the label. Nobody inspected the figure, so check it before you rely on the role. The 1,807 `teaser` and `taxonomy` records have no role, and a `--role` search never returns them. Find them with `--query` or `--tags teaser`.
- **Its security flag is a keyword rule.** `security` is true when the title contains a word such as attack, adversarial, backdoor, jailbreak, privacy, or robust. 297 records match. `security_basis` is `title-keyword` on every record. The rule misses a security paper with a plain title, and it flags a paper that only mentions robustness.
- **Its license is unknown.** Every record has `license` set to `unknown`, because the gallery states a typical license per venue and not per figure. Read the paper's own terms before you reuse anything. Use a text layout card and original artwork, as for any figure with unclear rights.

On the same query, a record with a claim and a panel description often scores higher, because the search matches those fields too. 71 titles appear in both indexes. For those papers, use the `iclr26-`, `icml26-` or `neurips26-` record, which has the layout description. `--atlas-root` joins no Atlas metadata to a gallery record.

## Use a frozen Fig1-Atlas checkout

`--atlas-root` opens the local Git snapshot at `81c9017ecfc898fbd98cc19e0574fa9b594656b7`. It reads committed Git objects with network protocols disabled. It reads candidate metadata only after ranking. You can use the installed 324-record index without a checkout. Add `--full-atlas` only to expand the search to the pinned upstream index (17,563 records across ICLR, ICML and NeurIPS). Bundled records retain their existing security flag. Use `--all` for a layout search across fields.

```bash
SUITE_DIR="${HOME}/.gemini/config/plugins/fu-research-suite"
FIG_SEARCH="$SUITE_DIR/skills/syssec-paper-guide/scripts/fig1_search.py"
ATLAS=/path/to/local/Fig1-Atlas
python3 "$FIG_SEARCH" --role problem-setup --query "time series" --top 2 --atlas-root "$ATLAS" --json
python3 "$FIG_SEARCH" --show iclr26-5097 --atlas-root "$ATLAS" --json
python3 "$FIG_SEARCH" --role concept --query alignment --top 3 --full-atlas --atlas-root "$ATLAS" --all --json
```

The added `atlas` object reports `revision`, metadata status, caption, source paper URL, license, QC flags and the SHA-256 of the matched metadata blob. Inspect the original caption before adopting a machine-annotated role. A missing record or mismatched ID/title yields no joined attribution. A null license or null QC field means unknown; an empty QC array means the index listed no flags. A flag such as a bad crop calls for checking the cited source. Use a text layout card and original artwork when permission for a source image is unclear. The metadata hash identifies the descriptor, not an image or a measured result. Carry the enriched JSON search envelope’s `search_request` into the card: it records the literal query, tags and role, the pinned revision and the actual selection basis. The `query_or_tags` basis allows either to match a result. `--show` reads an ID directly; retain the original search envelope to document how that ID was found. A role-only search supplies a layout idea even if the legacy output calls the ranking `scored`. Only a genuine keyword/tag hit supports a claim of topical matching.

The source includes editable Matplotlib code for its ReMask demonstration; most catalog entries provide spatial descriptions and source links. Follow the record-specific license for third-party artwork. [Fixed catalog and licensing](https://github.com/pengzhangzhi/Fig1-Atlas/tree/81c9017ecfc898fbd98cc19e0574fa9b594656b7) · [Editable demonstration with synthetic results](https://github.com/pengzhangzhi/Fig1-Atlas/tree/81c9017ecfc898fbd98cc19e0574fa9b594656b7/examples/remask)
