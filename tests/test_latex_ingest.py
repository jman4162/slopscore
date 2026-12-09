"""LaTeX ingestion keeps the prose of a .tex file and drops markup, math, and floats (v0.17)."""

from __future__ import annotations

from pathlib import Path

from slopscore import scan_path
from slopscore.ingest import from_path
from slopscore.ingest.latex import latex_to_prose, latex_to_prose_with_blocks
from slopscore.models import SourceType

_PAPER = r"""
\documentclass{IEEEtran}
\usepackage{amsmath} % a comment in the preamble
\title{Preamble Title Must Not Appear}
\begin{document}
\maketitle
\begin{abstract}
We measure the gain of a $16 \times 16$ array at 28~GHz~\cite{smith2020,lee2021}.
\end{abstract}
\section{Introduction and Background}\label{sec:intro}
Phased arrays steer beams electronically \cite[p.~3]{balanis}. The 50\% bandwidth is shown in
Fig.~\ref{fig:bw}.% a trailing comment that must vanish
The array factor is
\begin{equation}
  AF(\theta) = \sum_{n=1}^{N} e^{j n k d \cos\theta} \label{eq:af}
\end{equation}
where $k$ is the wavenumber.\footnote{See \emph{Balanis}, Ch.~6.}
\subsection*{Measured Results}
\begin{itemize}
  \item First point with \texttt{gain\_db}.
  \item[(b)] Second point.
\end{itemize}
\begin{figure}[t]
\centering
\includegraphics[width=\linewidth]{fig.png}
\caption{Measured gain versus frequency.}\label{fig:bw}
\end{figure}
\paragraph{Run-in heading.} Body text follows here.
\begin{verbatim}
$ secret_verbatim % not a comment
\end{verbatim}
\begin{tabular}{cc} cell_a & cell_b \\ \end{tabular}
\begin{quote}Someone else's quoted words.\end{quote}
\end{document}
"""


def test_markup_math_and_floats_are_dropped() -> None:
    prose = latex_to_prose(_PAPER)
    for gone in (
        "Preamble Title",
        "comment",
        "\\cite",
        "smith2020",
        "sec:intro",
        "fig.png",
        "includegraphics",
        "secret_verbatim",
        "cell_a",
        "quoted words",
        "\\section",
        "\\begin",
    ):
        assert gone not in prose, gone


def test_prose_is_kept_with_placeholders() -> None:
    prose = latex_to_prose(_PAPER)
    assert "We measure the gain of a `16 \\times 16` array at 28 GHz [1]." in prose
    assert "steer beams electronically [1]. The 50% bandwidth is shown in Fig. (1)." in prose
    assert "where `k` is the wavenumber." in prose
    assert "(See Balanis, Ch. 6.)" in prose
    assert "Measured gain versus frequency." in prose  # caption kept
    assert "`gain_db`" in prose  # \texttt stays an identifier


def test_blocks_record_headings_and_items() -> None:
    prose, blocks = latex_to_prose_with_blocks(_PAPER)
    shape = [(b.kind, b.level, prose[b.start : b.end]) for b in blocks]
    assert ("heading", 2, "Introduction and Background") in shape
    assert ("heading", 3, "Measured Results") in shape
    assert ("heading", 4, "Run-in heading.") in shape  # \paragraph sits one below the last level
    assert ("list_item", 0, "(b) Second point.") in shape
    # IEEE section titles are Title Case by house style, never a structure tell.
    assert not any(b.title_case for b in blocks)
    for b in blocks:
        assert prose[b.start : b.end].strip() == prose[b.start : b.end]


def test_escaped_percent_survives_and_linebreak_comment_is_stripped() -> None:
    prose = latex_to_prose("A 50\\% gain.\\\\% dropped comment\nNext line.")
    assert "50% gain." in prose
    assert "dropped" not in prose
    assert "Next line." in prose


def test_wrapped_paragraph_is_one_line() -> None:
    prose = latex_to_prose("First line of a paragraph\nthat the author hard-wrapped\nat 30.\n")
    assert prose == "First line of a paragraph that the author hard-wrapped at 30."


def test_tex_files_route_to_latex(tmp_path: Path) -> None:
    p = tmp_path / "paper.tex"
    p.write_text(_PAPER, encoding="utf-8")
    raw = from_path(p)
    assert raw.source_type is SourceType.latex
    assert any(b.kind == "heading" for b in raw.blocks)


