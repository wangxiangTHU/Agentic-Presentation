"""Exercise PPTAgent's review protocol using the Demo's HTML and screenshots as fixtures."""

import json
import shutil
import sys
import tempfile
from pathlib import Path


def check(skill: Path, demo: Path, root: Path):
    sys.path.insert(0, str(skill / "scripts"))
    from pptagent_runtime import core

    task = {"slides": 3, "language": "zh", "aspect_ratio": "16:9"}
    (root / "task.json").write_text(json.dumps(task), encoding="utf-8")
    core.scaffold(root)
    pages = core.slide_files(root)
    assert len(pages) == 3
    state = core.load_state(root)
    for pos, path in enumerate(pages, 1):
        shutil.copyfile(demo / "qa" / f"slide-{pos}.html", path)
        image = root / f"{pos}.png"
        shutil.copyfile(demo / "qa" / f"slide-{pos}.png", image)
        state["renders"]["slides"][str(path.relative_to(root))] = {
            "inputs": core.input_snapshot(root, [path]),
            "images": {image.name: core.sha256(image)},
        }
    core.save_state(root, state)
    for page in pages:
        key = str(page.relative_to(root))
        core.record_slide_review(root, key, "pass", "Protocol fixture only", [], "fixture")
    assert not core.review_gaps(root, pages)
    for path, expected in [
        (pages[1], [pages[1]]),
        (root / "1.png", [pages[0]]),
        (root / "assets" / "unused.css", pages),
    ]:
        original = path.read_bytes() if path.exists() else None
        path.write_bytes((original or b"") + b" ")
        gaps = core.review_gaps(root, pages)
        print(path.name, gaps)
        assert [key.split(":")[0] for key in gaps] == [str(p.relative_to(root)) for p in expected]
        if original is None:
            path.unlink()
        else:
            path.write_bytes(original)
        assert not core.review_gaps(root, pages)

    issue = {"severity": "major", "slide": 1, "description": "Clipped", "suggested_fix": "Reflow"}
    try:
        core.record_slide_review(
            root,
            str(pages[0].relative_to(root)),
            "pass",
            "Protocol fixture only",
            [issue],
            "fixture",
        )
    except ValueError as exc:
        print("major issue rejected", str(exc))
        assert "major" in str(exc)
    else:
        raise AssertionError("Major issue accepted")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        check(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve(), Path(tmp).resolve())
