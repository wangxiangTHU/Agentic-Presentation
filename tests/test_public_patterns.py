import json
from pathlib import Path

import pytest

from agentic_presentation import template_research
from agentic_presentation.auto import load_story
from agentic_presentation.tools import design_checks
from agentic_presentation.tools import public_patterns as pp
from agentic_presentation.tools.atomic_catalog import AtomicContent
from agentic_presentation.tools.automatic import RawPage, Trial, theme_for


def test_sample_gate_excludes_downloads_and_weak_hierarchy():
    for s in [
        "如何开始 · 字体下载",
        "How to Use This Presentation",
        "Free templates for all",
        "Icons\nResource Page",
        "Fonts In this Presentation",
    ]:
        assert template_research.resource(s)
    assert not template_research.resource("How to use customer feedback")
    assert sum(template_research.quality(0.58, 1.09, 14, 0.87, False).values()) < 3
    assert sum(template_research.quality(0.8, 1.45, 18, 0.51, False).values()) == 4


source = Path(__file__).parents[1] / "samples" / "annual.txt"


def test_source_balance_and_filter():
    def rec(n, margin, flags=None):
        example = dict.fromkeys(["ratio", "gap", "align", "photo", "active", "headline", "body"])
        return [
            {**example, "kind": "photo", "margin": margin, "flags": flags or []} for _ in range(n)
        ]

    profile = template_research.summarize(
        {
            "a": {"domain": "example1", "pages": rec(100, 0.1)},
            "b": {"domain": "example2", "pages": rec(2, 0.2) + rec(20, 0.9, ["small_type"])},
        }
    )
    assert profile["all"]["margin"] == 0.15
    assert profile["photo"]["sites"] == 2
    assert profile["all"]["pages"] == 102


def test_incremental_batches_retain_only_new_signatures():
    from agentic_presentation.batch_research import extend

    def sample(sha, key):
        return {"sha256": sha, "pages": [{"signature": key, "flags": []}]}

    base = {"a": sample("1", "grid")}
    merged = extend(base, {"b": sample("2", "grid"), "c": sample("3", "side")})
    assert merged["b"]["pages"][0]["flags"] == ["repeat"]
    assert not merged["c"]["pages"][0]["flags"]
    assert extend(merged, base) == merged
    first = sample("4", "result")
    first["pages"][0]["flags"] = ["no_render"]
    fixed = extend({"d": first}, {"d": sample("4", "result")})
    assert fixed["d"]["pages"][0]["flags"] == []
    with pytest.raises(ValueError):
        extend(base, {"a": sample("2", "other")})


def test_batch_preflight_blocks_unsupported_package_parts(tmp_path):
    from zipfile import ZipFile

    from agentic_presentation.batch_research import safe_parts

    archive = tmp_path / "study.pptx"
    for key, value, reason in [
        ("ppt/embeddings/oleObject1.bin", b"", "embedded_object"),
        ("ppt/vbaProject.bin", b"", "active_content"),
        (
            "ppt/_rels/slide.xml.rels",
            b'<Relationships><Relationship Type="image" TargetMode="External" /></Relationships>',
            "external_data",
        ),
    ]:
        with ZipFile(archive, "w") as pkg:
            pkg.writestr("[Content_Types].xml", b"test")
            pkg.writestr(key, value)
        with ZipFile(archive) as pkg:
            assert safe_parts(pkg) == reason


def test_aggregate_is_numeric_and_sparse_fields_fall_back():
    assert all(isinstance(x, (int, float)) for v in pp.PROFILE.values() for x in v.values())
    assert pp.measure("table", "active") == pp.PROFILE["all"]["active"]
    assert pp.measure("split", "photo") == pp.PROFILE["photo"]["photo"]


@pytest.mark.parametrize(
    "amount", ["70 万元", "70.1 万元", "-70 万元", "70 元", "另有 1 万元和70 万元"]
)
def test_reconcile_only_when_sum_and_unit_are_verified(amount):
    row = load_story(source, annual_mode="annual_review").pages[5]
    row.content.items[1].body = amount
    assert bool(pp.verified_parts(row.content, row.source_note)) == (amount == "70 万元")


def test_ratio_bar_distortion_rejected(tmp_path):
    ctx = load_story(source, annual_mode="annual_review")
    row = ctx.pages[5]
    row.slide_id = "deficit"
    row.purpose = "核对差距"
    trial = Trial(variant="study-reconcile", layout="compare", contrast_min=7)
    plan = pp.build("compare", row, trial.variant, theme_for(tmp_path, ctx), trial, 1, 1, ctx)
    nodes = [
        {"id": k, "text": v, "pt": 20, "rows": []}
        for k, v in {"title": plan.title, **plan.content}.items()
    ]

    def status():
        return design_checks.review(row, plan, trial, "R5", nodes)["V02"]["status"]

    assert status() == "pass"
    segment = next(n for n in nodes if n["id"] == "segment0")
    assert segment["text"] == "72%"
    segment["text"] = "28%"
    assert status() == "block"
    segment["text"] = "72%"
    next(r for r in plan.canvas.layers if r.id == "amountBar0").width *= 0.7
    assert status() == "block"


def test_image_is_a_slot_and_color_is_not_stored(tmp_path):
    ctx = load_story(source, annual_mode="annual_plan")
    ctx.theme = "consulting"
    ctx.accent = "#284775"
    row = RawPage(
        slide_id="pic",
        purpose="观察现场",
        content=AtomicContent(title="实地观察", subtitle="沿入口查验指引", image="site.jpg"),
    )
    assert pp.options("split", row.content, None, ctx).keys() == {"study-photo"}
    variant = "study-photo"
    plan = pp.build(
        "split", row, variant, theme_for(tmp_path, ctx), Trial(variant=variant), 1, 1, ctx
    )
    assert plan.content["image"] == "site.jpg"
    assert ctx.accent in plan.model_dump_json()
    ctx.direction = "minimal"
    assert not pp.options("split", row.content, None, ctx)


def test_analyzer_no_render_means_exclusion(tmp_path):
    from pptx import Presentation
    from pptx.util import Inches

    ppt = Presentation()
    page = ppt.slides.add_slide(ppt.slide_layouts[6])
    page.shapes.add_textbox(Inches(1), Inches(2), Inches(4), Inches(1)).text = "confidential-marker"
    ppt.save(tmp_path / "test.pptx")
    data, summary = template_research.run(
        {"test": {"name": "one", "url": "https://example.org/"}}, tmp_path, None
    )
    assert not summary and "no_render" in data["test"]["pages"][0]["flags"]
    assert "confidential-marker" not in json.dumps(data)