def test_evidence_offsets_index_extracted_prose(tmp_path: Path) -> None:
    p = tmp_path / "paper.tex"
    p.write_text(
        "\\section{Intro}\nThe museum stands as a testament to the city and its long history.\n",
        encoding="utf-8",
    )
    report = scan_path(p)
    hits = [e for e in report.evidence if e.rule_id == "SIGNIF_STANDS_AS_TESTAMENT"]
    assert hits
    for e in report.evidence:
        assert report.original_text[e.start_char : e.end_char] == e.span


def test_suppression_comment_in_latex(tmp_path: Path) -> None:
    sentence = "The museum stands as a testament to the city and its long history."
    p = tmp_path / "s.tex"
    p.write_text(
        "\\section{Intro}\n"
        f"% slopscore-disable-next-line SIGNIF_STANDS_AS_TESTAMENT\n{sentence}\n",
        encoding="utf-8",
    )
    assert "SIGNIF_STANDS_AS_TESTAMENT" not in {e.rule_id for e in scan_path(p).evidence}


def test_latex_quotes_are_not_backticks() -> None:
    tex = "The heads attend to `making' and ``more difficult'' with \\texttt{x_1}."
    prose = latex_to_prose(tex)
    assert prose == "The heads attend to 'making' and \"more difficult\" with `x_1`."


# --- review fixes (0.17.0) -------------------------------------------------------------------


def _blocks(tex: str) -> list[str]:
    text, blocks = latex_to_prose_with_blocks(tex)
    return [text[b.start : b.end] for b in blocks]


def test_comment_only_line_does_not_split_a_paragraph() -> None:
    tex = "We fit the model.\n% TODO: tighten\nThe penalty matters.\n% old\nWe then compare."
    assert _blocks(tex) == ["We fit the model. The penalty matters. We then compare."]
    split = "We show that\n% old wording\nthe bound holds."
    assert _blocks(split) == ["We show that the bound holds."]


def test_inline_control_comment_keeps_the_paragraph_break() -> None:
    tex = "First paragraph. % slopscore-disable-line X\n\nSecond paragraph."
    blocks = _blocks(tex)
    assert len(blocks) == 2
    assert blocks[1] == "Second paragraph."


def test_verb_contents_are_opaque() -> None:
    heading = r"Use \verb|\section{Title}| to start."
    assert latex_to_prose(heading) == r"Use `\section{Title}` to start."
    assert latex_to_prose("Write \\verb|50%| here. Then stop.") == "Write `50%` here. Then stop."
    dollar = r"Type \verb|$| before $x$ and after."
    assert latex_to_prose(dollar) == "Type `$` before `x` and after."


def test_percent_encoded_url_is_not_a_comment() -> None:
    tex = "See \\url{https://example.com/a%20b} now. More prose.\n\nSecond \\emph{text}."
    assert _blocks(tex) == ["See https://example.com/a%20b now. More prose.", "Second text."]
    assert latex_to_prose("Read \\href{https://x.org/a%20b}{the guide}.") == (
        "Read the guide (https://x.org/a%20b)."
    )


def test_commented_document_markers_are_ignored() -> None:
    tex = (
        "\\documentclass{article}\n% load packages before \\begin{document}\n"
        "\\definecolor{brand}{rgb}{0.1,0.2,0.3}\n\\begin{document}\nIntro text.\n"
        "%\\end{document}\nMethod text.\n\\end{document}"
    )
    assert latex_to_prose(tex) == "Intro text. Method text."


def test_preamble_disable_file_applies(tmp_path: Path) -> None:
    path = tmp_path / "paper.tex"
    path.write_text(
        "% slopscore-disable-file\n\\documentclass{article}\n\\begin{document}\n"
        "The plugin adds no latency and the flag changes nothing.\n\\end{document}\n",
        encoding="utf-8",
    )
    assert not [e for e in scan_path(path).evidence if not e.is_summary]


def test_dropped_command_takes_only_its_own_argument() -> None:
    assert latex_to_prose("\\vspace{1em} {\\em Important text.} And more.") == (
        "Important text. And more."
    )


def test_inline_control_comment_after_a_title_stays_on_the_heading() -> None:
    blocks = _blocks("\\section{Intro} % slopscore-disable-line X\nBody text.")
    assert blocks == ["Intro <!-- slopscore-disable-line X -->", "Body text."]
