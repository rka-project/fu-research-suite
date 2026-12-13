# Planted-defect evals

Two checks of the suite are measured here on material whose answer is known: the whole-page check (`page_check.py`) and the paragraph-contract reading check (`first_reading.py plan --contracts`). Each set has an invented text that is clean by construction, a list of defects that a script plants in it, and a key that says where each defect is. A harness runs the suite's own scripts on the planted text with the model you name and counts what was found.

The numbers are recall on planted defects and reports on controls of one invented text. Planted defects are easier to find than real ones, and the texts are short. The numbers say nothing about whether a finding on a real manuscript is right or worth acting on. Use them to see whether a check finds what it is meant to find, and to compare two models or two versions of a check on the same material.

## What is here

| Path | Contents |
|---|---|
| `layout/paper.tex` | An invented five-page, two-column paper with five figures drawn in TikZ and three tables. No image file, no real paper text. |
| `layout/defects.json` | Eight edits to `paper.tex`, at least one of each kind the page check knows except `other`, with the key of each; and three controls that are never edited. |
| `layout/plant_layout.py` | Applies the chosen edits, compiles the result, and writes the key with the page of each defect. |
| `contracts/manuscript.md` | An invented short paper in which every term is explained before it is used. |
| `contracts/contracts/` | Eight approved Paragraph Contracts, each true of the clean manuscript. |
| `contracts/map.json` | The opening words of each contract's paragraph. The harness turns them into block ids after indexing, because block ids shift when an edit removes a block. |
| `contracts/defects.json` | Five edits. Each deletes, moves or rewrites an earlier sentence, so that one contract's `entry_knowledge` is no longer supplied. The contract and its paragraph are left as they are. |
| `contracts/plant_contracts.py` | Applies the chosen edits and writes the key. |
| `contracts/reader-profile.json` | The reader every call gets: trained in the field, knows nothing of this project. |
| `run.py` | The harness: `layout`, `contracts`, and `rescore`, which scores a saved contracts run again without a call. |
| `tests/` | Unit tests for planting and scoring, and both commands end to end against a local stub endpoint. They call no model. |

## Run

Name the model; there is no default. `--runtime`, `--model` and `--config` go to the suite's dispatcher unchanged.

```sh
python3 evals/run.py layout    --model MODEL --repeats 3
python3 evals/run.py contracts --model MODEL --repeats 3
python3 evals/run.py layout    --model MODEL --defects none      # the clean paper
python3 evals/run.py contracts --runtime http --config llm.json --model MODEL --defects K01,K03
```

`layout` needs `pdflatex` (with TikZ and pgfplots, as in a normal TeX Live) and poppler's `pdftoppm`. `contracts` needs neither. Both need Python 3.9 or later and nothing outside the standard library.

One repeat of `layout` makes one call per page: six for the fully planted paper, five for the clean one. One repeat of `contracts` makes fourteen calls, one per checkpoint. A call whose answer has the wrong format is corrected by the dispatcher with up to two more calls.

Results stay local. Every file of a run goes under `--out`, by default `evals/out/<set>-<time>`, which git ignores. `results.json` there holds each repeat and the sums. The prompts, raw answers, receipts and costs of every call are beside it. Do not commit results.

After you change `contracts/defects.json`, score a saved run again. It calls no model and writes `results.rescored.json` beside `results.json`:

```sh
python3 evals/run.py rescore evals/out/contracts-<time>
```

Run the tests from the repository root:

```sh
python3 -B -m unittest discover -s evals/tests
```

## How a defect counts as found

**Layout.** The key gives each planted defect a page, a list of accepted kinds, and a list of terms. The page is read from the compiled paper, because the edits move text. An observation finds the defect when it is on that page, its kind is one of the accepted kinds, and its `where` or `what`, in lowercase, contains one of the terms. The accepted kinds are the planted kind and `other`. The two overflow defects also accept `overlap`: a table or an equation that runs out of the left column lands on the content of the right column, and a checker may honestly name either.

