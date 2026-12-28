import zipfile

import pytest
from PIL import Image
from pptx import Presentation
from test_pages import plan

from agentic_presentation.engines.html import html, screenshot
from agentic_presentation.engines.office import comparison, roundtrip
from agentic_presentation.engines.pptx import render_presentation, verify_pptx
from agentic_presentation.schemas import PagePlan
from agentic_presentation.tools.layouts import compile_page
from agentic_presentation.tools.workspace import Task, browser_path, office_backend


def sample(aspect="16:9"):
    return compile_page(PagePlan(**plan()), Task(slide_count=1, aspect=aspect))


def test_archive(tmp_path):
    page = sample("4:3")
    path = render_presentation([page], tmp_path / "file.pptx")
    pptx = Presentation(path)
    assert pptx.slide_width * 3 == pptx.slide_height * 4
    assert pptx.slides[0].shapes[1].text == "2018"
    with pytest.raises(ValueError):
        verify_pptx(path, [page, page])
    with pytest.raises(ValueError):
        verify_pptx(path, [sample()])
    path.write_bytes(b"broken")
    with pytest.raises(zipfile.BadZipFile):
        verify_pptx(path, [page])


def test_image_and_escape(tmp_path):
    data = plan() | {
        "title": "<script>Bad()</script>",
        "role": "chart",
        "content": {"chart": "chart.png"},
        "components": [{"id": "figure", "kind": "image", "bind": "chart"}],
    }
    page = compile_page(PagePlan(**data), Task(slide_count=1))
    Image.new("RGB", (150, 100), "navy").save(tmp_path / "chart.png")
    source = html(page, tmp_path)
    assert "<script>" not in source and "data:image/png" in source
    path = render_presentation([page], tmp_path / "image.pptx", tmp_path)
    assert Presentation(path).slides[0].shapes[1].image.size == (150, 100)


def test_real_roundtrip(tmp_path):
    chrome, office = browser_path(), office_backend()
    if not chrome or not office:
        pytest.skip("Needs Chromium and an Office renderer")
    page = sample()
    image, overflow = screenshot(html(page, tmp_path), page, chrome)
    assert not overflow
    preview = tmp_path / "preview.png"
    preview.write_bytes(image)
    path = render_presentation([page], tmp_path / "file.pptx")
    actual = tmp_path / "actual.png"
    roundtrip(path, [actual], (1280, 720), office)
    assert comparison(preview, actual, tmp_path / "diff.png") < 0.1
    with Image.open(actual) as im:
        assert im.convert("L").getextrema()[0] < 100
