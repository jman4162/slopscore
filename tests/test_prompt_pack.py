"""The hand-generation prompt pack renders and imports offline (scripts/eval/prompts.py, v0.17)."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def prompts(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):  # type: ignore[no-untyped-def]
    spec = importlib.util.spec_from_file_location("prompts", _ROOT / "scripts/eval/prompts.py")
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, spec.name, mod)
    spec.loader.exec_module(mod)
    monkeypatch.setattr(mod, "CACHE", tmp_path / "cache")
    monkeypatch.setattr(mod, "TECH_SOURCES", tmp_path / "cache" / "technical_sources.jsonl")
    return mod


def _fake_sources(mod, text: str = "Ridge regression shrinks coefficients. " * 40) -> None:  # type: ignore[no-untyped-def]
    mod.TECH_SOURCES.parent.mkdir(parents=True)
    with mod.TECH_SOURCES.open("w", encoding="utf-8") as fh:
        for item in mod._pack()["technical"]["items"]:
            row = {"id": item["id"], "text": text, "word_count": len(text.split()), "url": "u"}
            fh.write(json.dumps(row) + "\n")


def test_write_prompts_need_no_cache_and_revise_prompts_do(prompts) -> None:  # type: ignore[no-untyped-def]
    n = len(prompts._pack()["technical"]["items"])
    ids = [pid for pid, _, _ in prompts.technical_prompts()]
    assert len(ids) == n and all(i.endswith("w") for i in ids)
    assert "fetch-technical" in prompts.render()
    _fake_sources(prompts)
    ids = [pid for pid, _, _ in prompts.technical_prompts()]
    assert len(ids) == 2 * n
    revise = {pid: p for pid, p, _ in prompts.technical_prompts()}["tk01r"]
    assert revise.startswith("Improve the exposition") and "Ridge regression shrinks" in revise


def test_import_labels_technical_replies(prompts, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    _fake_sources(prompts)
    model = tmp_path / "replies" / "some-model"
    model.mkdir(parents=True)
    (model / "tk01w.md").write_text("word " * 400, encoding="utf-8")
    (model / "tk01r.md").write_text("word " * 200, encoding="utf-8")
    (model / "tk02r.md").write_text("too short", encoding="utf-8")
    out = prompts.import_replies(tmp_path / "replies", with_human=True)
    rows = [json.loads(line) for line in out.read_text(encoding="utf-8").splitlines()]
    ai = {r["source_id"] + r["kind"][0]: r for r in rows if r["label"] == 1}
    assert set(ai) == {"tk01w", "tk01r"}
    assert ai["tk01w"]["subgroup"] == "gen2026tech_write_some-model"
    assert ai["tk01r"]["bucket"] == "edited_llm"
    human = [r for r in rows if r["subgroup"] == "gen2026tech_human"]
    assert len(human) == len(prompts._pack()["technical"]["items"])


def test_revise_reply_without_sources_is_reported(prompts, tmp_path: Path, capsys) -> None:  # type: ignore[no-untyped-def]
    model = tmp_path / "replies" / "some-model"
    model.mkdir(parents=True)
    (model / "tk01w.md").write_text("word " * 400, encoding="utf-8")
    (model / "tk01r.md").write_text("word " * 200, encoding="utf-8")
    out = prompts.import_replies(tmp_path / "replies", with_human=False)
    rows = [json.loads(line) for line in out.read_text(encoding="utf-8").splitlines()]
    assert [r["source_id"] + r["kind"][0] for r in rows] == ["tk01w"]
    err = capsys.readouterr().err
    assert "fetch-technical" in err and "some-model/tk01r.md" in err
