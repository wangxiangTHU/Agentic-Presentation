"""Turn slide and deck reviews into a self-contained, local blind comparison."""

import argparse
import base64
import json
from io import BytesIO
from pathlib import Path

from agentic_presentation.tools.deck_vision import (
    DIVIDER,
    DeckReview,
    prefers_changes,
    read_deck_turn,
)
from agentic_presentation.tools.pages import digest, page_file
from agentic_presentation.tools.rendering import qa
from agentic_presentation.tools.vision import (
    MIN_CONFIDENCE,
    Refinement,
    load_png,
    panels,
    read_turn,
)
from agentic_presentation.tools.workspace import task


def sequence_pair(folder, result, images):
    """Split the actual board, even after the presentation has changed."""
    turn = read_deck_turn(folder, result.comparison_id)
    verdict = result.verdict
    accepted = prefers_changes(verdict, turn.original_side)
    if (
        not verdict
        or not turn.original_side
        or result.original_side != turn.original_side
        or result.reviewed != turn.reviewed
        or result.priorities != turn.priorities
        or result.status != ("proposed" if accepted else "unchanged")
        or result.changes != (turn.staged if accepted else [])
    ):
        raise ValueError("Trace does not match the sequence comparison")
    board = load_png(folder, turn.board)
    w = (board.width - DIVIDER) // 2
    keys = {}
    for side, x in (("A", 0), ("B", w + DIVIDER)):
        buffer = BytesIO()
        board.crop((x, 0, x + w, board.height)).save(buffer, format="PNG")
        key = digest(buffer.getvalue())
        images[key] = base64.b64encode(buffer.getvalue()).decode("ascii")
        keys[side] = key
    return {
        "page": None,
        "round": 1,
        "options": keys,
        "choice": verdict.choice,
        "kept": verdict.choice if accepted else turn.original_side,
        "accepted": accepted,
        "focus": "sequence",
        "note": verdict.observation,
    }


def gallery(folder: Path, traces: list[Path]) -> str:
    """Read the actual compared alternatives. Never embed filenames, plans or hidden source data."""
    pages = {
        json.loads(page_file(folder, pos).read_bytes())["slide_id"]: pos
        for pos in range(1, task(folder).slide_count + 1)
        if page_file(folder, pos).is_file()
    }
    pairs, images, seen = [], {}, set()
    for path in traces:
        raw = json.loads(path.read_bytes())
        data = raw.get("data", raw)
        deck = DeckReview.model_validate(data) if "phase" in data else None
        if deck:
            steps = [(p.position, s) for p in deck.reviewed for s in p.history]
        else:
            steps = [(None, s) for s in Refinement.model_validate(data).history]
        for position, step in steps:
            if step.turn_id in seen:
                continue
            turn = read_turn(folder, step.turn_id)
            if turn.challenger is None:
                continue
            seen.add(step.turn_id)
            options = panels(turn)
            chosen = step.judgment.choice
            accepted = (
                chosen in options
                and chosen != turn.incumbent
                and step.judgment.confidence >= MIN_CONFIDENCE
            )
            kept = chosen if accepted else turn.incumbent
            if (
                step.incumbent != turn.incumbent
                or step.accepted_alternative != accepted
                or options[kept].image != step.retained_image
            ):
                raise ValueError("Trace does not match the displayed alternatives")
            keys = {}
            for side, version in options.items():
                key = version.image
                if key not in images:
                    pixels = qa(folder, f"vision-{key}.png").read_bytes()
                    images[key] = base64.b64encode(pixels).decode("ascii")
                keys[side] = key
            pairs.append(
                {
                    "page": position or pages.get(turn.best.plan.slide_id),
                    "round": len(turn.history),
                    "options": keys,
                    "choice": chosen,
                    "kept": kept,
                    "accepted": accepted,
                    "focus": step.judgment.dimension,
                    "note": step.judgment.observation,
                }
            )
        if deck and deck.comparison_id and deck.comparison_id not in seen:
            pairs.append(sequence_pair(folder, deck, images))
            seen.add(deck.comparison_id)
    if not pairs:
        raise ValueError("Provide a trace with at least one comparison")
    template = Path(__file__).with_suffix(".html").read_text(encoding="utf8")
    data = json.dumps({"pairs": pairs, "images": images}, ensure_ascii=True).replace("<", "\\u003c")
    return template.replace("__REVIEW_DATA__", data)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("traces", nargs="+", type=Path)
    args = parser.parse_args()
    document = gallery(args.workspace, args.traces)
    with args.output.open("x", encoding="utf8") as stream:
        stream.write(document)
    print(args.output.resolve())
