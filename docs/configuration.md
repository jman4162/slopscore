# Configuration

slopscore reads configuration from a `slopscore.toml` file or a `[tool.slopscore]` section in
`pyproject.toml`. **Precedence** (highest first): CLI flags → `slopscore.toml` → `pyproject.toml
[tool.slopscore]` → built-in defaults. Show the effective config with `slopscore-lint config`.

```toml
# slopscore.toml  (or under [tool.slopscore] in pyproject.toml)
profile = "blog"            # blog | essay | academic | marketing | technical | social
strictness = "conservative" # conservative | balanced | sensitive
scorer = "rules"            # rules (default) | ml
min_reliable_words = 300
suggest = false             # include opt-in rewrite suggestions
broad = false               # include the opt-in broad rule tier (higher false-positive rate)

# CI gate. Either condition exits 1. Abstained documents (under 100 words, non-English) never
# fail on score, because their number is not a confident label.
fail_on = "none"            # none | low | medium | high: any rule hit at this severity fails
score_threshold = 50        # any non-abstained document at or above this score fails

# Batch walker filters (directory and multi-file scans). `exclude` REPLACES the defaults
# (node_modules, .venv, venv, .git, vendor, dist, build, __pycache__, .tox, .mypy_cache,
# .ruff_cache, site); patterns are root-relative globs or bare directory names.
include = ["docs/*", "*.md"]
exclude = ["node_modules", "build", "*.generated.md"]

# Turn a whole dimension off (it then scores 0 and emits no findings):
disabled_dimensions = ["formatting_tells"]

# Turn individual rules off, or override their severity:
disabled_rules = ["FORMULAIC_IN_CONCLUSION"]
rule_severity = { "COPULA_SERVES_AS" = "low" }
```

CLI flags (`--profile`, `--strictness`, `--scorer`, `--suggest`, `--broad`, `--fail-on`,
`--fail-on-score`, `--include`, `--exclude`) override the file. Use `--config PATH` to point at an
explicit file.

## Reading the score breakdown

Every JSON report carries a `breakdown`: one row per dimension with its value, weight, profile
multiplier, corroboration gate, and the logit it contributed, plus a `statistical` flag on the
four statistical dimensions (genericity, cadence, redundancy, human signals) and their summed
`statistical_logit`. Those four dimensions also emit low-severity `summary` evidence
(`GENERIC_SENTENCE`, `CADENCE_UNIFORM_RUN`, `REDUNDANT_ADJACENT_PAIR`) pointing at the passage
that drove them. Summaries explain the score; they are not rule hits, so they never trip
`--fail-on`, never enter SARIF, and never count as new findings against a baseline. One
redundancy rule is an ordinary finding: `REDUNDANT_REPEATED_SENTENCE` marks a sentence of 15 or
more words that repeats an earlier, non-adjacent one, verbatim or with a word or two changed.

## What each profile changes

A profile multiplies dimension weights; 1.0 (a blank cell) leaves a weight unchanged. Profiles
cannot find anything the rules miss. A document with few findings scores about the same under
every profile.

| dimension | blog | essay | academic | marketing | technical | social |
|---|---:|---:|---:|---:|---:|---:|
| formulaic_structure | 1.2 | | 0.9 | | | |
| genericity | 1.2 | 1.1 | | 0.8 | | |
| significance_inflation | 1.2 | | | 0.8 | | |
| insight_signaling | 1.15 | 1.2 | 0.6 | 0.9 | 0.6 | 1.15 |
| performative_candor | 1.1 | 1.1 | | 1.2 | 0.8 | 0.6 |
| unsupported_claims | 1.1 | | | | | |
| cadence_sameness | 0.8 | | | | 0.7 | |
| metadiscourse | 1.15 | 1.1 | 0.5 | 0.8 | 0.5 | 0.9 |
| exposition_tropes | | | 1.1 | 0.8 | 1.1 | 0.8 |
| object_negation | | | | 0.8 | | 0.8 |
| redundancy | | 1.2 | | | | |
| parallelism | | 1.1 | | | 0.8 | |
| structure_tells | | | 0.8 | 1.1 | 0.7 | 0.8 |
| lexical_markers | | | 0.8 | 0.7 | 0.7 | |
| copula_avoidance | | | 0.7 | 0.6 | 0.5 | |
| weasel_attribution | | | 0.8 | | | |
| formatting_tells | | | | 0.7 | | 0.6 |

The table is checked against `scoring/profiles.py` by `tests/test_profile_docs.py`.

`--broad` enables an opt-in tier of higher-false-positive rules (rationalist/essayist jargon in
`insight_signaling`; bare quantifiers, hedges, and intensifiers in `weasel_attribution`; bare
sincerity adverbs such as "genuinely" and "honestly" in `performative_candor`; bare code glosses
such as "that is to say" and clause-initial "Overall," in `metadiscourse`; "Back to X." transitions
and "every conceivable" in `exposition_tropes`; reporting and stative verbs such as "found no
matches", "says nothing", and "requires no setup" in `object_negation`). It is off
by default because those bare words also appear in ordinary and non-native English; treat it as a
self-editing highlighter, not an accusation.
