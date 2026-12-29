"""Local dual encoder. A low-weight visual prior, never a copy editor or fact checker."""

import hashlib
import json
import os
from functools import lru_cache
from pathlib import Path

from PIL import Image

REVISION = "6b7c523703ae26e39be4b03774966f8571c7f523"
MODEL = "Xenova/clip-vit-base-patch32"
FILES = {
    "tokenizer.json": "f7f3b7af117d467b58374797691a6438d3e6b9e9cef800dfd5dced7f697a90cd",
    "preprocessor_config.json": "6f638fb9401a6d6296feff533ee7efe657b787c49f954f82f5906b36ef2a1b1f",
    "vision_model_quantized.onnx": "583fd1110a514667812fee7d684952aaf82a99b959760c8d7dca7e0ab9839299",
    "text_model_quantized.onnx": "73baab855d406190da9faa498cfedf65f15cf309f4cc7385b7b032e6d08e5c3a",
}

# Short descriptions of visual tasks. No layout names, brand, color or product IDs.
QUERIES = {
    "opener": "a publication cover with a single striking large headline and an abstract graphic",
    "headline": "a financial highlights presentation with one dominant large number and supporting statistics",
    "peers": "a business report comparing several equally important key figures and short captions",
    "variance": "a financial chart with bars showing both positive and negative differences around zero",
    "growth": "an aligned horizontal bar chart comparing different amounts with labels and values",
    "trend": "a grouped bar chart comparing two time series with a clear legend and numbers",
    "bridge": "a waterfall chart showing contributions to a financial total with signed values",
    "parts": "a chart showing parts of a whole with percentages and a total",
    "duration": "a Gantt chart of parallel project timelines with labeled horizontal intervals",
    "interval": "a scientific interval chart showing ranges with a median marker aligned to a supporting table",
    "rows": "a neatly typeset data table with column headers and aligned rows",
    "sequence": "an ordered sequence of short milestones on a timeline",
    "comparison": "a presentation slide with two balanced contrasting columns of text",
    "argument": "an editorial spread with a bold central takeaway and short supporting explanations",
    "photo": "a magazine layout combining a well framed photograph with a headline and readable text",
    "body": "a clearly structured presentation with parallel headings and explanations",
    "closing": "a closing slide with a clear call to action and focused typography",
    "deck": "a coherent series of designed presentation slides with varied layouts and consistent typography",
    "clean": "a polished presentation layout with a clear visual hierarchy and legible aligned text",
    "clutter": "a disorganized overcrowded layout with overlapping tiny text and chaotic graphics",
    "empty": "a nearly blank document with a little tiny text pushed into one corner",
}


class LocalClip:
    def __init__(self, folder):
        import numpy as np
        import onnxruntime as ort
        from tokenizers import Tokenizer

        self.np = np
        for f, h in FILES.items():
            with (folder / f).open("rb") as stream:
                if hashlib.file_digest(stream, "sha256").hexdigest() != h:
                    raise ValueError("Unexpected model file " + f)
        p = json.loads((folder / "preprocessor_config.json").read_text(encoding="utf8"))
        self.mean = np.array(p["image_mean"], dtype="float32")
        self.std = np.array(p["image_std"], dtype="float32")
        opts = ort.SessionOptions()
        opts.intra_op_num_threads = 4
        opts.inter_op_num_threads = 1

        def session(name):
            return ort.InferenceSession(
                str(folder / (name + "_model_quantized.onnx")),
                sess_options=opts,
                providers=["CPUExecutionProvider"],
            )

        encoder = session("text")
        tok = Tokenizer.from_file(str(folder / "tokenizer.json"))
        tok.no_padding()
        vec = []
        for caption in QUERIES.values():
            ids = tok.encode(caption).ids
            if len(ids) > 77 or ids[0] != 49406 or ids[-1] != 49407:
                raise ValueError("Invalid CLIP tokens")
            v = encoder.run(["text_embeds"], {"input_ids": np.array([ids], dtype="int64")})[0][0]
            vec.append(v / np.linalg.norm(v))
        self.labels = np.stack(vec)
        self.vision = session("vision")
        self.calls = 0

    def encode(self, im):
        np = self.np
        # Preserve both corners, including titles, rather than center-cropping wide slides.
        im = im.convert("RGB").resize((224, 224), Image.Resampling.BICUBIC)
        pixels = (np.asarray(im, dtype="float32") / 255 - self.mean) / self.std
        x = np.ascontiguousarray(pixels.transpose(2, 0, 1)[None])
        v = self.vision.run(["image_embeds"], {"pixel_values": x})[0][0]
        self.calls += 1
        return v / np.linalg.norm(v)

    def measure(self, im, task):
        from .preference import predict

        np = self.np
        embedding = self.encode(im)
        sims = self.labels @ embedding
        if not np.isfinite(sims).all():
            raise ValueError("Non-finite vision embedding")
        q = dict(zip(QUERIES, sims.tolist(), strict=True))
        pos = q.get(task, q["body"])
        ref = (q["clutter"] + q["empty"]) * 0.5
        # Cosine margins, not calibrated human preference probabilities.
        quality = predict(im, embedding, commercial=True)
        affinity = 0.55 * pos + 0.45 * q["clean"] - ref
        # The preference learner is trained on individual content pages. Use CLIP alone on boards.
        learned = (
            0.70 * quality["preference"]
            + 0.18 * quality["layout_quality"]
            + 0.12 * quality["style_quality"]
        )
        weight = 0.0 if task == "deck" else 0.24 if task in {"opener", "closing"} else 0.72
        return {
            **quality,
            "design_value": round(learned, 6),
            "review_margin": round(
                (1 - weight) * affinity + weight * 0.02 * float(np.tanh(learned)), 6
            ),
            "clip_goal": round(pos, 6),
            "clip_clean": round(q["clean"], 6),
            "clip_negative": round(ref, 6),
            "clip_margin": round(0.55 * pos + 0.45 * q["clean"] - ref, 6),
        }


@lru_cache(maxsize=1)
def _load(location):
    return LocalClip(Path(location))


def load(mode="auto"):
    if mode == "off":
        return None
    path = Path(
        os.environ.get("AUTOLAYOUT_CLIP", Path(__file__).resolve().parents[2] / "models" / "clip")
    )
    if not path.is_dir():
        if mode == "required":
            raise ValueError("缺少本地 CLIP 模型，未进行视觉评审")
        return None
    try:
        return _load(str(path.resolve()))
    except Exception as exc:
        raise ValueError("本地图文评审初始化失败，检查模型文件和依赖。" + str(exc)) from exc
