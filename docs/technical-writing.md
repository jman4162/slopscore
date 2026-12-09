# Technical writing

slopscore reads LaTeX sources directly (v0.17) and has a dimension, `exposition_tropes`, for the
habits of AI-revised papers and textbooks. This page covers scanning a paper, the rules that
target technical prose, and what to check by hand.

## Scanning a LaTeX paper

```bash
slopscore-lint scan paper.tex --profile academic
slopscore-lint scan paper/ --recursive --profile academic --by-paragraph   # every .tex file
slopscore-lint scan paper.tex --profile academic --suggest --format markdown
```

The LaTeX reader keeps paragraphs, section titles (as headings), `\item` text, figure and table
captions, and footnotes (inlined in parentheses). It drops the preamble, comments, `verbatim` and
code listings, `tabular`, TikZ, the bibliography, and `quote` environments, since quoted text is
someone else's prose.

Some markup is replaced so the sentence around it still reads as a sentence:

| LaTeX | Scanned as |
|---|---|
| `$\lambda_1$`, `\[ ... \]`, `equation` | the formula in backticks, counted as a concrete item |
| `\cite{key}` | `[1]` |
| `\ref{fig:x}`, `\eqref{eq:y}` | `(1)` |
| `\texttt{name}` | `` `name` `` |
| `\emph{x}`, `\textbf{x}` | `x` |

No macro is expanded and `\input`/`\include` are not followed, so scan the directory. Report
offsets and line numbers refer to the extracted prose, as they do for Markdown.

Title Case section headings are never flagged in LaTeX: IEEE and ACM house style requires them.

To silence a finding, put a comment on the line before the paragraph:

```latex
% slopscore-disable-next-line EXPO_COUNTED_PACKAGE
Three effects stand out in the measured patterns.
```

## Which profile

`--profile academic` (or `technical` for documentation) halves the weight of `metadiscourse`,
because papers signpost by design ("In Section 3 we derive..."), and lowers `insight_signaling`,
because "first principles" is ordinary in a methods section. It raises `exposition_tropes` to 1.1.
See [Configuration](configuration.md#what-each-profile-changes) for the full table.

## Exposition tropes

These rules come from an editorial checklist for AI-revised technical books. Each was counted
against 1,000 human arXiv papers from before 2018 (4.7M words) and 3,000 paragraphs from 2022 ACL
papers. One rule matched one paper; every other rule matched none. All are low severity because
no corpus here yet measures how often current models produce them.

| Rule | Example | Write instead |
|---|---|---|
| `EXPO_ECONOMIC_METAPHOR` | "what the second stage buys", "information purchased by smoothness" | the gain itself: "the second stage halves the variance" |
| `EXPO_MISCONCEPTION_REVEAL` | "Dropout is often described as a cheap ensemble. That picture is incomplete." | the explanation, without the setup |
| `EXPO_UNRAISED_OBJECTION` | "That is not an oversight." | the reason the case is skipped |
| `EXPO_ONE_SENTENCE` | "the whole argument in one sentence" | the sentence |
| `EXPO_COUNTED_PACKAGE` | "Three patterns emerge." "This case adds two lessons." | the patterns |
| `EXPO_QUESTION_STAGING` | "This raises a deeper question: which basis...?" | the answer, if the next sentence gives it |
| `EXPO_MORALIZED_PRECISION` | "honest baselines", "calibrated language" | the property: "held-out baselines", "stated coverage" |
| `EXPO_HEADING_FORMULA` | "What the theorem says", "Why it holds", "Data beats architecture" | a heading that names the content: "Bound on the excess risk" |

"Honest confidence intervals" (Li 1989) and "honest forests" (Wager and Athey 2018) are
statistics terms and are not matched. `--broad` adds four forms that also appear in ordinary
lecture notes: "Back to the example." as a transition, "every conceivable", "is about X, not Y",
and "more X is not always better".

## In a paper repository

The pre-commit hook scans Markdown and plain text by default. Widen `files` for LaTeX:

```yaml
repos:
  - repo: https://github.com/jman4162/slopscore
    rev: v0.17.0
    hooks:
      - id: slopscore-lint
        files: '\.(tex|md)$'
        args: ["--profile", "academic", "--fail-on", "medium"]
```

## A baseline from your own papers

If you have LaTeX sources for papers you wrote before 2022, build a baseline from them. Later
scans then report how a draft differs from your own earlier writing, per dimension:

```bash
slopscore-lint calibrate ~/papers-pre2022 --name mine --profile academic --recursive
slopscore-lint scan draft.tex --profile academic --baseline mine
```

## Check by hand

slopscore does not score these, because each also describes good technical writing too often.
[Patterns slopscore does not score](unscored-patterns.md) has a hand check for each:

- two clauses built as mirror images ("A retrieves from X, and B retrieves from Y");
- estimators given intentions ("ridge decides", "the eigendirection prefers");
- the same caveat stated twice in different words;
- a summary box that repeats the paragraph above it;
- procedures with brand names ("playbook", "audit");
- a promise about the next chapter at the end of every section.
