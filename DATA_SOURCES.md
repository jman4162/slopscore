# Evaluation data sources & licensing

slopscore separates **code** (MIT) from **evaluation data** (mixed upstream licenses) from the
**trained model** (weights licensed to match the most-restrictive *training* source). The shipped
model is trained only on permissive / CC-BY / CC-BY-SA data, so its weights stay redistributable.

## Committed corpora

- `eval/datasets/seed.jsonl` (64 rows): the original hand-authored seed (`scripts/eval/build_seed.py`).
- `eval/datasets/longform.jsonl` (180 rows, 300+ words, eval-only, not shipped in the wheel): 60
  FineWeb-Edu pages from Common Crawl dumps dated 2021 or earlier (ODC-BY, `url` per row), 60
  random Wikipedia articles from the 2023-11 snapshot (CC-BY-SA-4.0, `title`/`url` per row), and
  60 full Wikipedia articles from the AI-Cleanup category (CC-BY-SA-4.0, `title`/`url` per row).
  Subjective positives, so never used for training.
- `eval/datasets/benchmark.jsonl` (149 rows): the v0.5 benchmark (`scripts/eval/build_benchmark.py`),
  the seed plus a taxonomy-graded expansion. Labels follow `eval/RUBRIC.md` (Shaib et al.,
  "Measuring AI Slop", arXiv:2509.19163). All rows are original and hand-authored, so this set is
  committed and train-eligible. The shipped learned model is trained on it.

| bucket | label | what |
|---|---|---|
| human_good | 0 | specific, plain, factual prose (incl. simple-English and non-native slices) |
| raw_llm | 1 | LLM-style slop: puffery, trailing "-ing" analyses, parallelism, AI vocab |
| edited_llm | 1 | slop with concrete details added (harder positives) |
| human_bad | 1 | vague human marketing/SEO copy (slop patterns, not AI-generated) |
| web_quality | 0/1 | reference-style web text (0) vs boilerplate/spam (1) |

Fairness subgroups: `general`, `simple_english`, `non_native` (clean ESL-style writing, mostly
label 0, to measure the false-positive rate on competent non-native English).

## Large public corpora (fetched, not committed)

Pulled by `scripts/eval/fetch.py` into `~/.cache/slopscore/`; never redistributed. Verified mid-2026.

| source | id / access | license | label | use |
|---|---|---|---|---|
| Wikipedia AI Cleanup | category API (`wiki_aicleanup`) | CC-BY-SA-4.0 | suspected-AI (subjective) | **eval-only** real-world slop slice |
| Wikipedia AI Cleanup, tagged since 2026-07 | `fetch.py wiki_aicleanup --since 2026-07 --full` | CC-BY-SA-4.0 | suspected-AI (subjective); controls are random current articles | **eval-only**; text is the current page, which editors may have cleaned after tagging |
| Generated 2026 matched pairs | `scripts/eval/prompts.py` (prompts in `prompt_pack.json`; replies pasted from chat models by hand) | outputs governed by each model's terms; source articles as above | AI (model named per row) paired with the human source article | **eval-only**, never trains, never committed |
| FineWeb-Edu | `HuggingFaceFW/fineweb-edu` | ODC-BY | educational quality 0-5 | train + eval (web-quality proxy) |
| FinerWeb-10BT | `TurkuNLP/finerweb-10bt` | Apache-2.0 | line quality | train + eval (web-quality proxy) |
| MAGE (Li et al.) | `yaful/MAGE` | CC-BY-4.0 | authorship (not slop) | authorship-null panel only |
| HC3 (Guo et al., 2023) | `Hello-SimpleAI/HC3` | **CC-BY-NC-4.0** | authorship | **eval-only**, never trains |
| "Measuring AI Slop" | `cshaib/slop` (arXiv:2509.19163) | MIT | span-level slop | dataset not yet released (taxonomy used as the rubric) |
| FineWeb-Edu, dumps <= 2021 | `fineweb_edu_pre2022` | ODC-BY | human-good (pre-LLM by construction) | thresholds, long-form benchmark |
| arXiv full papers (Cohan et al. 2018) | `ccdv/arxiv-summarization` (`document`), `fetch.py arxiv_body_pre2018` | none declared; each arXiv paper carries its own | human, academic body text (lowercased, math as `@xmath`) | **eval-only** per-rule hit counts; never trains, never committed |
| Technical revise sources | `scripts/eval/prompts.py fetch-technical`: lead sections of 10 Wikipedia articles at their last revision before 2022 | CC-BY-SA-4.0 | human; paired with model rewrites | **eval-only**, never committed |
| ACL paragraphs and GPT-3.5 revisions (Miletic & Falk, LREC 2026) | github.com/FilipMiletic/ScientificCommunication, `data/LLM/gpt_sample_features.csv` | none declared | 3,000 human paragraphs from 2022 papers, each with a GPT-3.5-turbo "improved" version | **eval-only**, downloaded by hand for the 0.17 rule counts; never committed |
| arXiv abstracts through 2021 | `gfissore/arxiv-abstracts-2021` | CC0 (metadata) | human-good, academic | thresholds, long-form benchmark |
| Wikipedia 20231101.en | `wikimedia/wikipedia` | CC-BY-SA-4.0 | human-good ("not flagged"; snapshot postdates ChatGPT) | thresholds |
| Project Gutenberg essays | gutenberg.org ids 16643, 2944, 205, 3600 | public domain | human-good, pre-1929 register | thresholds, never pooled |
| Markdown design documents | `fetch.py design_docs`: 40 each from rust-lang/rfcs, golang/proposal, apple/swift-evolution, and kubernetes/enhancements, each pinned to its last commit before November 2022 | MIT or Apache-2.0 (Rust), BSD-3-Clause (Go), Apache-2.0 (Swift, Kubernetes) | human, raw Markdown | **eval-only** per-rule hit counts for rules that read block structure; count-only in `thresholds.py`; never committed |

The thresholds report (`scripts/eval/thresholds.py`, `docs/thresholds.md`) uses only the sources
above plus the Wikipedia AI-Cleanup positives; HC3 (CC-BY-NC) is excluded from published
aggregates as well as from training.

Notes on accuracy of the above: Wikipedia AI-Cleanup labels are subjective editor judgments (a
real-world signal, but noisy), so they are eval-only. MAGE/RAID label authorship rather than slop, so
they serve only as the authorship-null check and never as slop training data. Grokipedia is excluded (a
non-commercial clause covers part of its corpus). The web-quality sources are a proxy for slop that
measures a related construct, and they are left out of the headline numbers.

## Rules we follow

- The shipped `data/model/slopscore-v0.5.json` is trained **only** on train-eligible (non-NC,
  non-subjective) sources, currently the committed benchmark. NC and eval-only corpora are loaded
  for measurement only.
- Splits are domain/era-separated where possible to avoid leakage, since the features themselves
  derive from WP:AISIGNS (see the plan's leakage-guard notes).
- Fairness is measured per subgroup (plain/simple English, short text) and reported in
  `MODEL_CARD.md` and by `slopscore-lint fairness`. CI does not yet gate on it; the numbers are
  re-run by hand with `scripts/eval/report.py` at each release.
