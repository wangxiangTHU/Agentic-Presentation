"""Compare the unmodified DeepPresenter CLI against a locally generated, trusted demo."""

import argparse
import json
import os
import subprocess
import tempfile
from pathlib import Path
from zipfile import ZipFile

from lxml import etree as xml
from pptx import Presentation


def inspect_file(path):
    deck = Presentation(path)
    with ZipFile(path) as z:
        assert z.testzip() is None
        pages = []
        for index, slide in enumerate(deck.slides, 1):
            root = xml.fromstring(z.read(f"ppt/slides/slide{index}.xml"))

            def count(name, root=root):
                return len(root.findall(f".//{{*}}{name}"))

            pages.append(
                {
                    "shapes": len(slide.shapes),
                    "names": [s.name for s in slide.shapes],
                    "text": [n.text for n in root.findall(".//{*}t")],
                    "tables": count("tbl"),
                    "pictures": count("pic"),
                    "charts": count("chart"),
                    "cells": count("tc"),
                    "rects": len(root.xpath("//*[local-name()='prstGeom'][@prst='rect']")),
                }
            )
        return pages


def run(engine, demo, out):
    canvas = "<style>html,body{width:1280px;height:720px;margin:0}</style>"
    fixtures = {
        "table": '<table style="border-collapse:collapse;width:560px;font:24px Arial"><tr><th>Phase</th><th>Hours</th></tr><tr><td>Pick</td><td>28</td></tr></table>',
        "chart_slot": '<h1>Waiting time</h1><div class="placeholder" id="trend" style="width:720px;height:320px"></div>',
        "svg": '<h1>SVG</h1><svg width="180" height="80" xmlns="http://www.w3.org/2000/svg"><rect x="10" y="10" width="100" height="45" fill="navy"/></svg>',
        "gradient": '<div style="width:400px;height:160px;background:linear-gradient(90deg,red,blue)"></div><p>Caption</p>',
        "flow": '<div style="display:flex">Direct child text</div>',
        "missing": '<p>Local photo</p><img src="absent.png" width="240" height="180">',
        "overflow": '<p style="position:absolute;left:0;top:710px;font-size:40px;margin:0">Clipped</p>',
    }
    pages = sorted((demo / "qa").glob("slide-*.html"))
    assert len(pages) == 3
    results = {"native": inspect_file(demo / "answer.pptx")}
    cases = {}
    for i, page in enumerate(pages, 1):
        original = page.read_text(encoding="utf8")
        cases[f"raw{i}"] = original
        cases[f"sized{i}"] = original.replace("</style>", "</style>" + canvas, 1)
    for key, body in fixtures.items():
        cases[key] = '<!doctype html><meta charset="utf-8">' + canvas + body
    for key, content in cases.items():
        source = out / (key + ".html")
        source.write_text(content, encoding="utf8")
        target = out / (key + ".pptx")
        proc = subprocess.run(
            [
                "node",
                str(engine / "html2pptx_cli.js"),
                "--layout",
                "16:9",
                "--html",
                str(source),
                "--output",
                str(target),
            ],
            timeout=60,
            capture_output=True,
            stdin=subprocess.DEVNULL,
            encoding="utf8",
            errors="replace",
            check=False,
        )
        if proc.returncode:
            error = proc.stderr.replace(str(source), key).split("    at ")[0][:320]
            results[key] = {"error": error}
        else:
            results[key] = inspect_file(target)[0]
        print(key, json.dumps(results[key], ensure_ascii=False), flush=True)
    (out / "results.json").write_text(
        json.dumps(results, ensure_ascii=False, indent=2), encoding="utf8"
    )
    # Assertions describe this pinned revision and these fixtures, including known failures.
    for i, expected in enumerate(results["native"], 1):
        assert '0.0"' in results[f"raw{i}"]["error"]
        sized = results[f"sized{i}"]
        assert sized["text"] == expected["text"]
        assert sized["shapes"] == expected["shapes"]
        assert not set(sized["names"]).intersection(expected["names"])
    assert results["sized2"]["charts"] == results["chart_slot"]["charts"] == 0
    assert results["chart_slot"]["text"] == ["Waiting time"]
    assert results["table"]["tables"] == 1 and results["table"]["cells"] == 4
    assert results["table"]["pictures"] == 0
    assert results["gradient"]["pictures"] == 1 and results["gradient"]["text"] == ["Caption"]
    for key, msg in {
        "flow": "unwrapped text",
        "svg": "className.includes",
        "missing": "Image not found",
        "overflow": "bottom edge",
    }.items():
        assert msg in results[key]["error"]
    return results


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("engine", type=Path)
    cli.add_argument("demo", type=Path)
    cli.add_argument("out", type=Path)
    opt = cli.parse_args()
    opt.out.mkdir(parents=True)
    with tempfile.TemporaryDirectory(dir=opt.out.resolve()) as tmp:
        os.environ["TMPDIR"] = os.environ["TEMP"] = os.environ["TMP"] = tmp
        run(opt.engine.resolve(), opt.demo.resolve(), opt.out.resolve())
