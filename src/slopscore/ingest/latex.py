"""LaTeX ingestion: extract the prose of a ``.tex`` file, dropping markup, math, and floats.

No TeX engine runs and no macro is expanded. A hand-written pass keeps what a reader would read
as prose: paragraphs, section titles (as ``heading`` blocks), ``\\item`` text (as ``list_item``
blocks), figure and table captions, and footnotes (inlined in parentheses). It drops the
preamble, comments, verbatim and code listings, tables, TikZ, bibliographies, and quotations
(someone else's prose, as the Markdown adapter drops blockquotes).

Math is kept as one backticked token per formula (``$\\lambda_1$`` becomes `` `\\lambda_1` ``),
so the sentence around it stays grammatical and ``features/specificity.py`` counts the formula as
a concrete item through its backtick identifier pattern; math-dense prose is not scored generic.
``\\cite{...}`` becomes ``[1]`` and ``\\ref{...}`` becomes ``(1)`` for the same reason.

Section titles never set ``title_case``: Title Case headings are the IEEE and ACM house style,
not a tell. Suppression comments work as in Markdown: a whole-line
``% slopscore-disable-next-line RULE`` is glued onto the line above the next block, and an
end-of-line one stays inline.

``\\input``/``\\include`` are not followed; scan each file (``scan paper/ --recursive``). Offsets in
the resulting report index the extracted prose, not the ``.tex`` bytes, the same contract as the
Markdown and code adapters.
"""

from __future__ import annotations

import regex as re

from slopscore.ingest import RawSource
from slopscore.models import SourceType
from slopscore.spans import BlockMeta

LATEX_SUFFIXES = frozenset({".tex"})

# Sentinels inserted by the passes below and resolved when blocks are assembled.
_MATH = "\x01"  # \x01<index>\x01 -> a backticked formula
_COMMENT_LINE = "\x03"  # a block that is only a slopscore control comment
_ITEM = "\x04"  # a block that starts at \item
_HEADING = "\x05"  # \x05<level>\x05 title
_CODE = "\x06"  # a backtick from \texttt; bare ` in LaTeX source is an opening quote
_LITERAL = "\x07"  # \x07<index>\x07 -> \verb text or a URL, kept away from every other pass

_BODY = re.compile(r"\\begin\{document\}(.*?)(?:\\end\{document\}|\Z)", re.DOTALL)
_VERBATIM = re.compile(
    r"\\begin\{(verbatim\*?|Verbatim|lstlisting|minted|comment|filecontents\*?)\}.*?"
    r"\\end\{\1\}",
    re.DOTALL,
)
_INLINE_VERB = re.compile(r"\\(?:verb|lstinline)\*?([^\sA-Za-z{])(.*?)\1")
# URL arguments: a percent-encoded URL must not read as a comment.
_URL_ARG = re.compile(r"(\\(?:url|href)\s*\{)([^{}\n]*)(\})")
# Whitespace around a control comment is [ \t]*, never \s*: \s* would eat the newline after the
# comment and merge the next paragraph into this one.
_SLOP_STANDALONE = re.compile(
    r"^[ \t]*%[ \t]*(?:<!--[ \t]*)?(slopscore-[a-z-]+\b[^\n>]*?)[ \t]*(?:-->)?[ \t]*$",
    re.MULTILINE | re.IGNORECASE,
)
_SLOP_INLINE = re.compile(
    r"(?<!\\)%[ \t]*(?:<!--[ \t]*)?(slopscore-[a-z-]+\b[^\n>]*?)[ \t]*(?:-->)?[ \t]*$",
    re.MULTILINE | re.IGNORECASE,
)
_SLOP_CHUNK = re.compile(f"{_COMMENT_LINE}<!--[^\n]*?-->")
_SLOP_HTML = re.compile(r"[ \t]*<!--[ \t]*slopscore-[^\n>]*-->")
# A comment-only line goes with its newline, as in TeX; leaving the newline would turn the line
# into a blank one and split the paragraph (or the sentence) around it.
_COMMENT_ONLY_LINE = re.compile(r"^[ \t]*%.*(?:\n|\Z)", re.MULTILINE)
# An unescaped %: a run of backslash pairs (a \\ line break) may precede it and is kept.
_COMMENT = re.compile(r"(?<!\\)((?:\\\\)*)%.*$", re.MULTILINE)
_FLOAT = re.compile(
    r"\\begin\{(figure\*?|table\*?|wrapfigure|wraptable|sidewaysfigure|sidewaystable)\}"
    r"(.*?)\\end\{\1\}",
    re.DOTALL,
)
_MATH_ENV = re.compile(
    r"\\begin\{(equation|align|alignat|gather|multline|eqnarray|displaymath|math|flalign"
    r"|split|dmath)(\*?)\}(.*?)\\end\{\1\2\}",
    re.DOTALL,
)
_DISPLAY_DOLLARS = re.compile(r"(?<!\\)\$\$(.+?)(?<!\\)\$\$", re.DOTALL)
_DISPLAY_BRACKETS = re.compile(r"(?<!\\)\\\[(.*?)(?<!\\)\\\]", re.DOTALL)
_INLINE_PARENS = re.compile(r"(?<!\\)\\\((.*?)(?<!\\)\\\)", re.DOTALL)
_INLINE_DOLLAR = re.compile(r"(?<!\\)\$((?:\\\$|[^$])+?)(?<!\\)\$")
_DROP_ENV = re.compile(
    r"\\begin\{(tikzpicture|tabular[x*]?|longtable|thebibliography|algorithm2?e?|algorithmic"
    r"|quote|quotation|verse|IEEEbiography|IEEEbiographynophoto|lstlisting|pgfpicture)\}"
    r".*?\\end\{\1\}",
    re.DOTALL,
)
_SECTIONING = re.compile(
    r"\\(part|chapter|section|subsection|subsubsection|paragraph|subparagraph)\*?\s*"
    r"(?:\[[^\]]*\]\s*)?(?=\{)"
)
_LEVELS = {"part": 1, "chapter": 1, "section": 2, "subsection": 3, "subsubsection": 4}
_ITEM_CMD = re.compile(r"\\item\b\s*(?:\[([^\]]*)\])?")
_ENV_BEGIN = re.compile(r"\\begin\{[^}]*\}(?:\s*\[[^\]]*\])?(?:\{[^{}]*\})*")
_ENV_END = re.compile(r"\\end\{[^}]*\}")
_CMD = re.compile(r"\\(?:([A-Za-z@]+)\*?|(.))", re.DOTALL)

