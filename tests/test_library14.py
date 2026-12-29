import json
from pathlib import Path
from threading import Event
from types import SimpleNamespace

import pytest
from pptx import Presentation
from pptx.util import Inches, Pt

from agentic_presentation import distill as d
from agentic_presentation import library as lib
from agentic_presentation.library_office import eligible


def example(path, placeholder=False):
    deck = Presentation()
    deck.slide_width = Inches(13.333)
    for title in ["如何确定年度目标", "同比增长的来源", "如何落实项目计划"]:
        s = deck.slides.add_slide(deck.slide_layouts[6])
        for i, txt in enumerate(
            [
                title,
                "申报项目和验收条件按年度对照预算与实际",
                "私人内部代称甲乙丙，季度项目由负责人员验收",
            ]
        ):
            t = s.shapes.add_textbox(Inches(0.6), Inches(0.7 + 1.7 * i), Inches(10), Inches(0.82))
            t.text = "请输入标题" if placeholder and not i else txt
            t.text_frame.paragraphs[0].runs[0].font.size = Pt(20 if i else 36)
        s.notes_slide.notes_text_frame.text = "保密备注内容"
    deck.save(path)


def fake(sha, parsed):
    return {
        i: {
            "activity": 0.17,
            "brightness": 0.94,
            "balance": 0.91,
            "color_area": 0.15,
            "colors": ["#122344"],
            "ink_spread": 0.33,
            "style_quality": 0.8,
            "design_value": 0.7,
            "clip_margin": 0.03,
            "layout_quality": 0.7,
            "dhash": hex(2 ** (15 * i) - 1),
        }
        for i, _ in parsed["cards"]
    }


def test_scan_five_channels_and_privacy(tmp_path, monkeypatch):
    source = tmp_path / "source"
    source.mkdir()
    f = source / "私人文件.pptx"
    example(f)
    (source / "duplicate.pptx").write_bytes(f.read_bytes())
    (source / "other.pptx").write_bytes(b"corrupt")
    dest = tmp_path / "index"
    first = lib.build(source, dest, provider=fake)
    assert first["files"] == 1 and first["duplicates"] == 1 and len(first["skipped"]) == 1
    assert all(first["counts"].values()) and first["selected"] == 3
    assert lib.build(source, dest, provider=lambda *_: pytest.fail("miss"))["cache_hits"] == 1
    for p in dest.rglob("*"):
        if p.is_file():
            for token in ["私人内部", "私人文件", "保密备注", "如何确定年度目标"]:
                assert token.encode("utf8") not in p.read_bytes()
    monkeypatch.setattr(d, "DEFAULT", dest)
    assert not d.active()
    lib.enable(dest)
    data = d.active("retail")
    assert data["version"] == 14
    for budget in (1, 10, 85, 160):
        assert lib.digest(data, "trend", budget)["used"] <= budget
    assert lib.page_list(dest, "copy")
    lib.enable(dest, False)
    assert not d.active()


def test_preflight_interruption_and_placeholder(tmp_path):
    dest = tmp_path / "index"
    source = tmp_path / "sample.pptx"
    example(source, True)
    x = lib.build(source, dest, provider=fake)
    assert x["selected"] and not any(x["counts"][k] for k in ("copy", "industry", "narrative"))
    keep = (dest / lib.DB).read_bytes()
    stop = Event()
    stop.set()
    with pytest.raises(InterruptedError):
        lib.build(source, dest, stop=stop)
    y = lib.build(source, dest)
    assert not y["published"] and y["verified"] == 0
    assert keep == (dest / lib.DB).read_bytes()
    assert eligible(Path("x.pptm"))
    assert len(lib.page_list(dest, "excluded", preflight=True)) == 3


def test_guard_and_scope(tmp_path):
    f = tmp_path / "private.pptx"
    example(f)
    dest = tmp_path / "db"
    lib.build(f, dest, "retail", provider=fake)
    assert not lib.retrieve_index(dest, "finance")

    def candidate(a, b):
        return SimpleNamespace(
            score=80,
            factors={"design_value": a, "business_value": b, "template_vote": 1.0, "geometry": 78},
        )

    weak, better = candidate(0.2, 0.2), candidate(0.65, 0.8)
    assert not lib.compatible(better.factors, weak.factors)
    lib.calibrate([weak, better])
    assert weak.score == 79 and better.score == 80
    assert not lib.compatible({"type_floor": 1}, {"type_floor": 0})
    assert not lib.compatible({"quantitative_encoding": 4}, {"quantitative_encoding": 0})
    assert set(json.loads((dest / "last-scan.json").read_text("utf8"))["counts"]) == set(lib.KINDS)


def test_hidden_source_cache_and_disabled_mode(tmp_path, monkeypatch):
    f = tmp_path / "a.pptx"
    example(f)
    deck = Presentation(f)
    deck.slides[1]._element.set("show", "0")
    deck.save(f)
    dest = tmp_path / "index"
    report = lib.build(f, dest, provider=fake)
    assert report["reasons"]["隐藏页"] == 1
    assert not report["counts"]["narrative"]
    first = next((dest / "page-cache").glob("*.json"))
    first.write_text("{broken", "utf8")
    assert not lib.build(f, dest, provider=fake)["cache_hits"]
    monkeypatch.setattr(d, "DEFAULT", dest)
    lib.enable(dest)
    (dest / lib.DB).write_bytes(b"not a db")
    assert d.active("general") is None
