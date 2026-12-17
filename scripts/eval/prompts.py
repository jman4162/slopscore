"""Prompt pack for a hand-generated 2026 AI slice (eval-only; the replies are not committed).

Every cached corpus predates the mid-2026 patterns Wikipedia's AI Cleanup project now lists as
most common, so new rules could be measured only for false-positive cost. This pack gets
current-model text without API keys: ``render`` prints one prompt per source article for a person
to paste into each chat model, and ``import`` reads the saved replies into a labelled JSONL.

The design follows Graphite's 2026 "AI Tells" study. Each prompt carries a topic and terse fact
notes written from a human article (``prompt_pack.json``), never the article's own wording, and
asks for a matched length with no style instruction, so the model's default register shows.
``import --with-human`` also writes the source articles as label-0 rows, giving matched pairs.

A second, technical pack (v0.17) tests the ``exposition_tropes`` rules. Each of its articles
gives two prompts: ``<id>w`` writes a textbook section from fact notes, and ``<id>r`` asks the
model to improve the article's own lead section, taken from its last Wikipedia revision before
2022. ``fetch-technical`` downloads those sections to the cache first; they are CC-BY-SA and stay
out of the repo.

    python scripts/eval/prompts.py fetch-technical
    python scripts/eval/prompts.py render > prompts.md
    # save each reply as <dir>/<model>/<id>.md, e.g. ~/gen2026/claude-opus-5-5/fw119.md
    python scripts/eval/prompts.py import ~/gen2026 --with-human
"""

from __future__ import annotations

import argparse
import html
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

CACHE = Path.home() / ".cache" / "slopscore"
PACK = Path(__file__).with_name("prompt_pack.json")
OUT_NAME = "generated_2026"
TECH_SOURCES = CACHE / "technical_sources.jsonl"
_WIKI_API = "https://en.wikipedia.org/w/api.php"
_UA = "slopscore-eval/0.5 (https://github.com/jman4162/slopscore)"
_SUFFIXES = (".md", ".txt")
# A reply this far under its target was probably cut off or refused; it is reported, not kept.
_MIN_FRACTION = 0.5


def _pack() -> dict:
    return json.loads(PACK.read_text(encoding="utf-8"))


def prompt_for(item: dict, template: str) -> str:
    notes = "\n".join(f"- {n}" for n in item["notes"])
    return template.format(words=item["words"], topic=item["topic"], notes=notes)


def _wiki(params: dict) -> dict:
    query = urllib.parse.urlencode({**params, "format": "json", "formatversion": 2})
    req = urllib.request.Request(f"{_WIKI_API}?{query}", headers={"User-Agent": _UA})
    with urllib.request.urlopen(req, timeout=60) as resp:
        return json.load(resp)


# Innermost <table> first, repeated: sidebars and navboxes nest tables and carry <li> link lists.
_TABLE = re.compile(r"<table[^>]*>(?:(?!<table).)*?</table>", re.DOTALL)
_TEX = re.compile(
    r'<span class="mwe-math-element[^"]*">.*?<annotation encoding="application/x-tex">(.*?)'
    r"</annotation>.*?</span>(?:\s*<img[^>]*>)?",
    re.DOTALL,
)


def _tex(m: re.Match[str]) -> str:
    tex = html.unescape(m.group(1)).strip()
    if tex.startswith("{\\displaystyle ") and tex.endswith("}"):
        tex = tex[len("{\\displaystyle ") : -1]
    return f"${tex.strip()}$"


def _section_text(revid: int, section: int) -> str:
    """Paragraphs and list items of one section of a revision, with math as $TeX$."""
    page = _wiki({"action": "parse", "oldid": revid, "prop": "text", "section": section})
    markup = _TEX.sub(_tex, page["parse"]["text"])
    while _TABLE.search(markup):
        markup = _TABLE.sub("", markup)
    markup = re.sub(r"<sup[^>]*>.*?</sup>", "", markup, flags=re.DOTALL)  # footnote markers
    blocks = re.findall(r"<(p|li)>(.*?)</\1>", markup, flags=re.DOTALL)
    out = []
    for tag, body in blocks:
        text = " ".join(html.unescape(re.sub(r"<[^>]+>", "", body)).split())
        if text:
            out.append(f"- {text}" if tag == "li" else text)
    return "\n\n".join(out)


