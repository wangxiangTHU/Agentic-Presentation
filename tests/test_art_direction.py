"""Exercise the whole-deck tools at the same registry boundary as a host."""

import json
import shutil
from itertools import product
from pathlib import Path

import pytest
from test_atomic import raw
from test_tools import call

from agentic_presentation.tools.api import invoke
from agentic_presentation.tools.art_direction import Candidate, sequence
from agentic_presentation.tools.atomic import Compose, compose_atomic_slide
from agentic_presentation.tools.atomic_themes import palettes
from agentic_presentation.tools.treatments import choices
from agentic_presentation.tools.workspace import browser_path, office_backend
from examples.atomic_examples import SAMPLES
from examples.autonomous_deck import BRIEF, material, run


def request(root, pages):
    task = call(root, "create_presentation_workspace", slide_count=len(pages))
    return {
        "workspace_id": task.workspace_id,
        "brief": BRIEF,
        "pages": pages,
        "measure_text": False,
    }


def test_role_resolution_and_pins(tmp_path):
    page = {"purpose": "说明", "content": {"title": "时间安排", "subtitle": "下周一开始试点"}}
    block = {
        "purpose": "介绍",
        "content": {
            "title": "三项工作",
            "items": [
                {"heading": h, "body": "上午完成"} for h in ("安排人手", "核对资料", "检查货物")
            ],
        },
    }
    order = [page, block, block | {"tags": ["sequence"]}, page, page]
    pages = [p | {"slide_id": f"s{i}"} for i, p in enumerate(order)]
    pages[1]["treatment"] = "ledger"
    args = request(tmp_path, pages)
    result = call(tmp_path, "design_deck", **args, theme="tech")
    assert not result.ready and not result.measured and result.theme == "tech"
    assert [p.layout for p in result.pages] == ["cover", "cards", "steps", "quote", "closing"]
    assert result.pages[1].treatment == "ledger"
    assert len(result.pages[1].candidates) == 1
    assert "n0" not in result.pages[1].plan.content
    assert result.pages[2].plan.content["n0"] == "01"
    assert result == call(tmp_path, "design_deck", **args, theme="tech")
    assert not list(tmp_path.glob("*/slides/*.json"))


def test_context_and_errors_leave_no_partial_drafts(tmp_path):
    pages = material()[1:3]
    args = request(tmp_path, pages)
    proposed = call(tmp_path, "design_deck", **(args | {"brief": BRIEF | {"style": "editorial"}}))
    assert proposed.theme == "magazine" and proposed.direction.key == "editorial"
    for change, expected in [
        ({"pages": [pages[0]]}, "one page"),
        ({"pages": [pages[0]] * 2}, "Duplicate"),
        ({"pages": [pages[0], pages[1] | {"treatment": "columns"}]}, "Slide 2"),
        ({"pages": [pages[0], pages[1] | {"layout": "cover"}]}, "No compatible"),
        ({"pages": [pages[0], material()[3]]}, "pick.jpg"),
        ({"pages": [pages[0], material()[5] | {"tags": []}]}, "sequence"),
        ({"pages": [pages[0], pages[1] | {"source_claim_ids": ["missing"]}]}, "missing"),
    ]:
        result = invoke(tmp_path, "design_deck", args | change)
        assert not result.ok and expected in result.error.message, result.error
    assert not list(tmp_path.glob("*/slides/*.json"))


def test_all_treatments_keep_user_content(tmp_path):
    for name, (_, content) in SAMPLES.items():
        for theme in palettes():
            args = raw(name, theme) | {"layout": name}
            original = compose_atomic_slide(tmp_path, Compose(**args)).plan
            for kind in choices(name, "image" in content):
                plan = compose_atomic_slide(tmp_path, Compose(**args, treatment=kind)).plan
                assert plan.title == original.title and plan.role == original.role

                expected = original.content.copy()
                if name == "cards" and kind != "classic":
                    for i in range(3):
                        assert expected.pop(f"order{i}") == f"{i + 1:02}"
                assert plan.content == expected, (name, theme, kind)


def test_protected_asset_and_reproducible_recipe(tmp_path):
    source = material()[0] | {
        "subject": {"left": 0, "top": 0, "right": 1, "bottom": 1},
        "treatment": "panorama",
    }
    args = request(tmp_path, [source])
    assets = tmp_path / args["workspace_id"] / "assets"
    shutil.copy(Path(__file__).parents[1] / "examples/warehouse_media/aisle.jpg", assets)
    proposal = call(tmp_path, "design_deck", **args)
    chosen = proposal.pages[0]
    assert chosen.placement.fit == "contain" and "contain" in chosen.candidates[0].warnings[-1]
    replay = source | {
        "layout": chosen.layout,
        "theme": proposal.theme,
        "placement": chosen.placement.model_dump(),
    }
    assert call(tmp_path, "compose_atomic_slide", **replay).plan == chosen.plan
    source["placement"] = {"fit": "cover"}
    result = invoke(tmp_path, "design_deck", args)
    assert not result.ok and "subject cannot fit" in result.error.message