_CITE = frozenset(
    "cite citep citet citealp citealt citeauthor citeyear parencite textcite autocite"
    " footcite nocite".split()
)
_REF = frozenset("ref eqref autoref cref Cref pageref vref nameref".split())
# Commands whose arguments are not prose (all following [..]/{..} groups are dropped).
_DROP = frozenset(
    "label includegraphics vspace hspace bibliography bibliographystyle input include"
    " setlength addtolength setcounter addtocounter newcommand renewcommand providecommand"
    " DeclareMathOperator usepackage documentclass pagestyle thispagestyle addcontentsline"
    " color graphicspath hypersetup author title date affiliation address email thanks"
    " IEEEauthorblockN IEEEauthorblockA IEEEoverridecommandlockouts IEEEpubid markboth"
    " newtheorem theoremstyle def let renewenvironment newenvironment captionsetup"
    " resizebox scalebox rule linewidth textwidth".split()
)
# How many {..} groups a dropped, cite, or ref command takes (default 1). Without a limit the
# command also swallowed a following prose group: "\vspace{1em} {\em Important.}" lost the text.
_ARITY = {
    "linewidth": 0,
    "textwidth": 0,
    "IEEEoverridecommandlockouts": 0,
    "let": 0,
    "def": 0,
    "setlength": 2,
    "addtolength": 2,
    "setcounter": 2,
    "addtocounter": 2,
    "newcommand": 2,
    "renewcommand": 2,
    "providecommand": 2,
    "DeclareMathOperator": 2,
    "newtheorem": 2,
    "markboth": 2,
    "rule": 2,
    "scalebox": 2,
    "resizebox": 3,
    "newenvironment": 3,
    "renewenvironment": 3,
}
_FOOTNOTE = frozenset({"footnote", "footnotetext", "marginpar"})
_KEEP_LAST = frozenset({"textcolor", "colorbox", "fcolorbox", "href"})
_WORDS = {
    "ldots": "...",
    "dots": "...",
    "LaTeX": "LaTeX",
    "TeX": "TeX",
    "eg": "e.g.",
    "ie": "i.e.",
    "etal": "et al.",
    "textendash": "-",
    "textemdash": "\u2014",
    "S": "Section",
}
_SYMBOLS = {
    "%": "%",
    "&": "&",
    "$": "$",
    "#": "#",
    "_": "_",
    "{": "{",
    "}": "}",
    "\\": " ",
    ",": " ",
    ";": " ",
    ":": " ",
    " ": " ",
    "\n": " ",
    "!": "",
    "-": "",
    "/": "",
    "'": "",
    "`": "",
    '"': "",
    "^": "",
    "~": "",
    "=": "",
    ".": "",
}
_MATH_MAX = 40
_SPACE = re.compile(r"\s+")
_SPACE_BEFORE_PUNCT = re.compile(r"\s+([.,;:!?)\]])")
_SPACE_AFTER_OPEN = re.compile(r"([(\[])\s+")
_EMPTY_PARENS = re.compile(r"\(\s*\)")


