"""Drive the shared, evidence-checked deck/slide protocol using offline image-text inference."""

import hashlib
import math
from pathlib import Path
from statistics import mean

from PIL import Image

from .deck_vision import DIVIDER, DeckReply, ReviewDeck, review_deck
from .local_clip import MODEL, REVISION
from .planner import consistency
from .vision import targets


def vote(a, b):
    # A conservative dead band. Confidence encodes a decision threshold, not a probability.
    gap = abs(a - b)
    return {
        "choice": "tie" if gap <= 0.001 else "A" if a > b else "B",
        "confidence": round(min(0.99, 0.5 + gap * 100), 5),
        "observation": f"综合视觉分值，左 {a:.5f}，右 {b:.5f}。",
    }


def short_list(result, readings, limit):
    options = []
    use_library = any(
        "library_art" in t.diagnostics or "library_layout" in t.diagnostics
        for page in result.pages
        for t in page.trials
    )
    for pos, page in enumerate(result.pages, 1):
        if (
            page.manual
            or not page.design_brief
            or not page.plan.canvas
            or any(f.locked for f in page.plan.canvas.layers)
        ):
            continue
        old = next(t for t in page.trials if t.variant == page.selected)
        for t in page.trials:
            if (
                t is old
                or not t.rendered
                or t.rejected
                or not t.candidate
                or t.score is None
                or not t.candidate.canvas
                or not set(targets(page.plan)).intersection(targets(t.candidate))
                or any(x["status"] in {"warn", "block"} for x in t.checks.values())
                or t.score < old.score - 6
                or (
                    t.diagnostics.get("briefing_grid", 0) > old.diagnostics.get("briefing_grid", 0)
                    and old.diagnostics.get("case_vote", 0) > t.diagnostics.get("case_vote", 0)
                )
                # A generic picture vote cannot erase a verified numeric encoding
                # or the meeting's reading order. Compare like-for-like candidates.
                or t.diagnostics.get("quantitative_encoding", 0)
                < old.diagnostics.get("quantitative_encoding", 0)
                or t.diagnostics.get("briefing_structure", 0)
                < old.diagnostics.get("briefing_structure", 0) - 3
                or t.diagnostics.get("redundant_keys", 0)
                < old.diagnostics.get("redundant_keys", 0) - 2
                or t.diagnostics["support"] < old.diagnostics["support"] - 0.2
                or t.diagnostics.get("type_floor", 0) < old.diagnostics.get("type_floor", 0)
                or any(
                    getattr(page.plan, k) != getattr(t.candidate, k)
                    for k in ("title", "slide_id", "evidence", "source_claim_ids")
                )
            ):
                continue
            if page.design_brief["intent"] not in ("opener", "closing"):
                peers = [
                    q
                    for q in result.pages[max(0, pos - 2) : pos + 1]
                    if q is not page and q.design_brief["intent"] not in ("opener", "closing")
                ]
                anchors = [
                    next(u.diagnostics for u in q.trials if u.variant == q.selected) for q in peers
                ]
                if any(
                    q.selected == t.variant
                    and q.design_brief["intent"] != page.design_brief["intent"]
                    and t.diagnostics.get("quantitative_encoding")
                    and a.get("quantitative_encoding")
                    for q, a in zip(peers, anchors, strict=True)
                ):
                    continue
                # A single-page visual preference must not undo the sequence
                # optimizer's protection against adjacent large repeated panels.
                if any(
                    q.design_brief["intent"] != page.design_brief["intent"]
                    and a.get("large_field", 0) > 0.18
                    and abs(a["large_field"] - t.diagnostics.get("large_field", 0)) < 0.012
                    and abs(a["large_field"] - old.diagnostics.get("large_field", 0)) >= 0.012
                    for q, a in zip(peers, anchors, strict=True)
                ):
                    continue
                if (
                    sum(
                        consistency(a, t.diagnostics) - consistency(a, old.diagnostics)
                        for a in anchors
                    )
                    > 2
                ):
                    continue
            if page.design_brief["intent"] in ("opener", "closing") and len(result.pages) > 1:
                book = result.pages[-1] if pos == 1 else result.pages[0]
                opposite = next(u.diagnostics for u in book.trials if u.variant == book.selected)

                def mismatch(v, other=opposite):
                    return abs(v["brightness"] - other["brightness"]) + 2 * abs(
                        v["color_area"] - other["color_area"]
                    )

                if mismatch(t.diagnostics) > mismatch(old.diagnostics) + 0.12:
                    continue
            if use_library:
                from ..library import compatible

                if not compatible(old.diagnostics, t.diagnostics):
                    continue
            gain = t.diagnostics["review_margin"] - readings[pos - 1]["review_margin"]
            options.append((gain + 0.0004 * (t.score - old.score), pos, t))
    pool = {}
    for _, pos, t in sorted(options, key=lambda r: -r[0]):
        pool.setdefault(pos, t)
        if len(pool) >= limit:
            break
    return pool