def fetch_technical() -> Path:
    """Lead sections of the technical articles, as of their last revision before the pack's date.
    A lead under ``min_source_words`` takes the next section too (at most three sections)."""
    tech = _pack()["technical"]
    rows = []
    for item in tech["items"]:
        query = _wiki(
            {
                "action": "query",
                "prop": "revisions",
                "titles": item["title"],
                "rvlimit": 1,
                "rvstart": tech["before"],
                "rvdir": "older",
                "rvprop": "ids|timestamp",
                "redirects": 1,
            }
        )
        rev = query["query"]["pages"][0]["revisions"][0]
        parts: list[str] = []
        for section in range(3):
            parts.append(_section_text(rev["revid"], section))
            if len(" ".join(parts).split()) >= tech["min_source_words"]:
                break
            time.sleep(0.5)
        text = "\n\n".join(p for p in parts if p)
        rows.append(
            {
                "id": item["id"],
                "title": item["title"],
                "revid": rev["revid"],
                "timestamp": rev["timestamp"],
                "url": f"https://en.wikipedia.org/w/index.php?oldid={rev['revid']}",
                "text": text,
                "word_count": len(text.split()),
            }
        )
        print(
            f"  {item['id']} {item['title']}: rev {rev['revid']} ({rev['timestamp']}), "
            f"{rows[-1]['word_count']} words"
        )
        time.sleep(0.5)
    CACHE.mkdir(parents=True, exist_ok=True)
    with TECH_SOURCES.open("w", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"[technical] wrote {len(rows)} source sections to {TECH_SOURCES}")
    return TECH_SOURCES


def _tech_sources() -> dict[str, dict]:
    if not TECH_SOURCES.exists():
        return {}
    with TECH_SOURCES.open(encoding="utf-8") as fh:
        return {r["id"]: r for r in map(json.loads, fh)}


def technical_prompts() -> list[tuple[str, str, dict]]:
    """(prompt id, prompt text, metadata) for every technical prompt whose inputs are available.
    Revise prompts need ``fetch-technical`` first."""
    tech = _pack()["technical"]
    sources = _tech_sources()
    out = []
    for item in tech["items"]:
        notes = "\n".join(f"- {n}" for n in item["notes"])
        write = tech["templates"]["write"].format(
            words=item["words"], topic=item["topic"], notes=notes
        )
        out.append((f"{item['id']}w", write, {"kind": "write", "words": item["words"]}))
        src = sources.get(item["id"])
        if src is not None:
            revise = tech["templates"]["revise"].format(text=src["text"])
            out.append((f"{item['id']}r", revise, {"kind": "revise", "words": src["word_count"]}))
    return out


def render() -> str:
    pack = _pack()
    tech = technical_prompts()
    parts = [
        "# slopscore 2026 prompt pack",
        "",
        f"{len(pack['items']) + len(tech)} prompts. Paste each into a new chat with no custom "
        "instructions,",
        "memory, or style settings, and save the reply exactly as given (keep any preamble or",
        "Markdown) as `<dir>/<model>/<id>.md`. Use one folder per model, named for the model",
        "and version the chat showed (e.g. `gpt-6`, `claude-opus-5-5`, `gemini-3-1-pro`).",
        "",
    ]
    if not _tech_sources():
        parts += ["Run `prompts.py fetch-technical` first to include the revise prompts.", ""]
    for item in pack["items"]:
        parts += [f"## {item['id']}", "", "```text", prompt_for(item, pack["template"]), "```", ""]
    for pid, prompt, _ in tech:
        parts += [f"## {pid}", "", "```text", prompt, "```", ""]
    return "\n".join(parts)


def _source_rows(name: str) -> list[dict]:
    path = CACHE / f"{name}.jsonl"
    with path.open(encoding="utf-8") as fh:
        return [json.loads(line) for line in fh]


