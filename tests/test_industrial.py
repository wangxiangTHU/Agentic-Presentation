from pathlib import Path

import pytest

from agentic_presentation.tools import design_checks, industrial
from agentic_presentation.tools.automatic import Story, Trial, best_sequence, inputs, theme_for

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "samples" / "industrial.json"
MEDIA = (
    SAMPLE.parent
    if (SAMPLE.parent / "plan.jpg").is_file()
    else ROOT / "examples" / "warehouse_media"
)


@pytest.fixture
def study(tmp_path):
    story = Story.model_validate_json(SAMPLE.read_bytes())
    pages = inputs(None, story.pages, asset_root=MEDIA)
    theme = theme_for(tmp_path, story)
    return pages, theme


def build(study, n, mode):
    pages, theme = study
    key, row = pages[n - 1]
    trial = Trial(variant=mode, layout=key, contrast_min=6)
    plan = industrial.build(key, row, mode, theme, trial, n, len(pages))
    return row, plan, trial


def check(row, plan, trial):
    nodes = [
        {"id": k, "text": str(v), "pt": 20, "rows": []}
        for k, v in {**plan.content, "title": plan.title}.items()
    ]
    return design_checks.review(row, plan, trial, None, nodes)


def test_industrial_binding(study):
    pages, _ = study
    seen = set()
    for i, (key, row) in enumerate(pages, 1):
        for mode in industrial.options(key, row, "industrial"):
            seen.add(mode)
            args = build(study, i, mode)
            checks = check(*args)
            assert checks["V01"]["status"] == "pass", (mode, checks["V01"])
            assert checks["V11"]["status"] == "pass"
            assert [
                args[1].content[l.id] for l in args[1].canvas.layers if l.kind == "image"
            ] == industrial.assets(row)
    assert {
        "industrial-rail",
        "industrial-ribbon",
        "industrial-loop",
        "industrial-mosaic",
        "industrial-orbit",
        "industrial-bridge",
        "industrial-satellite",
        "industrial-columns",
    } <= seen


def test_industrial_rejects_wrong_image_sequence(study):
    row, plan, trial = build(study, 4, "industrial-rail")
    a, b, *_ = [l.id for l in plan.canvas.layers if l.kind == "image"]
    plan.content[a], plan.content[b] = plan.content[b], plan.content[a]
    assert check(row, plan, trial)["V11"]["status"] == "block"
    plan.content["hero"] = "23 小时"
    assert check(row, plan, trial)["V01"]["status"] == "block"


def test_legacy_variants_can_still_compete(study, tmp_path):
    from agentic_presentation.tools.automatic import project

    rows, theme = study
    key, row = rows[7]
    for name in ("standard", "reverse"):
        assert project(tmp_path, key, row, theme, name, 1).title == row.content.title
    with pytest.raises(ValueError):
        project(tmp_path, *rows[3], theme, "standard", 1)


@pytest.mark.parametrize("attribute", ["width", "x"])
def test_industrial_edited_bar_fails(study, attribute):
    args = build(study, 3, "industrial-readout")
    bar = next(l for l in args[1].canvas.layers if l.id == "track2")
    setattr(bar, attribute, getattr(bar, attribute) + 0.1)
    assert check(*args)["V01"]["status"] == "block"


def test_industrial_bad_or_partial_slots(study):
    pages, _ = study
    key, row = pages[3]
    for pics in [row.gallery[:2], [row.gallery[0]] * 4]:
        with pytest.raises(ValueError):
            industrial.validate(key, row.model_copy(update={"gallery": pics}))
    with pytest.raises(ValueError):
        industrial.validate("quote", pages[4][1].model_copy(update={"metric": row.metric}))
    assert not industrial.options("cards", pages[7][1], "auto")
    assert industrial.options(key, row, "auto")


def test_deck_avoids_one_page_gap_when_cost_is_small():
    def trial(name, score=90):
        return Trial(
            variant="industrial-" + name, score=score, layout="cards", group="logic", family=name
        )

    rows = [[trial("field")], [trial("readout")], [trial("field"), trial("columns", 88)]]
    assert best_sequence(rows)[1] == [0, 0, 1]
    rows[2][1].score = 40
    assert best_sequence(rows)[1] == [0, 0, 0]