def compare_sheets(board, model, pages, shape):
    half = (board.width - DIVIDER) // 2
    pair = [board.crop((x, 0, x + half, board.height)) for x in (0, half + DIVIDER)]
    overview = [model.measure(img, "deck")["review_margin"] for img in pair]
    # Same cell coordinates as deck_vision.overview, with no page numbers or side labels.
    cols = math.ceil(math.sqrt(len(pages)))
    w = min(560, 1332 // cols - 12)
    h = round(w * shape[1] / shape[0])
    changed = {}
    for i, p in enumerate(pages):
        x, y = (i % cols) * (w + 12) + 12, (i // cols) * (h + 30) + 25
        tiles = [img.crop((x, y, x + w, y + h)) for img in pair]
        if tiles[0].tobytes() != tiles[1].tobytes():
            changed[i + 1] = [
                model.measure(img, p.design_brief["intent"])["review_margin"] for img in tiles
            ]
    score = (
        [0.3 * overview[j] + 0.7 * mean(row[j] for row in changed.values()) for j in range(2)]
        if changed
        else [0.0, 0.0]
    )
    decision = vote(*score)
    # Small thumbnails in the whole-deck pass can hide a clear, unanimous improvement.
    weight = 0.3
    if changed and all(
        any(
            "library_art" in t.diagnostics or "library_layout" in t.diagnostics
            for t in pages[i - 1].trials
        )
        for i in changed
    ):
        diffs = [a - b for a, b in changed.values()]
        if (min(diffs) > 0.002 or max(diffs) < -0.002) and abs(overview[0] - overview[1]) < 0.01:
            # An overview of mostly unchanged pages has little discriminatory power.
            # Preserve its veto on large conflicts and retain the same confidence floor.
            weight = 0.30 * math.sqrt(len(changed) / len(pages))
            score = [
                weight * overview[j] + (1 - weight) * mean(v[j] for v in changed.values())
                for j in range(2)
            ]
            decision = vote(*score)
    return decision, {
        "overview": overview,
        "changed": changed,
        "score": score,
        "overview_weight": weight,
    }


def run(folder, result, evidence_ids, model):
    """Only unblinded after both page and sequence votes. No page is saved here."""
    pages = result.pages
    log = {
        "model": MODEL,
        "head": "AeSlides 841 pairs / v1",
        "revision": REVISION,
        "backend": "onnxruntime-cpu",
        "turns": [],
        "initial": [],
        "adopted": [],
        "initial_selection": [p.selected for p in pages],
    }
    for pos, p in enumerate(pages, 1):
        with Image.open(folder / "qa" / f"slide-{pos}.png") as pic:
            shape = pic.size
            log["initial"].append(model.measure(pic, p.design_brief["intent"]))
    request = ReviewDeck(
        workspace_id=folder.name,
        evidence_ids=evidence_ids,
        goal="对照同页替代方案，优先保留证据清楚、层级可读、全稿连贯的构图。",
    )
    turn = review_deck(folder, request)
    pool = {}
    while turn.status == "needs_review":
        if len(log["turns"]) >= 2 + 2 * request.max_pages:
            raise ValueError("视觉评审轮次异常")
        path = Path(turn.images[0])
        with Image.open(path) as image:
            board = image.convert("RGB")
        pos = turn.position
        trace = {
            "phase": turn.phase,
            "position": pos,
            "board_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        }
        alternative = None
        if turn.phase == "overview":
            trace["overview"] = model.measure(board, "deck")
            pool = short_list(result, log["initial"], request.max_pages)
            log["alternatives"] = {i: t.variant for i, t in pool.items()}
            j = {
                "observation": f"整稿综合视觉分值 {trace['overview']['review_margin']:.5f}。优先复测候选分歧较大的页面。",
                "targets": [
                    {"position": i, "goal": pages[i - 1].design_brief["goal"]} for i in pool
                ],
            }
        elif turn.phase == "slide":
            page = pages[pos - 1]
            candidate = pool[pos].candidate
            common = targets(candidate)
            target = next(k for k in targets(page.plan) if k in common)
            w, h = shape
            if board.width not in (w, 2 * w + 12):
                raise ValueError("视觉评审画幅不一致")
            trace["margins"] = [
                model.measure(board.crop((x, 0, x + w, h)), page.design_brief["intent"])[
                    "review_margin"
                ]
                for x in range(0, board.width, w + 12)
            ]
            if board.width == w:
                # Single panel, acknowledge the evidence. This is not a preference vote.
                alternative = candidate
                j = {
                    "choice": "A",
                    "confidence": 1.0,
                    "observation": f"已读取当前画面，综合视觉分值 {trace['margins'][0]:.5f}，请求并排对照。",
                }
            else:
                j = vote(*trace["margins"])
            j.update(target=target, dimension="hierarchy")
        elif turn.phase == "comparison":
            j, trace["comparison"] = compare_sheets(board, model, pages, shape)
        else:
            raise ValueError("评审协议异常")
        trace["judgment"] = j
        log["turns"].append(trace)
        reply = DeckReply(turn_id=turn.turn_id, judgment=j)
        request = request.model_copy(update={"reply": reply})
        turn = review_deck(folder, request, alternative=alternative)
    log.update(
        status=turn.status,
        reviewed=[r.model_dump(mode="json") for r in turn.reviewed],
        original_side=turn.original_side,
    )
    for ch in turn.changes:
        p = pages[ch.position - 1]
        replacement = pool[ch.position]
        if ch.plan != replacement.candidate:
            raise ValueError("复评版本与渲染候选不一致")
        p.plan = ch.plan
        p.selected = replacement.variant
        replacement.reasons.append("单页与整稿图文复评均通过")
        log["adopted"].append(ch.position)
    return log