**Contracts.** The key gives each planted defect one or more spans: exact strings inside the contract's paragraph where the thing that is no longer supplied is used. The key also gives each defect a list of asks: regular expressions for what a reader who lacks that thing says, such as "what is the acceptance limit". A reader finds the defect when the quote of one of its issues, or of one of its cannot-place entries, overlaps a span in that paragraph and the reader's question or note matches an ask. Another question about the same paragraph does not count, and neither does another question about the same words. The second rule was added after the first run: on the clean text, readers quoted two of the five spans in every pass, but to ask something else.

The keys of the defects that were not planted are matched in the same way. With `--defects none` that is all five, so the clean run shows how often each key matches where nothing is wrong. The result names the checkpoint that raised it: `exit` is the reader that stopped at the end of the contract's paragraph, `later` is a reader on its way to a later stop. The reader at a contract's entry stops before the paragraph and cannot quote from it, so it never finds a defect under this rule. What it understood is in the contract sheet that `collect` writes, which is left for a person to compare with `entry_knowledge`.

## What the numbers mean

- **Found, missed.** Per planted defect, in how many complete repeats it was found.
- **Reported on clean pages** (layout). Every observation on a page that holds no planted defect, listed in full. These are not errors by definition: the observation may be true of the page. Read them.
- **Other observations on planted pages** (layout). Observations on a page with a planted defect that matched no key. Some are consequences of a planted defect described in other words.
- **Observations that name a control** (layout). Observations whose text names Figure 1, Table 3, or one of the closing sections, which no edit touches.
- **Not planted, its key matched** (contracts). Per defect that was not planted, in how many complete repeats a reader matched its key anyway. This is the false-match rate of the key, and it should be zero.
- **Issues, cannot-place entries** (contracts). Everything the readers raised, counted by kind. A cannot-place entry is a lead: a word the reader could not yet place. An issue is a question the reader could not answer.
- **Raised inside a control contract's paragraph** (contracts). Every issue and cannot-place entry that matched no planted key and is anchored in the paragraph of a contract that no planted defect breaks, listed in full.
- **Raised elsewhere** (contracts). Everything else that matched no planted key, also listed.
- **Complete repeats.** A repeat in which one call failed is listed and left out of the sums. When every call fails, the harness stops with exit 1 and writes no score.

Run `--defects none` with the same model before you read a planted run. Readers and checkers report things on any text. What a check reports on the clean text is its floor on this material.

## What was checked by eye, and what was not

The clean build and the fully planted build of the paper were compiled, rendered at 110 dpi, and looked at page by page: the clean build shows none of the eight kinds, and each planted defect is visible. Builds with a subset of the defects compile and get a key, but their pages were not looked at. A subset can place a float in another column, where an overflow runs into the margin and no longer covers anything.

The key matches on words, so a correct observation that names its place in an unexpected way is counted as missed, and it appears under the other observations. Read those lists before you conclude that a defect was missed.

The asks of the contract key were written after reading the answers of one model. Another model may ask the same thing in other words and be counted as a miss. When that happens, read the rows under "raised elsewhere" that quote the span, add the wording to `asks`, and run `rescore`.

## One run, 2026-12-13

One model, `claude-opus-5-5`, three repeats of each run. The result files are not in the repository.

| Run | Planted defects found | On the text with nothing planted |
|---|---|---|
| layout | 8 of 8 in each of 3 repeats | 8 observations in 3 repeats, all minor: close data curves in two plots, and a blank band at the top of one page |
| contracts | 5 of 5 in each of 3 repeats | no key matched in any repeat; the readers still raised 35 issues and 55 cannot-place entries in 3 repeats |

On the planted manuscript the readers raised 117 issues and 172 cannot-place entries in 3 repeats. A broken contract therefore shows as more items and as items that ask for the missing thing. The count alone does not point at the paragraph. The contract scores come from `rescore` with the asks described above; under the first rule, which looked only at the quote, two of the five keys also matched on the clean text.
