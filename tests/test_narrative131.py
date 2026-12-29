from collections import Counter
from pathlib import Path

from agentic_presentation.auto import load_story, parse_outline
from agentic_presentation.distill import retrieve
from agentic_presentation.insights import enrich
from agentic_presentation.narrative import reconcile
from agentic_presentation.pattern_digest import digest, quality, rank


def annual(mode):
    return load_story(Path(__file__).parents[1] / "samples/annual.txt", annual_mode=mode)


def test_cross_checks_and_project_scope():
    a = annual("annual_plan")
    new, trace = enrich(a)
    assert len(trace["narrative"]["checks"]) == 4
    assert all(t["ok"] for t in trace["narrative"]["checks"])
    assert "222万元" in new.pages[4].source_note
    assert "312万元" in new.pages[-1].content.title
    a.pages[5].content.table.rows[0][1] = "另一组"
    n, trace = enrich(a)
    assert any(not t["ok"] for t in trace["narrative"]["checks"])
    assert "222万元" not in (n.pages[4].source_note or "")
    assert "312万元" not in n.pages[-1].content.title


def test_cross_check_duplicate_rows():
    assert not reconcile([["A"], ["A"]], [["A"]])["ok"]
    assert reconcile([["甲"], ["乙"]], [["乙"], ["甲"]])["ok"]
    story = annual("annual_review")
    story.pages[2].content.charts[1].points[-1].value += 1
    new, r = enrich(story)
    assert not r["narrative"]["checks"][0]["ok"]
    assert new.pages[-1].content.subtitle == story.pages[-1].content.subtitle


def test_digest_quality_and_rank():
    assert rank(Counter({("a", "b"): 2, ("b", "c"): 1}))["b"] > 1
    p = {
        "id": "a",
        "role": "trend",
        "ratio": 1.778,
        "title": [6, 12, 80, 10],
        "slots": [["title", 6, 12, 80, 10, 36, 10], ["text", 7, 13, 78, 10, 18, 10]],
        "text_count": 2,
        "large_count": 0,
        "photo_count": 0,
        "sources": [],
    }
    p["exclude"] = quality(p)
    lib = {"patterns": [p], "stats": {}}
    assert not retrieve(lib, "trend")
    p["slots"][1][2] = 40
    p["exclude"] = quality(p)
    assert not p["exclude"]
    assert digest(lib, "trend", budget=20)["text"] == ""
    result = digest(lib, "trend", budget=160)
    assert result["examples"] == 1 and 0 < result["cost"] <= 160


def test_no_automatic_facts_from_plain_outlines():
    s = parse_outline("# 年终\n数据待核实")
    assert enrich(s)[0] == s
