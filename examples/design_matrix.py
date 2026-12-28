"""Export one reproducible starting brief per industry and purpose."""

import argparse
import csv
from pathlib import Path

from agentic_presentation.tools.direction import (
    Brief,
    LibraryQuery,
    design_library,
    recommend_design,
)

DEFAULTS = {
    "decision": ("leaders", "ranking", "screen"),
    "review": ("leaders", "change", "handout"),
    "defense": ("experts", "uncertainty", "handout"),
    "fundraising": ("leaders", "trend", "stage"),
    "pitch": ("clients", "scenario", "screen"),
    "launch": ("public", "scenario", "stage"),
    "training": ("frontline", "sequence", "screen"),
    "incident": ("experts", "mechanism", "handout"),
    "policy": ("public", "sequence", "handout"),
    "story": ("public", "scenario", "screen"),
}


def write_matrix(out: Path):
    book = design_library(out.parent, LibraryQuery())
    with out.open("w", encoding="utf-8-sig", newline="") as dest:
        rows = csv.writer(dest)
        rows.writerow(
            [
                "行业",
                "需求",
                "示例听众",
                "展示媒介",
                "首选方向",
                "备选一",
                "备选二",
                "关键页构思",
                "行业问题",
                "所需证据",
                "叙事顺序",
                "示例信息关系",
                "备选图形",
                "先核实",
                "资料不足时",
                "用图建议",
                "避免的误读",
                "审美误区",
                "听众关注点",
                "收尾",
                "industry",
                "purpose",
                "audience",
                "relationship",
                "medium",
            ]
        )
        for sector, item in book.industries.items():
            if sector == "general":
                continue
            for job, p in book.purposes.items():
                who, rel, mode = DEFAULTS[job]
                guide = recommend_design(
                    out.parent,
                    Brief(
                        industry=sector, purpose=job, audience=who, relationship=rel, medium=mode
                    ),
                )
                rows.writerow(
                    [
                        item.name,
                        p.name,
                        book.audiences[who].name,
                        {"screen": "屏幕", "stage": "投影", "handout": "讲义"}[mode],
                        *(o.name for o in guide.options),
                        guide.key_page,
                        guide.question,
                        "、".join(guide.evidence),
                        " → ".join(guide.storyline),
                        guide.figure.name,
                        guide.figure.chart,
                        guide.figure.requires,
                        guide.figure.fallback,
                        guide.visual.photo,
                        item.mistake,
                        guide.visual.avoid,
                        book.audiences[who].priority,
                        p.finish,
                        sector,
                        job,
                        who,
                        rel,
                        mode,
                    ]
                )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("out", type=Path)
    write_matrix(parser.parse_args().out)