def _group(s: str, i: int) -> tuple[str, int]:
    """Content of the balanced ``{...}`` opening at ``s[i]``, and the index after it."""
    depth = 0
    j = i
    while j < len(s):
        c = s[j]
        if c == "\\":
            j += 2
            continue
        if c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                return s[i + 1 : j], j + 1
        j += 1
    return s[i + 1 :], len(s)


def _args(s: str, i: int, limit: int | None = None) -> tuple[list[str], int]:
    """The ``{..}`` arguments directly after a command (``[..]`` options are skipped), at most
    ``limit`` of them when given."""
    args: list[str] = []
    j = i
    while j < len(s) and (limit is None or len(args) < limit):
        k = j
        while k < len(s) and s[k] in " \t":
            k += 1
        if k < len(s) and s[k] == "[" and not args:
            close = s.find("]", k)
            if close == -1:
                break
            j = close + 1
            continue
        if k < len(s) and s[k] == "{":
            content, j = _group(s, k)
            args.append(content)
            continue
        break
    return args, j


def _strip_commands(s: str) -> str:
    out: list[str] = []
    i = 0
    while i < len(s):
        c = s[i]
        if c == "\\":
            m = _CMD.match(s, i)
            if m is None:
                i += 1
                continue
            name, sym = m.group(1), m.group(2)
            j = m.end()
            if sym is not None:
                out.append(_SYMBOLS.get(sym, ""))
            elif name in _CITE:
                _, j = _args(s, j, 1)
                out.append("[1]")
            elif name in _REF:
                _, j = _args(s, j, 1)
                out.append("(1)")
            elif name in _DROP:
                _, j = _args(s, j, _ARITY.get(name, 1))
            elif name in _FOOTNOTE:
                args, j = _args(s, j)
                if args:
                    out.append(" (" + _strip_commands(args[-1]) + ")")
            elif name == "texttt":
                args, j = _args(s, j)
                code = _strip_commands(args[0]).replace("`", "") if args else ""
                out.append(f"{_CODE}{code}{_CODE}" if code else "")
            elif name == "url":
                args, j = _args(s, j)
                out.append(args[0] if args else "")
            elif name in _KEEP_LAST:
                args, j = _args(s, j)
                if args:
                    text = _strip_commands(args[-1])
                    out.append(f"{text} ({args[0]})" if name == "href" else text)
            elif name in _WORDS:
                out.append(_WORDS[name])
            else:
                args, j = _args(s, j)
                out.append(" ".join(_strip_commands(a) for a in args))
            i = j
            continue
        if c in "{}":
            i += 1
            continue
        out.append(" " if c == "~" else c)
        i += 1
    return "".join(out)


def _math_token(content: str) -> str:
    content = re.sub(r"\\label\{[^}]*\}", "", content)
    content = _SPACE.sub(" ", content).replace("`", "").strip()
    if not content:
        return ""
    return "`" + content[:_MATH_MAX].rstrip("\\ ") + "`"


def _protect_math(s: str, store: list[str]) -> str:
    def keep(content: str) -> str:
        store.append(_math_token(content))
        return f"{_MATH}{len(store) - 1}{_MATH}"

    s = _MATH_ENV.sub(lambda m: " " + keep(m.group(3)) + " ", s)
    s = _DISPLAY_DOLLARS.sub(lambda m: " " + keep(m.group(1)) + " ", s)
    s = _DISPLAY_BRACKETS.sub(lambda m: " " + keep(m.group(1)) + " ", s)
    s = _INLINE_PARENS.sub(lambda m: keep(m.group(1)), s)
    return str(_INLINE_DOLLAR.sub(lambda m: keep(m.group(1)), s))


def _captions(body: str) -> str:
    out: list[str] = []
    for m in re.finditer(r"\\caption\*?\s*(?:\[[^\]]*\]\s*)?(?=\{)", body):
        content, _ = _group(body, m.end())
        out.append(content)
    return "\n\n" + "\n\n".join(out) + "\n\n"


def _mark_headings(s: str) -> str:
    out: list[str] = []
    pos = 0
    for m in _SECTIONING.finditer(s):
        if m.start() < pos:
            continue
        title, end = _group(s, m.end())
        level = _LEVELS.get(m.group(1), 0)  # 0: \paragraph, resolved against the last heading
        # An end-of-line control comment after the title belongs to the heading, not to the
        # paragraph that follows it.
        trail = _SLOP_HTML.match(s, end)
        if trail:
            title, end = f"{title} {trail.group(0).strip()}", trail.end()
        out.append(s[pos : m.start()])
        out.append(f"\n\n{_HEADING}{level}{_HEADING}{title}\n\n")
        pos = end
    out.append(s[pos:])
    return "".join(out)


