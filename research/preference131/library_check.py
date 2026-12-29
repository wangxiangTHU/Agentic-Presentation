"""Read previously exported samples and score real stored candidate geometries in isolation."""

import json
import sys
import tempfile
from collections import Counter
from pathlib import Path

from agentic_presentation import distill as d
from agentic_presentation.pattern_digest import digest, meter
from agentic_presentation.tools.automatic import AutoResult
from agentic_presentation.tools.planner import Engine


def check(src, trials, target):
    with tempfile.TemporaryDirectory() as tmp:
        dest = Path(tmp)
        stats = d.build(src, dest)
        data = d.load(dest)
        assert stats["cache_hits"] == 0
        second = d.build(src, dest)
        assert second["cache_hits"] == stats["files"] and data == d.load(dest)
        items = {r: d.prompt(data, r) for r in data["stats"]["roles"]}
        snippets = {k: len(s.encode()) for k, s in items.items() if s != "[]"}
        assert snippets and max(snippets.values()) <= 1500
        for f in dest.rglob("*.json"):
            raw = f.read_text("utf8")
            assert not any(
                s in raw for s in ("栖木", "三季度", "识读距离", "工程单", "署名", ".pptx")
            )
        measure = meter()
        if not measure:
            raise RuntimeError("请先在隔离的计量环境缓存 o200k_base 词表")
        tests = {}
        for role in snippets:
            output = digest(data, role, budget=160, exact=True)
            assert (
                output["unit"] == "o200k_base" and output["examples"] and 0 < output["cost"] <= 160
            )
            tests[role] = {
                "full": measure(items[role]),
                "compact": output["cost"],
                "compact_example": output["text"],
                "examples": output["examples"],
            }
        original = d.DEFAULT
        try:
            d.DEFAULT = dest
            d.enable(dest)
            engine = Engine("off", industry="retail")
            assert engine.library
            votes = []
            goals = Counter()
            for file in trials.glob("*/*/selection.json"):
                if not (file.parent / "design-audit.json").is_file():
                    continue
                result = AutoResult.model_validate_json(file.read_bytes())
                for page in result.pages:
                    row = [
                        (t.candidate, None, 1, 4.5, 1, 0)
                        for t in page.trials
                        if t.candidate and not t.rejected and t.score is not None
                    ]
                    goal = page.design_brief["intent"]
                    factors = engine.add(page.layout, goal, row)
                    scores = [x.factors["template_vote"] for x in factors]
                    if any(scores):
                        goals[goal] += 1
                    votes.extend(scores)
            d.enable(dest, False)
            assert not Engine("off").library and any(votes)
        finally:
            d.DEFAULT = original
        record = {
            "sample": "v11 与 v12 导出样例，非客户模板",
            "first": stats,
            "tokenizer": "tiktoken / o200k_base",
            "query_measurements": tests,
            "all_six_full": sum(r["full"] for r in tests.values()),
            "all_six_compact": sum(r["compact"] for r in tests.values()),
            "repeat_cache_hits": second["cache_hits"],
            "per_query_bytes": snippets,
            "query_example": json.loads(items.get("trend", "[]")),
            "test_only": {
                "matched_pages": sum(goals.values()),
                "matches_by_goal": goals,
                "evaluated_candidates": len(votes),
                "positive_votes": sum(x > 0 for x in votes),
                "highest_vote": max(votes),
            },
        }
        target.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf8")
        print(stats, snippets, record["test_only"])


if __name__ == "__main__":
    check(*map(Path, sys.argv[1:]))
