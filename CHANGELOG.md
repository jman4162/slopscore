# Changelog

All notable changes to slopscore. The PyPI distribution is `slopscore-lint`; the import package
and the tool are named `slopscore`.

## 0.18.0

Two density-gated rules, coverage in every report, and a Markdown control set of design
documents. Schema 0.18.0 (`input.skipped_words`, `input.coverage`); no weight or gate changes.

A reader ran 0.17.0 on a 12,000-word strategy document that its readers found hard to read and
full of machine-writing patterns. It scored under 10, inside the range of 19 human design
documents. Their notes traced the gap to rule coverage: the document's main habits had no rule,
or a rule that fires on one narrow phrasing only. This release adds the two rules that held up
against human text and reports how much of a document the score rests on. Both rules sit in weak
dimensions, so they add findings but do not lift such a document out of "low". A weight change
waits for numbers from the new control set.

- **`PARALLEL_COMMA_NOT_DENSITY`** (low): mid-sentence ", not X" contrasts at a density that no
  human document in the corpora reaches ("Repairs follow the schedule, not the complaints").
  One contrast is ordinary English. The rule fires at 5 or more hits and 1.5 or more per 1,000
  words, and then every hit is a finding. Idioms and hedges are excluded ("not only", "not
  least", "not that it matters", "not more than 12 newton metres"), as are participial clauses
  ("He left, not knowing why"). A hit inside a `PARALLEL_X_NOT_Y` or `PARALLEL_X_NOT_Y_CODA`
  finding is not charged twice, but it counts toward the gate. "rather than" and "instead of"
  stay out for the reasons in 0.16.0. Hits inside double quotes are examples and do not count.
- **Density gates** are a rule-file feature: `min_count`, `min_per_1000`, and `defer_to` on any
  YAML rule. The scorer applies the gate again to the hits that survive suppression and
  `disabled_rules`, so suppressing enough hits removes the rest, and the findings and their
  points leave together. A test fails if a feature loads a gated rule without re-applying the
  gate.
- **`STRUCTURE_BOLD_SENTENCE_LEADS`** (low at 35% of paragraphs, medium at 50%): paragraph after
  paragraph that opens on a bold sentence ("**Repairs wait on paperwork.** A mechanic files three
  forms..."). `STRUCTURE_BOLD_DENSITY` missed this shape because each lead is short next to its
  paragraph. Only paragraphs of 8 or more words count, in documents with 10 or more of them, and
  a lead must read as a sentence: 3 or more words, ending in "." or ";". Two-word labels ("Space
  overhead.") and question-word labels ("How to check.") are left out. Counting every
  bold-opened paragraph would have put this repository's `docs/unscored-patterns.md` at 0.97.
  The Markdown ingester now records where a block's opening bold text starts and ends, with or
  without a colon.
- **Measured.** Of 2,400 human rows (1,000 pre-2018 arXiv papers, FineWeb-edu, Gutenberg
  essays, Wikipedia 2023, MAGE and long-form human rows, and 160 Markdown design documents), 0
  clear the ", not X" gate. GPT-era AI rows (MAGE, long-form, both Wikipedia AI-cleanup slices)
  clear it 0 times as well. Claude output from the maintainer's sessions clears it in 6 of 128
  plans and in none of 445 chat replies of 400 or more words, so recall is claimed for Claude
  prose only, and it is low. The bold-lead
  rule could be measured on the design documents only, because the other corpora are plain
  text: of the 141 with 10 or more paragraphs, the highest ratio is 0.05. It fires on 2 of 10
  long Claude chat replies and on none of 17 plans. Rules metrics on the benchmark, long-form,
  and both Wikipedia slices are unchanged to four decimals, `docs/thresholds.md` is unchanged,
  and `slopscore-lint fairness` output, with and without `--broad`, is identical to 0.17.1.
- **Coverage.** JSON reports carry `input.skipped_words` (prose in Markdown tables and
  blockquotes, which are not scored; code does not count) and `input.coverage`, the scored share.
  Console, Markdown, and HTML reports print the findings count and the coverage beside the score.
  They add a note when coverage is under 70%, and when a document of 300 or more words scores
  "low" with fewer than 0.5 findings per 1,000 words. Neither note changes the score.
- **`PARALLEL_X_NOT_Y` fixes.** Neither side may cross a blank line (it matched from a numbered
  heading into the paragraph below it), and a question no longer ends a slogan ("Why one index,
  not one per branch?" is an FAQ entry). The rule's corpus hits are the same before and after: 3
  Gutenberg and 5 MAGE human rows, and no AI row.
- **Human-writing signals.** "about", "around", "roughly", and "nearly" before a number no longer
  count as a hedge, because the number already counts: "about 8,600" scored twice. The rules
  metrics did not move. The opt-in `--scorer ml` path reads this dimension, and its AUROC moves
  by under 0.001 on every set; its TPR at 5% FPR on the Wikipedia AI-cleanup slice drops from
  0.467 to 0.456, one document.
- **`fetch.py design_docs`** (eval-only): 160 Markdown design documents, 40 each from Rust RFCs,
  Go designs, Swift Evolution proposals, and Kubernetes KEPs, each repository pinned to its last
  commit before November 2022. The raw Markdown is kept because the bold-lead rule reads block
  structure. `thresholds.py` treats the file as count-only, so `docs/thresholds.md` stays
  comparable.
- **Declined, with reasons.** A second bold-lead rule for epigram shapes ("N is a M", 2 to 5
  words with a verb): the shape tests need a part-of-speech tagger, and the sentence-lead test
  already counts the slogans. Scoring prose in table cells: the reader measured no score change
  from it, and it would move offsets in every Markdown file with a table, so coverage reports the
  gap instead. Counting one numeral per sentence and halving numerals under `--profile
  technical`: the counterweight is already capped at half the positive evidence, and the reader
  found that the change moved no score. A zero-weight readability section (placeholders, date
  styles, undefined acronyms, cross-reference density, hyphenation drift): 0.15.0 declined
  readability measures and TODO flags for the same reasons, and cross-references are normal in
  standards documents. Mixed date formats and undefined acronyms are now hand checks in
  `docs/unscored-patterns.md`.
- **Dogfood.** Four of this repository's documents cleared the ", not X" gate: `MODEL_CARD.md`
  (11 hits), `CHANGELOG.md`, `CLAUDE.md`, and `DATA_SOURCES.md`. The rhetorical contrasts are
  rewritten ("This is the gate working as intended, not a failure" became "The promotion gate
  exists for this case"); factual ones such as "(large corpora, not committed)" stay, and each
  file is now under the gate.
- **Known limits.** The bold-lead rule has no measured recall beyond two chat replies. Business
  memos and strategy documents may open paragraphs in bold more often than design documents do,
  and no licence-clear set of them was found to check. The Markdown ingester drops inline code,
  so "expansion, `\input` not followed" reaches the comma rule as "expansion, not followed".

## 0.17.1

The "X, never Y" participle coda. Schema unchanged (0.17.0); one rule addition, no weight or gate
changes.

- **`PARALLEL_X_NEVER_Y`** (low, core): "two survey waves with separate instruments, never
  pooled", "listed, never guessed", "can only be written, never read back". It is the antithesis
  of `PARALLEL_X_NOT_Y` with "never" in the "not" slot: a negated past participle attached to a
  phrase as a verdict, which does not say who did what. A reader found it twice in one paper,
  and this repository's `docs/thresholds.md` had it too. The comma or dash must sit directly
  before "never", so ", and never explained" stays quiet, and at most three words may follow
  before the clause ends.
- **Narrative and biography stay quiet.** The same surface is ordinary there, where "never" heads
  a finite verb: "He worked hard, never complained", "The plan, however, never worked", "She was
  single, never married". A passive participle takes no object, so "never told anyone" and
  "never read it aloud" are skipped. Intransitive pasts and adjectival forms (worked, arrived,
  complained, married, bored) and base forms ending in -ed (need, embed, shred) are excluded by
  list. The rule also skips a sentence with an earlier "never" or "always" ("never smiled, rarely
  spoke, never laughed", "always ask, never cut corners"), a sentence that opens on he, she,
  they, or I and a lexical verb, inside quotes or parentheses too ("had lived" counts as
  lexical, "have been" does not), and a sentence that opens on a short subject and a
  comma-closed aside ("The bridge, built in 1890, never collapsed"). A single line break counts
  as a space, so wrapping plain text does not add or remove a finding. Known limit: a noun
  subject with a transitive verb used intransitively ("My father left town, never called")
  fires.
- **Measured cost.** 0 matches in 5.3M words of human text: the 1,000 pre-2018 arXiv papers, arXiv
  abstracts, FineWeb-edu, Gutenberg essays, Wikipedia 2023, MAGE human rows, and the human rows of
  the seed, benchmark, and long-form sets. Claude output from the maintainer's sessions carries
  0.5 matches per 100,000 words in chat replies and 2.4 in plans. MAGE machine rows and both
  Wikipedia AI-cleanup slices match none, so recall is claimed for Claude prose only.
  `slopscore-lint fairness` output, with and without `--broad`, and the seed, benchmark, and
  long-form metrics are identical to 0.17.0.
- **Left out.** The relative clause ("two tracks that are never pooled"): Claude's six uses in
  the same sessions are ordinary English ("a branch that was never pushed"). The ", not
  <participle>" form (", not pushed", "cancelled, not failed"): Claude writes it 5.5 times per
  100,000 words against 0.08 in human text, but most of those hits are status notes in chat
  replies, so it needs its own count before it gets a rule.
- **Dogfood.** The repository's prose used the coda eight times, for example "reported
  separately, never pooled" and "never folded into the `slop_score`". All are rewritten.

## 0.17.0

LaTeX input, technical-writing rules, and object negation. Schema 0.17.0 (new `exposition_tropes`
and `object_negation` dimensions and the `latex` source type). Two new dimensions: eight core and
four broad rules for exposition tropes, three core and two broad for object negation. No change to
any existing rule, weight, or gate.

The rules come from an editorial checklist for AI-revised technical books, shared with the
maintainer as an agent skill. It lists 27 patterns. The five it shares with WP:AISIGNS (puffery,
vague attribution, filler, "-ing" tails, uniformity) already fired in 0.16.0. Of the other 22,
one example sentence each run through 0.16.0 matched a rule for one ("This distinction matters",
`META_PROSE_ATTRIBUTE_SUBJECT`).

- **LaTeX input.** `scan` reads `.tex` files, in batch and `--recursive` walks too. The reader
  keeps paragraphs, section titles (as heading blocks), `\item` text, captions, and footnotes, and
  drops the preamble, comments, verbatim and listings, tables, TikZ, the bibliography, and
  `quote` environments. A formula becomes one backticked token, which the specificity feature
  counts as a concrete item, so math-dense prose does not read as generic. `\cite` becomes `[1]`
  and `\ref` `(1)`. Section titles never trigger the Title Case structure rule, since IEEE and
  ACM house style requires it. `% slopscore-disable-next-line RULE` works as the HTML comment
  does in Markdown, and a `% slopscore-disable-file` above `\documentclass` applies to the whole
  file. As in TeX, a comment-only line inside a paragraph does not end it, and a commented-out
  `\end{document}` does not end the scan. `\verb` text and `\url`/`\href` addresses pass through
  untouched, so `\verb|50%|` and `a%20b` are not read as comments. `\input` is not followed.
- **`exposition_tropes`** flags an economic metaphor for a result (`EXPO_ECONOMIC_METAPHOR`: "what
  the second stage buys"), findings in counted packages (`EXPO_COUNTED_PACKAGE`: "Three patterns
  emerge."), a misconception set up for correction (`EXPO_MISCONCEPTION_REVEAL`, both sentences
  required), an answer to an objection nobody raised (`EXPO_UNRAISED_OBJECTION`), a promised
  one-sentence summary (`EXPO_ONE_SENTENCE`), staged questions (`EXPO_QUESTION_STAGING`, colon
  required), approving adjectives in place of a property (`EXPO_MORALIZED_PRECISION`: "honest
  baselines"), and formula headings (`EXPO_HEADING_FORMULA`: "What the theorem says", "Why it
  holds", "Data beats architecture"; matched only on a block of its own). `--broad` adds "Back
  to X." transitions, "every conceivable", "is about X, not Y", and "more X is not always better".
- **Why a new dimension.** The `academic` and `technical` profiles set `metadiscourse` to 0.5 and
  `insight_signaling` to 0.6. Rules placed there would score weakest on papers, where these
  tropes appear. `exposition_tropes` is 1.1 for both and 0.8 for `marketing` and `social`. Like
  `metadiscourse` it is neither weak nor corroborating.
- **Measured cost.** Counted against about 5,600 human documents: 1,000 pre-2018 arXiv full papers
  (new eval-only source `fetch.py arxiv_body_pre2018`, 4.7M words), 3,000 paragraphs from 2022 ACL
  papers (Miletic & Falk, LREC 2026), and every cached corpus and fairness slice. One core rule
  matched one arXiv paper ("three ideas stand out as the guiding principles"); no other core rule
  matched any human document. `slopscore-lint fairness` output is identical to 0.16.0, and
  benchmark (AUROC 0.861, TPR at 1% FPR 0.329) and long-form (0.708) metrics are unchanged.
- **Recall is unmeasured.** The GPT-3.5-turbo revisions of the same 3,000 ACL paragraphs do not
  match any rule either: they polish sentences within one paragraph, and these tropes are
  document-scale.
  Every rule is low severity until a current-model slice measures it. The prompt pack gains a
  technical section for that: 10 articles in statistics, signal processing, and electromagnetics,
  each with a write prompt (from fact notes) and a revise prompt ("Improve the exposition of the
  following section") over the article's lead section at its last revision before 2022.
  `prompts.py fetch-technical` downloads those sections; they stay out of the repo.
- **Left out, with reasons.** Promises about the next chapter: 77 of 400 human arXiv papers say
  "in the next section". "This is not a coincidence" and "This is not a contradiction": ordinary
  in proofs (2 of 400 papers for the first). "honest confidence intervals" and "honest forest":
  statistics terms. "How it works" and "What this means" as headings: ordinary in human documents.
  Mirror sentences, estimators with intentions, repeated caveats, recap boxes, and branded
  procedures cannot be told from good writing with a pattern; each is a hand check in
  `docs/unscored-patterns.md`.
- **Docs.** New `docs/technical-writing.md`: scanning a paper, the profile, each rule with a
  replacement, a pre-commit setup for `.tex`, and a baseline built from one's own pre-2022 papers.
- **Fix.** `prompts.py import --with-human` no longer crashes when a source corpus is not cached;
  it skips that corpus with a warning. A revise reply imported before `fetch-technical` has run
  is reported as skipped instead of dropped without a message.
- **Fix.** `scripts/eval/thresholds.py` with no `--dataset` crashed on the unlabeled
  `technical_sources.jsonl` that `prompts.py fetch-technical` writes to the cache, and would have
  pooled the lowercased arXiv full-text corpus, which is kept for per-rule counts, into the human
  percentiles. It now reads only labeled files and skips `arxiv_body_pre2018.jsonl`.

### Object negation

The maintainer asked for a check on sentences such as "the tip screen adds no service charge" and "the
flag changes nothing", and for the plain form in their place: "does not add a service charge",
"did not change anything". Linguists call the first form no-negation and the second not-negation
(Tottie 1991). No-negation is ordinary with *be*, *have*, and existential *there*; with an action
verb, human prose negates the verb.

- **`object_negation`** flags an action verb negated through its object: `NEG_ACTION_NO` ("the
  plugin adds no latency", "the card charges no fee"), `NEG_ACTION_NOTHING` ("the flag changes
  nothing", "keeping it costs nothing"), and `NEG_NEEDS_NO` ("the migration needs no downtime").
  Each finding's explanation gives the not-negation rewrite. A base form counts only after a modal
  or "we", "you", or "they" ("would add no", "we change nothing"), so a recipe's "add no salt"
  stays quiet. `--broad` adds reporting and stative verbs, which human writers also use:
  `NEG_REPORTING_VERB` ("found no matches", "says nothing about") and `NEG_GENERIC_VERB`
  ("requires no setup", "does nothing").
- **Measured cost.** 8.6M words of human text: the cached corpora listed above, plus about 3,000
  general-web pages and 1,600 FineWeb-edu pages from Common Crawl dumps dated 2021 or earlier,
  sampled for this count and not committed. The core rules matched 12 times (0.14 per 100,000
  words) in 12 of about 7,100 documents. The 1,000 arXiv papers matched none after "costs no
  generality" was excluded. `slopscore-lint fairness` output, with and without `--broad`, is
  identical to 0.16.0.
- **Measured recall, on Claude only.** About 700,000 words of Claude output from the maintainer's
  own Claude Code sessions (not committed) carry 15 core hits per 100,000 words in plans and 27 in
  chat replies; 23 of 122 plans contain at least one. GPT-era AI text (MAGE machine rows,
  Wikipedia AI-cleanup articles) does not match any core rule, so benchmark and long-form metrics do not
  move. The broad tier matches 2.4 per 100,000 human words (the arXiv papers contain 29 "shows
  no" and 24 "found no") against 24 to 41 in Claude output, which is why it is opt-in.
- **Scoring.** Every rule is low severity, and the dimension weight is 1.6. Like
  `exposition_tropes` it is neither weak nor corroborating. `marketing` and `social` set it to 0.8
  ("charges no annual fee" is product copy; "that changes nothing" is speech). At Claude's average
  rate of one hit per 3,800 to 6,700 words, the dimension lists findings more than it moves the
  score; the README shows how to list or gate on these findings alone.
- **Never matched.** "has no", "is no", "there is no", "contains no"; comparatives ("costs no more
  than"); the exclusive "nothing but"; the noun "cost" ("low cost no frills"); finance and time
  collocations ("earns no interest", "pays no dividend", "spent no time"); and idioms ("makes no
  sense", "loses no time", "pays no attention", "needs no introduction"). Not built: an automatic rewrite. The article ("a", "any",
  or none) depends on the noun, and the better fix often restructures the sentence.
- **Dogfood.** This repository's docs, docstrings, and comments used the construction 22 times (9
  core, 13 broad), for example "the committed model needs no retrain". All are rewritten.

## 0.16.0

The October 2026 WP:AISIGNS revision and Graphite's 2026 study. Schema unchanged (0.14.0).
Fourteen rule changes, no weight or gate changes, and a measured statement that the rules do not
yet work on 2026 output.

The October 2026 revision of Wikipedia's *Signs of AI writing* lists as the most common new signs
Markdown, AI edit summaries, disclaimers about source availability, vague "associated with"
wording, and canned emphasis on media coverage, and it files em dashes, knowledge-cutoff phrases,
and "In summary" as historical. One example sentence per section run through 0.15.0 got no hit
for most of the newer patterns.

- **New evaluation slices.** `fetch.py wiki_aicleanup --since 2026-07` keeps only the monthly
  "suspected AI-generated" subcategories from that month on and writes a separate file, so the
  undated slice stays reproducible. `scripts/eval/prompts.py` and `prompt_pack.json` build a
  matched-pair slice without API keys: 16 fact-note prompts written from pre-2022 FineWeb-edu and
  2023 Wikipedia articles, pasted into chat models by hand, with `prompts.py import` turning the
  replies into a labelled file. `report.py` reports both when they are cached.
- **The rules do no better than chance on 2026 Wikipedia text.** On 90 articles tagged from July
  2026 on, against 90 random current articles, rules AUROC is 0.484 before and after this
  release. None of this release's new rules fires on that slice. Editors may have cleaned a
  page after tagging it, and random current articles can contain AI text, so this is weak
  evidence; it is also the only 2026 evidence slopscore has. `MODEL_CARD.md` and
  `docs/limitations.md` now say so.
- **`RESIDUE_TEMPLATE_SLOT`** (low, same id) adds named slots ("[Year]", "[Founder Names]", "[Your
  Name]", "[Your Email Address]", "[Article Title 1]", "[brief reason]", "[link to the revised
  article]"), "(Add your channel URL here)", "2025-XX-XX" dates, and SCREAMING citation tokens
  ("INSERT_SOURCE_URL_30", "PASTE_SPOTIFY_TRACK_URL_HERE", "SOURCE_PUBLISHER"). The names are an
  explicit list because a generic "[Title Case]" pattern matched Reddit link labels in 19 MAGE
  human rows.
- **`RESIDUE_VENDOR_MARKUP`** (high, same id) adds `utm_source=openai`, `utm_source=copilot.com`,
  `referrer=grok.com`, and `grok-card`. **`RESIDUE_FOOTNOTE_ARROW`** (low) flags the "↩" back-link
  that survives when rendered chat footnotes are copied as text.
- **`RESIDUE_LIMITED_INFORMATION`** (same id) adds "aren't widely documented", "limited in the
  provided search results", "keeps her personal life private", and "My analysis is based on".
- **`RESIDUE_BELOW_IS`** (medium): "Below is a detailed overview", a ChatGPT opener in Sun et al.
  (ICML 2025). Clause-initial and an adjective is required, so "Below is a list of the 2019
  results" stays quiet.
- **Current-model frames from Graphite** (September 2026; 10,000 human against 90,000
  matched-length model articles, a tell had to reach twice the human rate), all low until a 2026
  corpus measures recall: `INSIGHT_MATTERS_BECAUSE` ("This matters because", 357x the human rate
  in GPT-6 Astra output), `PARALLEL_IS_NOT_SIMPLY` ("the X is not simply", 576x),
  `PARALLEL_LESS_ABOUT_MORE_ABOUT` now also "less like X and more like Y" (105x),
  `FORMULAIC_LESSON_FRAME` now also "Together, these" (95x), `FORMULAIC_MODEL_TRANSITION` ("adds
  another dimension", 117x), `SIGNIF_SINGLE_MOST`, and `CANDOR_IS_GENUINELY` ("is genuinely the
  hard part"; Opus 5 used "is genuinely" 1,021 times against 4 in the human set).
  `FORMULAIC_DESPITE_CHALLENGES` now also matches "faces several challenges".
- **`META_REVISION_DELTA`** (low): "What holds up:", "What was wrong:", and "does not survive
  contact with the data", the revision scaffolding a June 2026 post described in Claude output.
  Gated to data nouns so "no plan survives contact with the enemy" stays quiet.
- **Measured.** Across 1,529 human documents (MAGE, FineWeb-edu, arXiv, Gutenberg, two Wikipedia
  sets, the benchmark, and both fairness slices) the new rules and new arms match 1 human row,
  a FineWeb-edu "Together these" (`FORMULAIC_LESSON_FRAME`). The `simple_english`
  and `non_native` fairness output is unchanged. Benchmark AUROC 0.857 to 0.861; TPR at 1% FPR
  unchanged at 0.329; long-form unchanged; `docs/thresholds.md` unchanged. Most new rules match
  no AI row either, because every older corpus predates them, so this release measures their
  false-positive cost and not their recall.
- **Declined, with numbers.** A general "Y rather than X" rule: 63 human and 29 AI documents in
  the older corpora, and the 8 hits in the 2026 slice are ordinary contrasts. Vague association
  ("is associated with", WP:AICONNECT): 14 human and 7 AI documents, 2 of the 90 tagged 2026
  articles. Corrective disclaimers ("should be treated as X rather than Y", "does not
  establish"): no hit in any slice, including the 2026 one. Letter openers ("I hope this message
  finds you well", "I apologize for any inconvenience"): ordinary business and ESL email, and
  prompt residue carries the largest weight. Single words from Graphite's lists (deliberate,
  incredibly, profound, every single): more human than AI documents in our corpora. Sentence
  length bands and punctuation variety: they also describe simple and non-native English, and
  the burstiness feature reverted in 0.x raised non-native FPR from 0.00 to 0.17. All of these
  are now hand checks in `docs/unscored-patterns.md`.
- **Eval outputs no longer record local paths.** `eval/results.json`, `eval/thresholds.json`,
  and `eval/lexicon_candidates.yaml` had stored absolute paths including the maintainer's home
  directory. They now store repo-relative or `~/` paths. A stray coverage database
  (`.coverage 3`, committed in 0.2) is removed for the same reason.

## 0.15.0

Document-wide repeats and five rule fixes. Schema unchanged (0.14.0).

A reader ran 0.13.0 on a 5,000-word internal design document. It scored 7.9 "low", and a human
reader still found it inflated and repetitive. Their notes listed thirteen gaps. This release
fixes the two false positives they found, adds the four rules that can be written without
flagging good prose, and documents the rest as checks to do by hand.

- **`RESIDUE_KNOWLEDGE_CUTOFF` false positive.** The pattern made "my" optional and accepted a
  bare "is", so "Historical training data is sparse for this sensor type" was charged as a
  high-severity assistant disclaimer. That sentence alone scored 85.4; only abstention kept the
  label at "mild". The rule now needs "my" and a date-limit phrase ("my training data only goes
  up to", "my knowledge cutoff"). "The model's knowledge cutoff is April 2024" no longer fires.
  Same rule id.
- **`REDUNDANT_ADJACENT_PAIR` on link lines.** The Markdown ingester appends a link's URL to its
  text, so two adjacent link lines with different labels matched on their shared host and path.
  URLs are now removed before comparing, and a line left with fewer than three content words is
  never redundant.
- **`REDUNDANT_REPEATED_SENTENCE`** (low, finding): a sentence of 15 or more words that repeats
  an earlier, non-adjacent one, verbatim or with a word or two changed. Adjacent comparison could
  not see a sentence copied from the summary into the last section. Candidates share a word
  5-shingle; a candidate counts at 0.85 token alignment. Headings, list items, and quoted text
  are skipped. The finding anchors on the later copy only, and the explanation quotes the
  opening of the earlier one. The redundancy score is now the larger of the adjacent-pair
  fraction and a repeat term that reaches 1.0 at four repeats.
- **Redundancy follows filter-then-score.** `Redundancy` implements `score_spans` and
  `rule_ids`, so both REDUNDANT_* ids are valid suppression names, and disabling a redundancy
  rule now removes its points as well as its evidence. Before, disabling
  `REDUNDANT_ADJACENT_PAIR` hid the summary span and left the score unchanged.
- **`RESIDUE_TEMPLATE_SLOT`** (low): unfilled template slots such as "[X date]", "[$X]",
  "[N hosts]", "[XX%]", and "[Company Name]". It is low because prompt_residue carries the
  largest weight: at medium, two slots appended to 40 clean long-form human documents moved the
  median score from 7.6 to 21.5 and put 3 above 50. At low the median is 12.2 and none passes
  50. A lowercase or lone "[x]" task box, "[X-ray]", "[1]", and "Louis [X]" do not match. TODO
  and TBD markers are deliberately not flagged: people leave them in their own drafts.
- **`PARALLEL_NOT_MERELY_BUT`** now matches "not simply X, but Y", with an 80-character window
  (was 60). The reader guessed a typo in their document hid the hit; the rule only knew
  "merely". "not just X, but Y" was tried and dropped: it matched 6 human rows and 2 AI rows
  across MAGE, FineWeb-edu, and the benchmark.
- **`FORMULAIC_LESSON_FRAME`** (low): "the larger lesson is", "this case illustrates how", and
  clause-initial "Taken together,". "This example illustrates the use of a for loop" and "the key
  lesson from the outage" stay quiet.
- **Measured.** Long-form AUROC 0.7033 to 0.7081 and PR-AUC 0.5913 to 0.5986; TPR at 1% FPR is
  unchanged at 0.1333. wiki_aicleanup AUROC 0.7461 to 0.7516, TPR at 5% FPR 0.322 to 0.344. The
  benchmark and the `simple_english` and `non_native` fairness slices are unchanged. Across the
  cached corpora and the long-form set (which shares rows with two of them) the repeat rule
  fired in 22 AI-labelled and 7 human documents; the largest
  human change was 10.3 to 15.6, and every one stays "low". The cutoff, template-slot, and
  lesson-frame rules fire on no corpus row, so their benefit is not measured here. In
  `docs/thresholds.md` the clean P99 rises by 0.2 to 0.9 points per profile; the recommended
  cutoff and its FPR are unchanged.
- **Declined, with reasons.** A business-memo profile (profiles only reweight what the rules
  find, and this document had almost no findings), readability formulas (they measure sentence
  and syllable length, and penalize technical vocabulary), term-frequency outliers (topic words
  recur by nature; `calibrate` covers per-author drift), section-overlap thesis detection (a
  key term in every section is term consistency), and checks that a headline figure is derived
  (needs semantics).
- **Docs.** `docs/unscored-patterns.md` lists ten document-level patterns slopscore does not
  score, why, and how to check each by hand. `docs/limitations.md` says a low score does not
  mean a document is ready. `docs/configuration.md` has a table of every profile multiplier,
  checked against `scoring/profiles.py` by `tests/test_profile_docs.py`.

## 0.14.3

The "earns its place" metaphor. Schema unchanged (0.14.0); two rule additions, no weight or
gate changes.

- **`INSIGHT_EARNS_ITS_PLACE`** (medium, core): "An intervention earns its place by beating a
  feasible alternative", "Make active bets earn their place", "BOXX earns a place in a cash-heavy
  portfolio". The metaphor says a standard was applied without stating it. A reader flagged three
  uses in one essay, which scored no span findings. Sports selection, admissions, and legacy
  prose use the phrase literally, so the rule fires only under a modal with "its", a causative
  with a non-person object, the habitual present followed by by/through/when/only/if/because, or
  a place in a portfolio, toolkit, workflow, stack, pipeline, codebase, routine, or allocation.
  Past-tense "earned" fires only in that last arm. Known limit: "players earn their place by
  training hard" fires, because the rule cannot see the subject. Zero hits on the fairness
  slices; eval output unchanged.
- **`INSIGHT_BROAD_EARN_PLACE`** (low, `--broad`): the bare phrase, including "earned a place"
  and "earns its keep". It skips spans the core rule charges.

## 0.14.2

Argued op-ed rhetoric. Schema unchanged (0.14.0); five rule changes, no weight or gate changes.

A reader flagged a 405-word explainer post on agentic bank runs as model-written from its
rhetoric. v0.14.1 scored it 8.1 "low" with no span findings: every phrase they named missed a
rule on a technicality.

- **`INSIGHT_STRONGEST_VERSION`** (medium, core): "the stronger/strongest/best version of this
  argument", "the strongest version of it", and "the objection deserves a fair hearing". The
  phrase announces charity to the other side instead of stating their argument. Gated to an
  argument noun or a bare this/that/it, so "the stronger version of the drug" stays quiet. The
  bare phrase is `INSIGHT_BROAD_STRONGEST_VERSION` under `--broad`, which skips the objects the
  core rule already charges.
- **`PARALLEL_X_NOT_Y_CODA`** (low): "..., but it's a cost, not a collapse." `PARALLEL_X_NOT_Y`
  only matched a sentence-initial slogan. Both sides need an article, and a sentence-initial
  slogan is left to the old rule so one span is never charged twice.
- **`PARALLEL_THATS_X_ITS_NOT_Y`** (low): "That's a legitimate risk for specific banks. It is not
  a system-wide run." The first sentence must open on that/this.
- **`META_ARGUMENT_SETUP`** (low): "The argument goes like this." Also added to the run
  detector's marker list.
- **`FORMULAIC_WORTH_NOTING`** now matches "worth remembering", "worth keeping in mind", and
  "worth bearing in mind". Same rule id.
- **Measured.** Before tightening, the two parallelism rules matched 5 MAGE rows, all human, and
  no AI rows; the article and that/this requirements remove all 5. That check used the same
  rows the rules were tuned against, so it is not an independent false-positive estimate. None
  of the new rules fire on the `simple_english` or `non_native` slices, on arXiv, FineWeb-edu,
  Gutenberg essays, or wiki_2023. Seed-set eval is unchanged (rules TPR at 1% FPR 0.706).
- **The label does not change, on purpose.** The post now shows five findings and scores 11.3,
  still "low". Parallelism is a weak dimension and one medium insight hit in 405 words is 0.08,
  below the corroboration ramp. The post is dense with specifics (rates, SVB, the reverse repo
  facility) and its author has written in this register for years; "argue the other side, then
  concede narrowly" is ordinary op-ed practice. `tests/test_op_ed_rhetoric.py` locks in both the
  findings and the conservative label. No local corpus holds current-model op-eds or human
  pundit blogs, so raising the weight of this register would be a guess.

## 0.14.1

ASCII dashes. Schema unchanged (0.14.0).

- **ASCII dashes count as dashes.** `FORMATTING_EM_DASH` counted only the Unicode em and en dash,
  so the same habit typed as `--` scored nothing. Models writing into terminals, commit messages,
  and code comments type `--`, and swapping one for the other is a known way to strip the tell.
  Two forms now count toward the dash-to-comma ratio: two or three hyphens with a space on each
  side between words ("the model -- which was new -- failed"), and two or three hyphens between
  two lowercase letters ("the plan--simple--worked"). CLI flags, `<!--` and `-->`, rule lines,
  numeric ranges, decrements, and capitalized compounds such as "Wenner--Gren" do not count: in
  the long-form corpus, three of the four unspaced human uses were names or titles. A spaced
  single hyphen is not counted. The rule id is unchanged, and the summary span still anchors on
  the first Unicode dash when a document has one, so `--baseline-file` fingerprints do not change
  for documents that already fired. `PARALLEL_NOT_EMDASH_ITS` also matches "is not X -- it's Y".
- **Measured cost.** Long-form AUROC 0.7048 to 0.7033 and PR-AUC 0.5933 to 0.5913; TPR at 1% FPR
  is unchanged at 0.1333. In that corpus `--` appears in 7 of 120 human documents and 1 of 60 AI
  documents. Those rows are older text than the ASCII output this change targets, so the corpus
  measures the cost and not the benefit. The benchmark and both fairness slices contain no dashes
  of any kind, and their numbers are unchanged.

## 0.14.0

Metadiscourse. Schema 0.14.0 (new `metadiscourse` dimension).

- **`metadiscourse`**: writing that refers to the text rather than to its subject. Hyland's
  (2005) *interactive* metadiscourse: frame markers ("in this section we will discuss"),
  endophoric markers ("as noted above"), code glosses ("put simply:"), and prose-grading ("the
  defensible version is"). The interactional half was already covered: hedges by
  `weasel_attribution`, boosters by `significance_inflation`, attitude markers by
  `performative_candor`. Ten core rules, three in an opt-in `--broad` tier. Weight 2.0,
  `academic` and `technical` 0.5, `blog` 1.15, `social` 0.9. Excluded from the ML `FEATURE_ORDER`.
- **Concentration, not just rate.** Every phrase pack scores hits per 100 words, which cannot see
  this defect in long-form prose: the passage that prompted the dimension saturates
  `formulaic_structure` at 1.0 at 123 words and scores 0.064 at 3,373. The dimension scores
  `max(rate, concentration)`, where concentration is the longest run of consecutive
  *evidence-free* metadiscourse sentences, mapped `{2: 0.35, 3: 0.55, 4: 0.75, 5+: 0.90}` and
  independent of document length. A 3,307-word document with one buried three-sentence run reads
  0.55, and `--by-paragraph` puts that paragraph at 62.5 against ~10 for every other one.
- **The evidence gate.** A marker only counts when its sentence contains no name, number, date,
  URL, or identifier. "In summary, Japan took 34 years to recover from 1989" is a real summary
  and is exempt; "Precision matters here because the counter-argument will not survive sloppy
  phrasing" is not. This is the fairness gate as much as the precision gate: ESL and
  simple-English writers use restatement scaffolding over concrete facts, and those sentences
  carry facts. `concrete_evidence_count()` gained an opt-in `spelled_numbers` flag for it, used
  only here; `genericity` is calibrated against the digit-only count and is unchanged.
- **A terminal-recap rule was built and then dropped.** It flagged a closing section that both
  announced itself as a summary and restated the body, implementing a report line the spec has
  listed since v0.1. It did not change any of the three eval sets, and review found it
  could not do the job: shared vocabulary is not shared claims, and against a body of dated
  market facts a closer offering generic new advice scored 0.385 while a close paraphrase scored
  0.333. It also charged most for exactly the fact-restating sentences the dimension's own
  fairness gate exempts. Not shipped.
- **`INSIGHT_LOAD_BEARING` matches the predicative form.** It matched only "load-bearing
  <prose-noun>", so "This distinction is load-bearing" (the commoner form, and the one in this
  repo's own CLAUDE.md) went unflagged. The engineering sense stays quiet.
- **Eval.** Eight `label 0` rows added to `benchmark.jsonl` across `general`, `simple_english`,
  and `non_native`. Negatives only, on purpose: rows written to contain the constructions the
  rules were written to match would raise TPR without measuring anything. They found two real
  defects, both fixed here: a single low-severity marker saturating the dimension in a
  short document (the density denominator is now floored at 100 words), and code glosses firing
  over concrete facts. No `META_` rule fires on either fairness slice; `general` and
  `non_native` FPR stay 0.00.
- **Density floor, opt-in.** `per_hundred_words` amplifies a 16-word document 6.25x, so one
  low-severity hit saturates a dimension at 1.0. `metadiscourse` opts into a 100-word floor
  because it is the one dimension that is neither weak-damped nor corroborating. Applying the
  floor to every dimension was tried and reverted: it *raised* scores on short text carrying human
  signal (a saturated slop dimension cannot fall further while the negative `human_writing_signals`
  counterweight is shrunk: 75.4 to 80.0 on a 36-word paragraph) and it inverted `--by-paragraph`
  ranking, which tracks density rather than hit count (a 57-word mild paragraph outranked a
  16-word dense one). Both are worse than the false positive it fixed.
- **Known limitation, not fixed.** The residual `simple_english` FPR of 0.05 is
  `FORMULAIC_SIMPLY_PUT` firing on "In other words, you need two coins before you get on" at 66.0,
  a pre-existing false positive in a shipped rule, made visible because these rows exercise it. It
  is also what takes the benchmark's headline `TPR@1%FPR` to 0.329, by raising the 1%-FPR
  operating point; with `metadiscourse` disabled the same set gives the same threshold and the
  same TPR. Fixing it needs its own calibration pass, not a floor bolted on at release time.
  `longform` (0.133) and `wiki_aicleanup` (0.111) are unchanged.
- **`insight_signaling` now skips quoted text.** `InsightSignaling` was the one quote-sensitive
  pack without `skip_quoted=True`, so a style guide, critique, or prompt log that *quotes* an
  insight-signaling phrase was charged for writing it; this repo's own README flagged on the
  sentence documenting `INSIGHT_LOAD_BEARING`. Scores and `INSIGHT_*` findings on corpora
  containing quoted examples will drop relative to 0.13.0, and a `--baseline-file` built on
  0.13.0 will report those findings as resolved.
- **Hard-wrapped prose is handled conservatively.** pysbd ends a sentence at every line break, so
  hard-wrapped text (code comments, commit messages, plain-text files) arrives as fragments, and a
  clause-initial marker matched against a fragment fired mid-sentence: a wrapped paragraph with no
  metadiscourse in it escalated to a run finding. A paragraph that contains a line break or an
  HTML comment now contributes no sentence to a run, and a marker in it is judged against the
  evidence in the whole paragraph. Clause-initial metadiscourse patterns share one anchor
  (`{CLAUSE_START}` in the YAML) that refuses a line break after a bare word. Markers inside an
  HTML comment are not charged. The clause-initial rules that shipped in 0.13.0 keep their
  anchors. The release sweep wraps every plain-prose corpus document at 60 columns and again after
  every bracket, quote, colon, and semicolon, and does not find any added metadiscourse finding.
- **Known limits of `metadiscourse` on line-structured text, not fixed in 0.14.0.** Found in
  review. Turn the dimension off with `disabled_dimensions` if they matter for your input.
  - A hard wrap inside a quoted marker phrase can add a finding, because quotation marks are not
    paired across a line break.
  - A paragraph carrying an HTML comment, including a suppression comment for an unrelated rule,
    forms no run, and a fact anywhere in it exempts its evidence-gated markers.
  - Text that separates paragraphs with single newlines, such as extracted web articles, forms no
    run, and one fact in it exempts every evidence-gated marker.
  - A clause after an unpunctuated heading line, a colon, or a semicolon is not anchored.
  - A long single-newline document dense with markers scans slowly: 400 marker sentences take
    about 5 seconds, against 0.5 seconds when the same sentences share one line.
- **Disabling a run's licensing rule removes the run.** `disabled_rules` and inline suppression
  filter by rule id after extraction, so silencing the one `META_` rule inside a run left the
  `META_RUN_OF_META_SENTENCES` finding in the report at medium severity while the dimension
  scored 0.0, and `--fail-on medium` exited non-zero for a rule the user had turned off. A
  `SpanPruned` hook in `features/base.py` runs after the scorer's filter for exactly this.
- **`marketing` profile: `metadiscourse` 0.8.** It was the one profile with no entry, so it
  defaulted to 1.0 in the genre where "TL;DR:" and "Key takeaways:" are native register.
- **`metadiscourse` corroborates nothing.** It is in neither `WEAK_DIMENSIONS` nor
  `CORROBORATING_DIMENSIONS`. Weak means damped to 0.3 when alone, which is the failure it exists
  to fix; but left in the derived corroborating set, its length-invariant concentration term
  clears the gate by itself, and three meta sentences took an otherwise identical 600-word
  document from 46.4 "mild" to 97.6 "severe" by counting every weak dimension at full weight.
  `weights.py:NON_CORROBORATING_DIMENSIONS` is the new subtraction.

## 0.13.0

Detection coverage. Schema 0.13.0 (new `structure_tells` dimension).

- **`structure_tells`**: the chatbot Markdown shape, scored from block metadata the Markdown
  ingester now records (`Document.blocks`, offsets in the extracted prose). Rules:
  `STRUCTURE_EMOJI_HEADING`, `STRUCTURE_INLINE_HEADER_LIST` (three or more `**Label:** text`
  bullets in a row), `STRUCTURE_SKIPPED_HEADING_LEVEL`, `STRUCTURE_THEMATIC_BREAKS`,
  `STRUCTURE_BOLD_DENSITY`, `STRUCTURE_TITLE_CASE_HEADING`. Weak-alone, softened for
  `technical` (0.7) and `academic` (0.8), boosted for `marketing` (1.1). A plain README with
  headings and bullets scores 0 on it. Excluded from the ML `FEATURE_ORDER`.
- **Pasted Markdown is Markdown.** Text with two or more Markdown lines (headings, list markers,
  fences, bold runs) is routed through the Markdown ingester, so "Let's **dive into**" on stdin
  now fires the same rule it fires in a `.md` file, tables and code are dropped, and the structure
  tells are scored. The report's `source_type` says `markdown` in that case.
- **Quoted speech is not the author's voice.** Straight or curly double-quoted spans are skipped
  by the performative-candor, unsupported-claims, and attribution packs; a character may say
  "honestly" and "everyone knows" without the narrator being charged.
- **Cadence on prose only.** Headings and list items are excluded from sentence-length
  uniformity, so a bullet list no longer reads as monotone prose.
- **Phrase coverage.** New formulaic rules for "it's worth noting", "that said", "simply put",
  "make no mistake" / "the reality is", "imagine a world where", "embark on a journey", "despite
  these challenges" / "challenges and future prospects"; "Let's unpack" / "take a deep dive" /
  "break it down" join `FORMULAIC_LETS_DELVE` (with a concrete-object exclusion); "to sum up",
  "all in all", "in summary", "at the end of the day" join the closer rule (clause-initial with a
  comma, so "in summary judgment" is untouched); "Here's the thing." without a colon fires.
  Negative parallelism gains the contraction form ("this isn't just a tool, it's a movement") and
  the sentence-boundary form ("It's not about speed. It's about clarity."). Prompt residue gains
  chatbot openers ("Great question!"), offers of more help, knowledge-gap disclaimers, and vendor
  citation markup (`contentReference`, `oaicite`, `turn0search`, `[cite: N]`, `grok_card`,
  `utm_source=chatgpt`), all at high or medium severity.
- **Human-signal cap.** The negative human-signal logit is clipped to half the positive evidence
  sum. Appending five sentences of dates and counts to intact slop used to take 81 down to 25.
- `slopscore-lint fairness --broad` audits the broad tier (previously unmeasured), and the
  command counts rule hits only (summary spans were being listed as over-threshold rules).
- `scripts/eval/lexicon.py` derives slop-lexicon candidates from corpora by document-frequency
  ratio with a proper-noun filter, the slop-forensics method. On the 790 LLM-labelled documents
  available (MAGE machine text, flagged Wikipedia articles) against 1,120 human documents, no
  n-gram clears a 4x ratio in ten or more documents, so nothing was promoted into
  `markers.yaml`; the candidates file is `eval/lexicon_candidates.yaml`. A larger corpus of
  current-model output is the prerequisite.
- Not done: an elegant-variation (synonym-cycling) feature. The Wikipedia guide lists it as an
  outdated indicator, and a WordNet-free heuristic would add a weak dimension for little gain.

## 0.12.0

Thresholds from data, and the first long-form evaluation.

- **`docs/thresholds.md`** (generated by `scripts/eval/thresholds.py`): per profile, the score
  distribution of 522 human-good documents of 100+ words (FineWeb-Edu pages from Common Crawl
  dumps dated 2021 or earlier, arXiv abstracts through 2021, random 2023 Wikipedia articles; pre-
  1929 essays reported separately and never pooled), the false-positive and true-positive rate at
  each cutoff, and a recommended `score_threshold` (smallest cutoff with FPR at or under 5%,
  floored at P95). Result: clean prose sits at P50 2.4 and P95 about 11 under every profile;
  25 gives a 1% FPR. Recall on Wikipedia articles flagged as suspected AI-generated is 1% at that
  cutoff, which is stated on the page rather than tuned away.
- **`eval/datasets/longform.jsonl`**, a committed 180-document evaluation set of 300+ words with
  per-row attribution URLs; the previous benchmark's rows are all under the abstention floor.
  Rules scorer: AUROC 0.61, TPR@1%FPR 0.08. Full Wikipedia AI-Cleanup articles (180, fetched):
  AUROC 0.80, TPR@1%FPR 0.14, against 0.65 and 0.00 for the old lead-only slice.
- `scripts/eval/fetch.py` gains `--full` (whole Wikipedia articles), a `word_count` on every row,
  a 6,000-character cap (was 2,000), and four human-good sources: `fineweb_edu_pre2022`,
  `arxiv_pre2022`, `wiki_2023`, `gutenberg_essays`.
- `MODEL_CARD.md`, `eval/RESULTS.md`, and `docs/benchmark.md` now quote one set of numbers
  (benchmark n=141, subgroups 107/17/17); the model card had 128 and 100/14/14.
- `--scorer ml` is described as research-only in `--help`: it ignores `--strictness` and
  `--profile`, has no breakdown, and was trained on a 128-row snapshot.

## 0.11.0

Every point explained, and a CI gate that reads the score. Schema 0.11.0.

- **`breakdown` in every report**: one row per dimension with value, weight, profile multiplier,
  corroboration gate, and contributed logit, a `statistical` flag on the four span-less
  dimensions, and their summed `statistical_logit`. `sigmoid(bias + sum(logits)) * 100`
  reproduces the score.
- **Summary evidence for the statistical dimensions.** `GENERIC_SENTENCE` (up to three of the
  longest sentences with no name, number, date, URL, or identifier), `CADENCE_UNIFORM_RUN` (the
  longest run of same-length sentences), and `REDUNDANT_ADJACENT_PAIR` (the most similar
  adjacent pairs) carry `kind: summary`. They explain the score and are not rule hits: they are
  skipped by the HTML highlighter, excluded from SARIF, from `--fail-on`, and from baseline
  fingerprints, so upgrading does not trip `--fail-on-new`. `Report.findings` returns rule hits
  only.
- **`--fail-on-score N` / config `score_threshold`.** The gate used to read evidence severity
  only, so abstention, the corroboration gate, and the label had no effect on exit codes. Now a
  scan fails on severity OR on any non-abstained document at or above the threshold; abstained
  documents never fail on score; reasons are printed to stderr.
- Config keys `fail_on`, `suggest`, `include`, and `exclude` are honored (all four were accepted
  and ignored; `suggest` was documented). `fail_on` and `score_threshold` are validated.
- `--include` / `--exclude` (repeatable) and directory pruning: `node_modules`, `.venv`, `venv`,
  `.git`, `vendor`, `dist`, `build`, `__pycache__`, `.tox`, `.mypy_cache`, `.ruff_cache`, and
  `site` are never entered unless `exclude` is overridden.
- Batch console output lists the top findings of each worst file with rule id, line, and span,
  so a failing pre-commit run says what to fix.
- The GitHub Action gains a `fail-on-score` input.
- A test now asserts that the five dimension enumerations stay in sync.

## 0.10.0

Score correctness, from the same adversarial review. Scores change in this release; the
fairness slices stay at 0.00 document-level false positives and the repository's own docs all
score under 7.

- **Silencing a rule now removes its points.** `disabled_rules`, `rule_severity`, and inline
  `<!-- slopscore-disable ... -->` comments were applied to the evidence list after the score
  was fixed, so a 99.8 document with every fired rule disabled still scored 99.8 with zero
  findings. Every span-backed feature now exposes `score_spans`, the scorer filters spans first
  and rescores from what survives, and the slop fixture drops from 100 to 26 (the statistical
  floor) when all of its rules are disabled. Suppression names are validated against the full
  rule catalog, so a header naming a rule that did not fire in this file no longer warns.
- **Monotone corroboration gate.** The old gate damped a weak dimension only when it was above
  0.5 AND the sole elevated dimension, so more evidence could lower the score (lexical 0.500
  scored 23.1, 0.501 scored 14.0) and two weak tells corroborated each other (a fancy word plus
  an em dash reached 52 "elevated"). The gate is now a ramp on the strongest strong, span-backed
  dimension: every weak dimension is kept at 30% until a corroborator reaches 0.25 and at 100%
  from 0.5. Genericity, cadence, redundancy, and the human signal never unlock it.
- **Strictness no longer inverted.** The gain multiplied the bias too, so "conservative" scored
  clean prose HIGHER than "sensitive" (18.6 vs 9.1). It now scales only the evidence sum; the
  zero-evidence floor is 6.9 at every setting and `sensitive >= balanced >= conservative` holds
  on every input.
- **Genericity weight 1.6 to 0.8**, with acronyms and code identifiers counted as evidence and
  years no longer double-counted. Reflective first-person prose with no names or numbers scored
  43.7 "mild" with zero findings; it now scores under 5. A technical paragraph full of
  identifiers scores 12.7.
- **Prompt residue decays in long documents.** One quoted "as an AI language model" in 800
  clean words took the document to "severe"; the dimension is presence-based up to 300 words
  and a rate above that (the same quote now scores 3.5). A short pasted reply still saturates.
- Rule fixes: `FORMULAIC_WHETHER_BEGINNER` did not match its own "seasoned developer" example;
  `WEASEL_STUDIES_SHOW` gains the citation lookahead its sibling `CLAIM_AUTHORITY_NO_CITATION`
  already had, so "(Smith et al., 2020)" is not weasel wording; `PARALLEL_X_NOT_Y`'s capital
  gate was void under the global IGNORECASE; `COPULA_BOASTS` matched bare "boasts";
  `COPULA_FEATURES_OFFERS` no longer fires on "provides a" / "offers a" (the commonest
  constructions in API docs) unless a marketing adjective follows; the list-adverb case
  ("plainly, honestly, and") no longer fires `CANDOR_ADVERB_PARENTHETICAL`;
  `RESIDUE_CODE_FENCE` is low severity; the rule-of-three heuristic requires evaluative
  vocabulary instead of any three gerunds or "-al" adjectives ("electrical, mechanical, and
  thermal properties" no longer fires).
- The curly-quote branch of `formatting_tells` was dead: ftfy straightens quotes before
  features run. Quotes are now counted on the original text and the branch emits its own
  `FORMATTING_CURLY_QUOTES` summary span.
- `--profile` (CLI or config) is validated; an unknown name used to score silently with
  neutral multipliers.
- **scikit-learn is no longer a required dependency.** Redundancy uses a numpy TF-IDF plus a
  token-alignment frame check that catches templated neighbours ("The get_user function
  returns a user object. The get_group function returns a group object.") which TF-IDF alone
  missed. scikit-learn moves to the `[eval]` extra; `slopscore-lint eval` exits 3 with a hint
  without it.
- The recurring "broken editable install" (`slopscore.__file__` is `None`, then
  `ModuleNotFoundError: slopscore.cli`) has a cause: CPython 3.12.13+/3.13 skips `.pth` files
  that carry the macOS hidden flag (`python -v` prints "Skipping hidden .pth file"), and files
  under a synced `Documents` folder can acquire that flag. With the editable `.pth` ignored, the
  force-included eval datasets under `site-packages/slopscore/data/eval/` made the package
  resolve as an empty namespace package instead of failing loudly. `chflags nohidden` on the
  `.pth` files fixes it until the sync re-flags them; `PYTHONPATH=src uv run --no-sync python -m
  slopscore.cli` does not depend on the `.pth` at all. Documented in `CLAUDE.md`.
- `scan a.md docs/` (a directory among several targets) walked nothing and crashed with
  `IsADirectoryError`; directories are now expanded like a lone directory target.
- Benchmark (141 rows of 13 to 40 words, all below the abstention floor): rules AUROC 0.900 to
  0.873, TPR@1%FPR 0.657 to 0.557; held-out Wikipedia AI-Cleanup slice AUROC 0.693 to 0.647.
  The benchmark's negatives were written with dates and prices so genericity would not fire on
  them, so it does not reward the genericity fix and it penalizes the residue decay on short
  rows. A long-form benchmark is the v0.12 deliverable.

## 0.9.2

Hotfixes from an adversarial review. No score changes.

- **GitHub Action:** inputs are passed through `env:` and quoted instead of being interpolated
  into the `run:` script, closing a shell-injection path for callers who derive `files` from
  event data. The PyPI install is pinned by a new `version` input (default: the action's own
  release) instead of installing whatever is latest.
- `scan --fail-on-new` without `--baseline-file` is now a usage error (exit 2). It used to exit 0
  with no output, which made a mistyped CI invocation a permanently green gate.
- `scan --diff <ref>` with a bad ref exits 2 with a one-line message instead of a traceback with
  exit 1 (which CI could not tell from "findings found"). Changed paths are re-anchored on the
  working directory, so `--diff` works from a subdirectory.
- Markdown ingest parses with marko's GFM extension. CommonMark has no table node, so pipe tables
  were scored as one long sentence of cell text. Link text now keeps its URL in parentheses so the
  specificity feature counts it as concrete evidence.
- Rule packs cache per instance (`cached_property`). The old `lru_cache(maxsize=1)` on the method
  was shared by all five packs, so each scan re-read and re-compiled every YAML pack.
- CI runs on Python 3.11, 3.12, and 3.13, adds a job with the `[nlp]`, `[report]`, and `[lang]`
  extras so their tests stop skipping, and builds the wheel, installs it into a clean venv, and
  runs the console script (pytest imports from `src/` and cannot catch a broken wheel). Four stale
  `.coverage N` files were removed from the repository.

## 0.9.1

- `slopscore.__version__` now reads from the installed distribution metadata instead of a
  hand-maintained literal. The literal drifted: 0.9.0 shipped with `"0.8.1"`, and
  `report/sarif.py` publishes it as `tool.driver.version`, so SARIF uploads from 0.9.0 told
  code-scanning dashboards the findings came from 0.8.1. Anyone reading `__version__` in 0.9.0
  got the same wrong answer. `SCHEMA_VERSION`, the report payload, and every score are
  unaffected. `tests/test_version.py` guards against putting the literal back.

## 0.9.0

- New **`performative_candor`** dimension for manufactured sincerity — a point framed as a
  difficult confession ("I have to be honest", "truth be told", "let me be candid"), a sincerity
  adjective on an abstract noun ("honest framing", "honest limits" for "limitations"), and
  manufactured reluctance ("I don't say this lightly"). Before this, such text scored 0.0 on every
  slop dimension and earned credit on `human_writing_signals`; a dense probe went from 16.9 ("low",
  zero evidence spans) to 56.0 ("elevated", 12 spans).
- Kept separate from `insight_signaling` because the genre multipliers invert: candor sets `social`
  to 0.6 (conversational "honestly" is native human speech) where `insight_signaling` boosts it to
  1.15, and sets `marketing` to 1.2 where `insight_signaling` softens it to 0.9.
- Rules are context-gated so ordinary senses stay quiet: "an honest man", "honest work", "an honest
  mistake", "the full disclosure schedule", "real talk shows", "he was genuinely surprised", and
  email sign-offs ("Sincerely,") do not fire. The ESL calques "Honestly speaking" and "Frankly
  speaking" are excluded by requiring the comma directly after the adverb, and `benchmark.jsonl`
  gained `non_native` rows asserting it.
- Bare sincerity adverbs ("genuinely", "honestly" outside a clause opener) are `--broad`-only, the
  same call already made for bare quantifiers and intensifiers.
- `human_signals.py` no longer rewards the "told" inside "truth be told", so a candor span is not
  simultaneously penalized and credited.
- `insight_signaling` gains "it's not nothing"; `--broad` gains "lands cleanly".
- Fixes a pre-existing bug: `insight_signaling` was missing from `_DIMENSION_LABELS` and so
  rendered in neither the markdown nor the console dimension table.
- The JSON report gains a `performative_candor` key in `dimensions`; `SCHEMA_VERSION` is 0.9.0.

## 0.8.1

- `insight_signaling` now flags structural/anatomical metaphors for an organizing principle
  ("the spine of the argument", "the backbone of the piece", and the copular "The spine is the same
  evidence...") — a class a human reader caught that both linters missed. Both rules are
  context-gated: the noun-of-noun form requires a prose/argument noun, and the copular form gates its
  complement to abstract nouns, so literal senses (lumbar spine, backbone network, construction/React
  scaffolding, book spine, "a column of vertebrae", "a fiber-optic link") do not fire. Bare
  "through-line" (legitimate in film/writing) is `--broad`-only. Report schema is unchanged
  (`SCHEMA_VERSION` stays 0.8.0).

## 0.8.0

- New `insight_signaling` dimension: pseudo-profundity tells that announce insight rather than
  contain it ("load-bearing assumption", "doing the real work", "the crux of the issue",
  "pressure-test the claim"). Context-gated (literal "load-bearing wall" is not flagged) and mostly
  low/medium severity, since density — not existence — is the tell. A distinct phenomenon from the
  WP:AILEGACY puffery in `significance_inflation`. Rules-only: excluded from the ML `FEATURE_ORDER`,
  so the committed model does not need retraining. Also adds antithesis variants to `parallelism`
  ("not merely X but Y", "less about X, more about Y", the non-'it' em-dash form, "both/and").
- Expanded `weasel_attribution` — the "fake evidence" axis complementary to slop's "fake insight":
  impersonal-passive attribution ("it is widely believed", "sources say"), unearned-certainty
  reasoning smells ("Clearly,", "needless to say", "it goes without saying"), and hedge+vague-adjective
  ("somewhat successful"). All scored by default and high-precision.
- New `--broad` flag (also `[tool.slopscore] broad`): an opt-in tier of higher-false-positive rules,
  off by default. Adds rationalist/essayist jargon to `insight_signaling` (steelman, first
  principles) and bare quantifiers/hedges/intensifiers to `weasel_attribution` (many/very/may). Kept
  off the default score because those bare words have no discriminative power on the ESL/simple-English
  fairness slices; `--broad` is a self-editing highlighter, not an accusation. It deliberately excludes
  the hedges `human_writing_signals` rewards (perhaps/maybe/arguably/likely). Fairness gate stays 0% on
  the plain/non-native slices with the default (core) rules.
- The JSON report gains an `insight_signaling` key in `dimensions`; `SCHEMA_VERSION` is 0.8.0.

## 0.7.3

- Detect the elliptical antithesis slogan `PARALLEL_X_NOT_Y` ("A haircut, not a crash.",
  "Progress, not perfection.", bolded **Key Takeaways**). Scoped to standalone short clauses so it
  does not fire on ordinary mid-sentence "..., not ...". Lands in the weak, gated `parallelism`
  dimension; fairness gate stays 0% on the plain/non-native slices.
- `formatting_tells` now emits a visible `FORMATTING_EM_DASH` evidence item (with the em-dash count
  and the dash-to-comma ratio) when the dash-heavy signal fires, so the score is traceable. The
  density metric stays the dash-to-comma ratio (length- and structure-invariant); it is not
  per-paragraph. The numeric score is unchanged.

## 0.7.2

- GitHub Action is Marketplace-ready: renamed to `slopscore-lint` (unique listing name) and the
  SARIF upload step no longer hard-fails when the caller lacks `security-events: write`
  (`continue-on-error`; the scan still fails the job via `--fail-on`). README pins the example to
  `@v0`. No library behavior change.

## 0.7.1

- Fix: inline `<!-- slopscore-disable... -->` suppression now works in Markdown. The Markdown
  ingester dropped HTML comment blocks before the suppression parser saw them, so
  `disable-next-line`, `disable`/`enable`, and `disable-file` were silently ignored in `.md` files
  (the documented primary format). slopscore control comments are now preserved and kept adjacent to
  the line they guard; other HTML is still stripped. Inline end-of-line `disable-line` already worked.

## 0.7.0

- Fix (reported): Markdown posts with code blocks no longer score "severe". The ``` fences inflated
  `prompt_residue` when ingested as plain text (`.txt`, `.mdx`, stdin, or `scan_text` on a raw
  Markdown string); `ingest_text` now strips fenced code, and `.mdx` routes to the Markdown ingester.
- `[nlp]` genericity (W5): with spaCy + the English model, named-entity density replaces the
  proper-noun regex for the genericity dimension (regex stays the fallback). Validated: fairness gate
  holds at 0% FPR on the plain and non-native slices; benchmark AUROC 0.888 -> 0.902.
- `[nlp]` redundancy (W6): with sentence-transformers, dense MiniLM embedding similarity on adjacent
  sentences catches rephrased repetition TF-IDF misses (threshold 0.50, fairness-validated).
- Rhetorical question-and-answer scaffolds added to `formulaic_structure` ("But what does this
  mean?", "Sound familiar?", "Here's the thing:", "The answer is simple").
- `slopscore-lint explain`: lists the 14 dimensions and what each detects.
- Tried and reverted a sentence-length burstiness signal in `cadence_sameness` (regressed the
  non-native slice, FPR 0.00 -> 0.17). Recorded in `cadence.py`.

## 0.6.1

- Fix: `slopscore-lint fairness` (and `eval`) failed after `pip install` because the committed eval
  datasets were not shipped in the wheel. They are now force-included under `slopscore/data/eval/`
  and loaded via `eval.datasets.dataset_path` (packaged copy in installs, repo-root in a checkout).
  `fairness` degrades with a clear message and `--dataset` hint if no dataset is found.

## 0.6.0

- Prose-in-code linting: `scan` extracts and scores the natural-language prose in source files
  (Python docstrings/comments via `ast`/`tokenize`, JS/TS JSDoc and comments) and ignores the code.
  Directory and recursive scans pick up code files; offsets round-trip to the extracted prose.
- `slopscore-lint fairness`: reports per-rule false-positive rates on the plain (`simple_english`)
  and non-native (`non_native`) benchmark slices, and flags rules over a threshold.
- `scan --by-paragraph`: scores each paragraph worst-first, surfacing a sloppy section in an
  otherwise-clean document.
- Decided non-goals (recorded in `MODEL_CARD.md`): no model retrain and no XGBoost/gradient boosting.
  The held-out ceiling is set by features, not the model class; trees break the numpy-only scan path,
  per-span traceability, and the fairness gate.
- Interpretable feature work (spaCy NER genericity, semantic redundancy, burstiness) deferred to v0.7.

## 0.5.0

- Real slop-labeled benchmark: `eval/datasets/benchmark.jsonl` (128 rows, hand-authored and
  taxonomy-graded per `eval/RUBRIC.md`), with `simple_english` and `non_native` fairness slices.
- Held-out, eval-only real-world slice via `scripts/eval/fetch.py wiki_aicleanup` (Wikipedia
  WikiProject AI Cleanup); lightweight HTTP fetchers for FineWeb-Edu and FinerWeb too.
- Committed evaluation report (`eval/RESULTS.md`, `eval/results.json`, `scripts/eval/report.py`)
  with measured numbers: benchmark PR-AUC 0.91, and a held-out Wikipedia AUROC of 0.69 that keeps
  the accuracy framing modest.
- Retrained the opt-in learned scorer on the benchmark (`slopscore-v0.5.json`). It improves
  calibration but over-flags simple and non-native English (FPR 0.71 / 0.33 vs 0.00 for rules), so
  the replace-if-wins gate keeps the transparent rule scorer as the default.
- README badges; docs site `site_url`, a Benchmark page, and a Model Card nav link.

## 0.4.2

- Scrubbed the README, docs, and model card of the writing patterns the tool flags (em dashes and
  over-polished verbs), so the published prose passes slopscore itself.
- Config: reject a bare string for `disabled_rules` / `disabled_dimensions` (previously it iterated
  into per-character entries) with a clear error.
- CLI: create missing parent directories for `--output` and `baseline -o`; report a friendly error
  on a malformed `--baseline-file` instead of a traceback; skip non-UTF-8 files in a batch with a
  warning rather than aborting the run.
- Added `CHANGELOG.md` and `SECURITY.md`.

## 0.4.1

- Renamed the PyPI distribution and the CLI command to `slopscore-lint` (the name `slopscore` was
  already taken on PyPI). The import package stays `slopscore`.

## 0.4.0

- Project config via `slopscore.toml` and `[tool.slopscore]` in `pyproject.toml`, with per-rule and
  per-dimension toggles and severity overrides (`slopscore-lint config`).
- Inline suppression through `<!-- slopscore-disable ... -->` comments.
- Findings baseline: `slopscore-lint baseline` plus `scan --baseline-file --fail-on-new` to adopt
  the linter on an existing repo and gate CI on new findings only.
- Implemented the `unsupported_claims` dimension (universal and inflated claims).
- Opt-in rewrite suggestions (`--suggest`) with SARIF `fixes`, advisory and never auto-applied.
- Authorship-adapter interface (`AuthorshipDetector` protocol) behind the `[detectors]` extra. No
  detector is bundled; any result is reported separately and never folded into the score.
- PyPI trusted-publishing workflow and an mkdocs-material docs site.

## 0.3.0

- Transparent learned scorer (`--scorer ml`): a sign-constrained, calibrated logistic regression
  over the 13 dimensions, serialized as auditable JSON and run with pure numpy. The rule scorer
  stays the default under a replace-if-wins gate.
- Evaluation harness/framework (`slopscore-lint eval`): TPR@FPR, PR-AUC, calibration, and
  per-subgroup false-positive rates. See `MODEL_CARD.md` and `DATA_SOURCES.md`.

## 0.2.1

- console/JSON/Markdown/SARIF/HTML reports, recursive and changed-files (`--diff`) batch scanning
  with CI exit codes, a GitHub Action, and a pre-commit hook.

## 0.2.0

- Detection expansion grounded in Wikipedia's "Signs of AI writing" guide: significance inflation,
  superficial analysis, weasel attribution, negative parallelism, copula avoidance, formatting
  tells, and a negative human-writing signal. Conservative scoring with a corroboration gate and
  abstention on short or non-English input.

## 0.1.0

- Initial release: ingestion (text, Markdown, JSON, websites), offset-preserving normalization, a
  feature registry, and the first dimensions with evidence spans.
