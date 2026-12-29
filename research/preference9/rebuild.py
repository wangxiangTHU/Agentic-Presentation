"""Rebuild into a separate, non-deployed file. Run as a module from the AutoLayout root."""

import argparse
import hashlib
import json
import runpy
from pathlib import Path

import httpx

REVISION = "d7fccfc98f6dfa74bb01ffb79f80e51a74c72d61"
DIGEST = "332f7d44ce1643559071463c380798e954c4b7de8f0b03e458fc3a0743e69d3d"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--offline",
        action="store_true",
        help="Reuse a previously downloaded corpus and local cache.",
    )
    args = parser.parse_args()
    if not Path("agentic_presentation/vendor/slide-preference.json").is_file():
        parser.error("Run from the root of AutoLayout")
    folder = Path("../v9-data")
    folder.mkdir(exist_ok=True)
    rev = folder / "hfrev.txt"
    if rev.exists() and rev.read_text().strip() != REVISION:
        raise ValueError("Data folder belongs to another version")
    if not rev.exists():
        rev.write_text(REVISION, encoding="ascii")
    table = folder / "train.parquet"
    if not table.exists() and not args.offline:
        r = httpx.get(
            "https://huggingface.co/datasets/ympan/aeslides-reward-bench/resolve/"
            + REVISION
            + "/train.parquet",
            follow_redirects=True,
            timeout=120,
        )
        r.raise_for_status()
        if hashlib.sha256(r.content).hexdigest() != DIGEST:
            raise ValueError("Checksum failed")
        table.write_bytes(r.content)
    if hashlib.sha256(table.read_bytes()).hexdigest() != DIGEST:
        raise ValueError("Unexpected table")
    if not args.offline:
        runpy.run_module("research.preference9.fetch9", run_name="__main__")
    runpy.run_module("research.preference9.learn9", run_name="__main__")
    training = json.loads((folder / "validation.json").read_text(encoding="utf8"))
    released = json.loads(
        Path("agentic_presentation/vendor/slide-preference.json").read_text(encoding="utf8")
    )
    fitted = json.loads((folder / "slide-preference.json").read_text(encoding="utf8"))
    import numpy as np

    if training != released["fit"]:
        raise ValueError("Validation results differ from the released model")
    for key in ("center", "scale", "coef"):
        np.testing.assert_allclose(fitted[key], released[key], rtol=1e-5, atol=1e-7)
    print("Validation matches. Coefficients match within numerical tolerance.")
    print("New weights, not installed:", (folder / "slide-preference.json").resolve())


if __name__ == "__main__":
    main()
