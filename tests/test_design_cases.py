"""Only explicit, reproducible approvals may influence a future suggestion."""

from pathlib import Path

import pytest
from filelock import FileLock
from test_atomic import raw
from test_tools import call

from agentic_presentation.tools.api import invoke
from agentic_presentation.tools.workspace import browser_path, office_backend

CONTEXT = {
    "industry": "logistics",
    "purpose": "review",
    "audience": "leaders",
    "relationship": "ranking",
}


def test_empty_or_unreviewed_casebook(tmp_path):
    source = raw("chart")
    query = {"context": CONTEXT, "content": source["content"]}
    assert not call(tmp_path, "find_design_cases", **query).candidates
    assert not list(tmp_path.iterdir())
    task = call(tmp_path, "create_presentation_workspace", slide_count=1)
    args = {"workspace_id": task.workspace_id, "position": 1}
    record = args | {"context": CONTEXT, "source": source, "deck_evidence": "0" * 64}
    assert not invoke(tmp_path, "remember_design_case", record).ok
    assert not (Path(task.path) / "design-cases.json").exists()
    assert not call(tmp_path, "forget_design_case", **args).removed
    assert not invoke(
        tmp_path, "find_design_cases", query | {"context": CONTEXT | {"industry": "?"}}
    ).ok


def test_casebook_skips_broken_or_busy_workspaces(tmp_path):
    task = call(tmp_path, "create_presentation_workspace", slide_count=1)
    folder = Path(task.path)
    query = {"context": CONTEXT, "content": raw("chart")["content"]}
    (folder / "design-cases.json").write_text("not json")
    assert call(tmp_path, "find_design_cases", **query).skipped_workspaces == 1
    (folder / "design-cases.json").write_text("{}")
    with FileLock(folder / ".lock"):
        assert call(tmp_path, "find_design_cases", **query).skipped_workspaces == 1


def test_approved_case_retrieval_with_real_round_trip(tmp_path):
    if not browser_path() or not office_backend():
        pytest.skip("Needs Chromium and an Office renderer")
    book = call(tmp_path, "create_presentation_workspace", slide_count=2)
    ws = {"workspace_id": book.workspace_id}
    sources = [
        raw("chart", "consulting") | {"slide_id": key, "treatment": "wide_chart"}
        for key in ("one", "two")
    ]
    for i, source in enumerate(sources, 1):
        plan = call(tmp_path, "compose_atomic_slide", **source).plan
        call(tmp_path, "put_slide", **ws, position=i, plan=plan.model_dump())
    rendered = call(tmp_path, "render_deck", **ws)
    export = call(tmp_path, "export_pptx", **ws)
    # Test fixtures exercise state transitions only, never real visual acceptance.
    for i, token in enumerate([*rendered.evidence_ids, export.evidence_id], 1):
        review = {"evidence_id": token, "verdict": "pass", "summary": "Protocol fixture"}
        state = call(tmp_path, "record_review", **ws, position=i if i <= 2 else None, review=review)
    assert state.complete
    params = dict(context=CONTEXT, deck_evidence=state.deck_evidence, **ws)
    query = {"context": CONTEXT, "content": sources[0]["content"]}
    assert not call(tmp_path, "find_design_cases", **query).candidates
    for override in [{"deck_evidence": "a" * 64}, {"source": sources[0] | {"theme": "tech"}}]:
        record = params | {"position": 1, "source": sources[0]} | override
        assert not invoke(tmp_path, "remember_design_case", record).ok
    for i, source in enumerate(sources, 1):
        call(tmp_path, "remember_design_case", position=i, source=source, **params)
    record = (Path(book.path) / "design-cases.json").read_text(encoding="utf8")
    for private in ["Protocol fixture", query["content"]["title"], book.workspace_id, ".pptx"]:
        assert private not in record
    hits = call(tmp_path, "find_design_cases", **query)
    assert [c.model_dump() for c in hits.candidates] == [
        {"layout": "chart", "theme": "consulting", "treatment": "wide_chart", "reviewed_decks": 1}
    ]
    for change in [
        {"context": CONTEXT | {"medium": "stage"}},
        {"tags": ["并列"]},
        {"content": raw("cards")["content"]},
        {"theme": "stage"},
    ]:
        assert not call(tmp_path, "find_design_cases", **(query | change)).candidates
    assert call(tmp_path, "forget_design_case", **ws, position=1).removed
    assert call(tmp_path, "find_design_cases", **query).candidates
    current = call(tmp_path, "inspect_slide", **ws, position=1)
    call(
        tmp_path,
        "apply_slide_patch",
        **ws,
        position=1,
        expected_revision=current.revision,
        element_id="title",
        value="New",
    )
    assert not call(tmp_path, "find_design_cases", **query).candidates
    assert call(tmp_path, "forget_design_case", **ws, position=2).removed
    assert not call(tmp_path, "forget_design_case", **ws, position=2).removed