def import_replies(root: Path, with_human: bool) -> Path:
    items = {i["id"]: i for i in _pack()["items"]}
    tech = {pid: meta for pid, _, meta in technical_prompts()}
    # Revise prompts exist only once fetch-technical has cached their sources; a reply to one
    # without the sources is reported, not dropped silently.
    revise_ids = {f"{i['id']}r" for i in _pack()["technical"]["items"]}
    rows: list[dict] = []
    skipped: list[str] = []
    unsourced: list[str] = []
    for model_dir in sorted(p for p in root.iterdir() if p.is_dir()):
        for path in sorted(model_dir.iterdir()):
            if path.suffix not in _SUFFIXES:
                continue
            if path.stem in revise_ids and path.stem not in tech:
                unsourced.append(f"{model_dir.name}/{path.name}")
                continue
            if path.stem not in items.keys() | tech.keys():
                continue
            text = path.read_text(encoding="utf-8").strip()
            words = len(text.split())
            if path.stem in tech:
                meta = tech[path.stem]
                if words < _MIN_FRACTION * meta["words"]:
                    skipped.append(f"{model_dir.name}/{path.name} ({words} words)")
                    continue
                rows.append(
                    {
                        "text": text,
                        "label": 1,
                        "bucket": "raw_llm" if meta["kind"] == "write" else "edited_llm",
                        "subgroup": f"gen2026tech_{meta['kind']}_{model_dir.name}",
                        "model": model_dir.name,
                        "source_id": path.stem[:-1],
                        "kind": meta["kind"],
                        "target_words": meta["words"],
                        "word_count": words,
                    }
                )
                continue
            item = items[path.stem]
            if words < _MIN_FRACTION * item["words"]:
                skipped.append(f"{model_dir.name}/{path.name} ({words} words)")
                continue
            rows.append(
                {
                    "text": text,
                    "label": 1,
                    "bucket": "raw_llm",
                    "subgroup": f"gen2026_{model_dir.name}",
                    "model": model_dir.name,
                    "source_id": item["id"],
                    "target_words": item["words"],
                    "word_count": words,
                }
            )
    if with_human:
        cache: dict[str, list[dict]] = {}
        missing = sorted(
            {i["source"] for i in items.values() if not (CACHE / f"{i['source']}.jsonl").exists()}
        )
        for name in missing:
            print(f"  no human rows from {name}: not in {CACHE} (run fetch.py)", file=sys.stderr)
        for item in items.values():
            if item["source"] in missing:
                continue
            if item["source"] not in cache:
                cache[item["source"]] = _source_rows(item["source"])
            text = cache[item["source"]][item["row"]]["text"]
            rows.append(
                {
                    "text": text,
                    "label": 0,
                    "bucket": "human_good",
                    "subgroup": "gen2026_human",
                    "source_id": item["id"],
                    "word_count": len(text.split()),
                }
            )
        for src in _tech_sources().values():
            rows.append(
                {
                    "text": src["text"],
                    "label": 0,
                    "bucket": "human_good",
                    "subgroup": "gen2026tech_human",
                    "source_id": src["id"],
                    "url": src["url"],
                    "word_count": src["word_count"],
                }
            )
    CACHE.mkdir(parents=True, exist_ok=True)
    out = CACHE / f"{OUT_NAME}.jsonl"
    with out.open("w", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    ai = sum(r["label"] for r in rows)
    print(f"[{OUT_NAME}] wrote {len(rows)} rows ({ai} AI, {len(rows) - ai} human) to {out}")
    for s in skipped:
        print(f"  skipped (under {_MIN_FRACTION:.0%} of target): {s}", file=sys.stderr)
    for s in unsourced:
        print(f"  skipped (run `prompts.py fetch-technical` first): {s}", file=sys.stderr)
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("render", help="print every prompt as one Markdown document")
    sub.add_parser("fetch-technical", help="download the technical pack's pre-2022 source sections")
    imp = sub.add_parser("import", help="read <dir>/<model>/<id>.md replies into the cache")
    imp.add_argument("root", type=Path)
    imp.add_argument("--with-human", action="store_true", help="add the matched source articles")
    args = ap.parse_args()
    if args.cmd == "render":
        print(render())
    elif args.cmd == "fetch-technical":
        fetch_technical()
    else:
        import_replies(args.root.expanduser(), args.with_human)


if __name__ == "__main__":
    main()