def _clean(text: str) -> str:
    text = _SPACE.sub(" ", text).strip()
    text = _EMPTY_PARENS.sub("", text)
    text = _SPACE_BEFORE_PUNCT.sub(r"\1", text)
    text = _SPACE_AFTER_OPEN.sub(r"\1", text)
    return str(_SPACE.sub(" ", text).strip())


def _document_body(s: str) -> str:
    """The text between ``\\begin{document}`` and ``\\end{document}``, located after comments
    are stripped (a commented-out ``%\\end{document}`` must not end the scan). Standalone
    control comments in the preamble, such as a top-of-file ``slopscore-disable-file``, are kept
    in front of the body."""
    m = _BODY.search(s)
    if m is None:
        return s
    kept = _SLOP_CHUNK.findall(s[: m.start()])
    body: str = m.group(1)
    return "".join(f"\n\n{c}\n\n" for c in kept) + body


def _protect_literals(s: str, store: list[str]) -> str:
    """Move ``\\verb`` text and URL arguments into ``store`` before the comment, math, heading,
    and command passes run, so ``\\verb|\\section{x}|`` is not a heading and ``a%20b`` is not a
    comment."""

    def keep(text: str) -> str:
        store.append(text)
        return f"{_LITERAL}{len(store) - 1}{_LITERAL}"

    s = _INLINE_VERB.sub(lambda m: keep("`" + m.group(2).replace("`", "") + "`"), s)
    return str(_URL_ARG.sub(lambda m: m.group(1) + keep(m.group(2)) + m.group(3), s))


def latex_to_prose_with_blocks(tex: str) -> tuple[str, list[BlockMeta]]:
    s = _VERBATIM.sub("\n\n", tex)
    literals: list[str] = []
    s = _protect_literals(s, literals)
    s = _SLOP_STANDALONE.sub(lambda m: f"\n\n{_COMMENT_LINE}<!-- {m.group(1)} -->\n\n", s)
    s = _SLOP_INLINE.sub(lambda m: f" <!-- {m.group(1)} -->", s)
    s = _COMMENT_ONLY_LINE.sub("", s)
    s = _COMMENT.sub(lambda m: m.group(1), s)
    s = _document_body(s)
    s = _FLOAT.sub(lambda m: _captions(m.group(2)), s)
    math: list[str] = []
    s = _protect_math(s, math)
    s = _DROP_ENV.sub("\n\n", s)
    s = _mark_headings(s)
    s = _ITEM_CMD.sub(lambda m: f"\n\n{_ITEM}" + (m.group(1) or "") + " ", s)
    s = _ENV_BEGIN.sub("\n\n", s)
    s = _ENV_END.sub("\n\n", s)
    s = _strip_commands(s)
    # LaTeX quotes (``x'' and `x') become plain quotes before any backtick is put back, so the
    # specificity feature never reads quoted prose as a backticked identifier.
    s = s.replace("``", '"').replace("''", '"').replace("`", "'").replace(_CODE, "`")
    s = re.sub(f"{_MATH}(\\d+){_MATH}", lambda m: math[int(m.group(1))], s)
    s = re.sub(f"{_LITERAL}(\\d+){_LITERAL}", lambda m: literals[int(m.group(1))], s)

    out: list[str] = []
    blocks: list[BlockMeta] = []
    pending: list[str] = []
    offset = 0
    last_level = 2

    def add(text: str, kind: str, level: int = 0) -> None:
        nonlocal offset
        if pending:
            text = "\n".join(pending) + "\n" + text
            pending.clear()
        if out:
            offset += 2  # the "\n\n" joiner
        start = offset
        out.append(text)
        offset += len(text)
        blocks.append(BlockMeta(start=start, end=offset, kind=kind, level=level))

    for chunk in re.split(r"\n[ \t]*\n", s):
        chunk = chunk.strip()
        if not chunk:
            continue
        if chunk.startswith(_COMMENT_LINE):
            pending.append(chunk[1:].strip())
            continue
        kind, level = "paragraph", 0
        if chunk.startswith(_HEADING):
            raw_level, _, chunk = chunk[1:].partition(_HEADING)
            level = int(raw_level) or last_level + 1
            if raw_level != "0":
                last_level = level
            kind = "heading"
        elif chunk.startswith(_ITEM):
            kind, chunk = "list_item", chunk[1:]
        text = _clean(chunk)
        if text:
            add(text, kind, level)
    if pending:  # control comments with no following block
        trailing = "\n".join(pending)
        pending.clear()
        add(trailing, "paragraph")
    return "\n\n".join(out), blocks


def latex_to_prose(tex: str) -> str:
    return latex_to_prose_with_blocks(tex)[0]


def ingest_latex(tex: str, source: str = "<string>") -> RawSource:
    prose, blocks = latex_to_prose_with_blocks(tex)
    return RawSource(text=prose, source_type=SourceType.latex, source=source, blocks=blocks)
