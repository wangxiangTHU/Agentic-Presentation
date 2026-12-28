"""Comparison exports must retain the same content, assets and rendering evidence."""

import json

import pytest

from agentic_presentation import auto, comparison
from agentic_presentation.tools.pages import file_hash


def test_compare_copies_story_and_respects_selected_palette(monkeypatch, tmp_path):
    original = auto.parse_outline("# 同一篇\n一段话")
    original.accent = "#006555"
    before = original.model_dump()
    calls = []

    def capture(s, assets, home, progress, gallery):
        assert s.pages == original.pages and s.pages is not original.pages
        assert s.accent == original.accent and s.theme == "consulting"
        calls.append(s.direction)
        s.pages[0].content.title = "不应影响下一份"
        return home / s.direction / "answer.pptx"

    monkeypatch.setattr(auto, "generate", capture)
    monkeypatch.setattr(comparison, "build_review", lambda paths, target: None)
    auto.compare(original, tmp_path, tmp_path, theme="consulting")
    assert calls == ["briefing", "journal", "keynote"]
    assert original.model_dump() == before


def test_review_checks_assets_office_and_escaping(tmp_path):
    paths = {}
    title = "文字</script>保留"
    for key, backend in zip(comparison.PROFILES, ["powerpoint", "libreoffice", None], strict=True):
        root = tmp_path / key
        qa = root / "qa"
        qa.mkdir(parents=True)
        (root / "assets").mkdir()
        (root / "assets/p.png").write_bytes(b"one")
        path = root / "answer.pptx"
        path.write_bytes(b"pptx")
        paths[key] = path
        (root / "input.json").write_text(
            json.dumps({"pages": [{"content": {"image": "p.png", "title": title}}]}),
            encoding="utf8",
        )
        shot = qa / "office-1.png"
        shot.write_bytes(b"office")
        (qa / "slide-1.png").write_bytes(b"preview")
        (qa / "build.json").write_text(
            json.dumps(
                {
                    "backend": backend,
                    "files": {shot.name: file_hash(shot)},
                    "pptx_hash": file_hash(path),
                }
            )
        )
        tr = {"variant": key + "-cover", "diagnostics": {}, "score": 73}
        choice = {"selected": tr["variant"], "plan": {"title": title}, "trials": [tr]}
        theme = {"accent": "#000000", "foreground": "#111111", "background": "#FFFFFF"}
        (root / "selection.json").write_text(json.dumps({"pages": [choice], "theme": theme}))

    target = tmp_path / "compare.html"
    html = comparison.build_review(paths, target).read_text(encoding="utf8")
    assert html.count("</script>") == 1
    assert "PowerPoint" in html and "LibreOffice" in html and "cHJldmlldw==" in html
    with pytest.raises(ValueError, match="PowerPoint"):
        comparison.build_difference(paths, paths, tmp_path / "blocked.html")
    for path in paths.values():
        manifest = path.parent / "qa/build.json"
        record = json.loads(manifest.read_text())
        record["backend"] = "powerpoint"
        manifest.write_text(json.dumps(record))
    verified = comparison.build_difference(paths, paths, tmp_path / "pair.html").read_text(
        encoding="utf8"
    )
    assert verified.count("</script>") == 1 and verified.count("data:image/png;base64,") == 1
    # Separate case groups may differ from one another. Within a case a change of
    # audience context is allowed, a changed palette, outline or photo is not.
    import shutil

    after = {}
    labels = {"briefing": "工程交付", "journal": "品牌发布"}
    before = {k: paths[k] for k in labels}
    for key in labels:
        src = paths[key].parent
        inp = src / "input.json"
        book = json.loads(inp.read_text())
        book["pages"][0]["content"]["title"] = key
        inp.write_text(json.dumps(book))
        dest = tmp_path / ("new-" + key)
        shutil.copytree(src, dest)
        after[key] = dest / "answer.pptx"
        (dest / "input.json").write_text(
            json.dumps(dict(book, industry="software", occasion="review"))
        )
    case_target = tmp_path / "cases.html"
    comparison.build_difference(before, after, case_target, cases=labels)
    assert "只看变化" in case_target.read_text(encoding="utf8")
    with pytest.raises(ValueError, match="场景"):
        comparison.build_difference(before, {}, case_target, cases=labels)
    for change in ({"accent": "#000000"}, {"direction": "journal"}, {"pages": []}):
        (dest / "input.json").write_text(json.dumps(dict(book, **change)))
        with pytest.raises(ValueError, match="大纲"):
            comparison.build_difference(before, after, case_target, cases=labels)
    for key in labels:
        (paths[key].parent / "input.json").write_text(
            json.dumps({"pages": [{"content": {"image": "p.png", "title": title}}]})
        )
    (tmp_path / "journal/assets/p.png").write_bytes(b"two")
    with pytest.raises(ValueError, match="配图"):
        comparison.build_review(paths, target)
    (tmp_path / "journal/assets/p.png").write_bytes(b"one")
    (tmp_path / "journal/qa/office-1.png").write_bytes(b"other")
    with pytest.raises(ValueError, match="回读图"):
        comparison.build_review(paths, target)
    assert target.read_text(encoding="utf8") == html