def test_sequence_global_optimum_and_hard_rejections():
    def option(key, score):
        return Candidate(treatment=key, family=key, merit=score)

    rows = [
        [option("columns", 10), option("ledger", 8)],
        [option("columns", 10), option("ledger", None)],
        [option("columns", 10), option("ledger", 9)],
        [option("columns", 10), option("ledger", 8)],
    ]

    def value(plan):
        if any(c.merit is None for c in plan):
            return float("-inf")
        a, b, c, d = [v.family for v in plan]
        cost = 9 if a == b else 0
        for x, y, z in ((a, b, c), (b, c, d)):
            cost += 18 if x == y == z else 9 if y == z else 2 if x == z else 0
        return sum(v.merit for v in plan) - cost

    selected = sequence(rows)
    assert selected[0][0] == "ledger" and selected[1][0] == "columns"
    optimum = max(value(plan) for plan in product(*rows))
    total = sum(
        next(i.merit for i in row if i.treatment == choice) + penalty
        for row, (choice, penalty) in zip(rows, selected, strict=True)
    )
    assert total == optimum


def test_audit_repetition_and_title_drift(tmp_path):
    task = call(tmp_path, "create_presentation_workspace", slide_count=4)
    ws = {"workspace_id": task.workspace_id}
    for i in range(4):
        data = raw("chart", "consulting") | {"slide_id": f"s{i}"}
        plan = call(tmp_path, "compose_atomic_slide", **data).plan
        title = next(f for f in plan.canvas.layers if f.id == "title")
        if i == 3:
            title.color = "#274867"
            title.size -= 4
        call(tmp_path, "put_slide", **ws, position=i + 1, plan=plan.model_dump())
    audit = call(tmp_path, "audit_deck_design", **ws, measure_pixels=False)
    assert not audit.measured and not audit.office_evidence
    assert all(p.contrast_checks == 0 and not p.evidence_id for p in audit.pages)
    assert {(f.position, f.code) for f in audit.findings} >= {
        (3, "repeated_layout"),
        (4, "title_style"),
        (4, "title_font_size"),
        (1, "small_text"),
    }
    if browser_path():
        assert not invoke(tmp_path, "audit_deck_design", ws).ok


def test_audit_detects_low_contrast_without_writing_a_revision(tmp_path):
    if not browser_path():
        pytest.skip("Needs Chromium")
    task = call(tmp_path, "create_presentation_workspace", slide_count=1)
    ws = {"workspace_id": task.workspace_id}
    source = raw("chart", "consulting")
    plan = call(tmp_path, "compose_atomic_slide", **source).plan
    next(f for f in plan.canvas.layers if f.id == "subtitle").color = "#EEEEEE"
    before = call(tmp_path, "put_slide", **ws, position=1, plan=plan.model_dump())
    call(tmp_path, "render_deck", **ws)
    audit = call(tmp_path, "audit_deck_design", **ws)
    assert not audit.office_evidence
    assert any(f.code == "weak_contrast" and f.element_id == "subtitle" for f in audit.findings)
    assert call(tmp_path, "inspect_slide", **ws, position=1).revision == before.revision


def test_demo_render_evidence_and_expiry(tmp_path):
    if not browser_path() or not office_backend():
        pytest.skip("Needs Chromium and an Office renderer")
    folder = run(tmp_path)
    ws = {"workspace_id": folder.name}
    design = json.loads((folder / "design.json").read_text(encoding="utf8"))
    audit = json.loads((folder / "audit.json").read_text(encoding="utf8"))
    assert design["ready"] and audit["measured"] and audit["office_evidence"]
    request = json.loads((folder / "vision-request.json").read_text(encoding="utf8"))
    board = call(tmp_path, "refine_slide_design", **request)
    assert board.status == "needs_review" and not request["auto_sample"]
    deck = json.loads((folder / "deck-vision-request.json").read_text(encoding="utf8"))
    overview = call(tmp_path, "refine_deck_design", **deck)
    assert overview.phase == "overview" and not deck["auto_sample"]
    assert len(deck["evidence_ids"]) == len(deck["sources"]) == len(design["pages"])
    assert all(p["contrast_checks"] and p["office_delta"] is not None for p in audit["pages"])
    assert all(p["smallest_pt"] >= 16 for p in audit["pages"])
    assert not any(f["code"] == "weak_contrast" for f in audit["findings"])
    assert len({p["treatment"] for p in design["pages"]}) >= 5
    state = call(tmp_path, "get_task_status", **ws)
    assert not state.complete and not state.reviews
    (folder / "qa/office-1.png").write_bytes(b"stale")
    assert not call(tmp_path, "get_task_status", **ws).deck_evidence
    (folder / "qa/slide-1.png").write_bytes(b"stale")
    assert not invoke(tmp_path, "audit_deck_design", ws).ok
