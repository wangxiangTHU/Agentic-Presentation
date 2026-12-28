"""Exercise original SlideGen functions in a temporary package, without initializing its agents."""

import contextlib
import importlib
import io
import json
import os
import shutil
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

from PIL import Image
from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf8")


def page(section, subtitle, bullet):
    return {
        "section": section,
        "subsection": subtitle,
        "template_id": "T1_TextOnly",
        "bullets": [{"text": bullet}],
        "source_ids": [subtitle],
    }


def check(source, temp):
    package = temp / "SlidesAgent"
    package.mkdir()
    (package / "__init__.py").touch()
    for name in ("layout_filler.py", "apply_color.py"):
        shutil.copyfile(source / "SlidesAgent" / name, package / name)
    sys.path.insert(0, str(temp))
    filler = importlib.import_module("SlidesAgent.layout_filler")
    template = Path("utils/slides_template/slides3_template.pptx")
    template.parent.mkdir(parents=True)
    shutil.copyfile(source / template, template)
    layouts = filler.scan_layout_placeholders(str(template))
    print("layouts", len(layouts))
    assert len(layouts) == 24
    left = page("等待时间", "拣货", "等待 28 小时")
    right = page("等待时间", "揽收", "等待 12 小时")
    third = page("结论", "试点", "复盘等待时间")
    for expected, test in [
        (1, [left, right]),
        (0, [left, third]),
        (0, [left, right | {"images": ["fig-7.png"]}]),
    ]:
        write(Path("pair.json"), {"slides": test})
        merged = filler.pair_T1_to_T19("pair.json")
        result = json.loads(Path("pair.json").read_text(encoding="utf8"))
        assert merged == expected
        assert len(result["slides"]) == 2 - expected
        if merged:
            assert "source_ids" not in json.dumps(result)
        print("pairs", merged, "result", result["slides"][0])
    fig = Path("warehouse.png")
    Image.new("RGB", (240, 130), "teal").save(fig)
    pic = Presentation(template)
    slide = pic.slides.add_slide(pic.slide_layouts.get_by_name("T2_ImageRight"))
    second = Path("warehouse2.png")
    Image.new("RGB", (240, 130), "orange").save(second)
    filler.insert_visuals_auto(slide, [fig, second])
    pictures = [obj for obj in slide.shapes if obj.shape_type == MSO_SHAPE_TYPE.PICTURE]
    print("pictures for two inputs", len(pictures))
    assert len(pictures) == 1
    assert pictures[0].image.blob == fig.read_bytes()
    args = SimpleNamespace(paper_name="audit", model_name_t="a", model_name_v="b", formula_mode=1)
    if os.name == "nt":
        try:
            filler.generate_pptx_from_plan(args, 3)
        except OSError as exc:
            print("unmodified path", type(exc).__name__, str(exc))
        token = "<{args.model_name_t}_{args.model_name_v}>"
        raw = (package / "layout_filler.py").read_text(encoding="utf8")
        print("path substitutions", raw.count(token))
        (package / "portable.py").write_text(
            raw.replace(token, "{args.model_name_t}_{args.model_name_v}"), encoding="utf8"
        )
        filler = importlib.import_module("SlidesAgent.portable")
    prefix = "a_b" if os.name == "nt" else "<a_b>"
    media = Path(prefix + "_images_and_tables")
    write(
        media / "audit_images.json",
        {"3": {"caption": "Figure 7. Warehouse", "image_path": str(fig)}},
    )
    paths = filler.resolve_visual_paths({"images": ["fig-7.png"]}, args)
    assert paths == [fig]
    print("matched by caption", paths)
    base = Path("contents/audit")
    plan = base / (prefix + "_slide_plan.json")
    write(plan, {"slides": [left, right, third]})
    write(
        base / (prefix + "_raw_content.json"),
        {
            "metadata": {"title": "仓库试点", "author": "Audit"},
            "sections": [
                {
                    "title": "等待时间",
                    "subsections": [
                        {"title": "拣货", "content": "note-A"},
                        {"title": "揽收", "content": "note-B"},
                    ],
                },
                {"title": "结论", "subsections": [{"title": "试点", "content": "note-C"}]},
            ],
        },
    )
    for name in ("figures", "formula_match"):
        write(base / f"{prefix}_{name}.json", {})
    log = io.StringIO()
    with contextlib.redirect_stdout(log):
        filler.generate_pptx_from_plan(args, 3)
    for line in log.getvalue().splitlines():
        if "WARN" in line or "pairs made" in line:
            print(line)
    saved = Presentation(base / "a_b_output_slides.pptx")
    for index, s in enumerate(saved.slides, 1):
        print(
            index,
            s.slide_layout.name,
            [sh.text for sh in s.shapes if sh.has_text_frame],
            s.notes_slide.notes_text_frame.text,
        )
    written = json.loads(plan.read_text(encoding="utf8"))["slides"]
    print("written-back plan", len(written))
    assert len(written) == 2
    assert [s.slide_layout.name for s in saved.slides] == [
        "Title Slide",
        "Mulu",
        "dan_mulu",
        "T19_2Text",
        "dan_mulu",
        "T1_TextOnly",
        "Last_page",
    ]
    body = [sh.text.strip() for sh in saved.slides[3].shapes if sh.has_text_frame]
    assert all(item["bullets"][0]["text"] in body for item in (left, right))
    assert not saved.slides[3].notes_slide.notes_text_frame.text.strip()
    assert "note-C" in saved.slides[5].notes_slide.notes_text_frame.text


if __name__ == "__main__":
    root = Path(sys.argv[1]).resolve()
    with TemporaryDirectory() as temp, contextlib.chdir(temp):
        check(root, Path(temp))
