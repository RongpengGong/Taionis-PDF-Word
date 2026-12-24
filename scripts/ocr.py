import csv
import io
import json
import shutil
import subprocess
import sys

from shared import ROOT, require


def engine():
    return (
        "vision"
        if sys.platform == "darwin" and shutil.which("swift")
        else "tesseract"
        if shutil.which("tesseract")
        else "none"
    )


def ocr(path, size, kind, language):
    w, h = size
    if kind == "vision":
        result = subprocess.run(
            ["swift", str(ROOT / "scripts/vision.swift"), str(path)],
            capture_output=True,
            timeout=150,
        )
        require(not result.returncode, result.stderr.decode(errors="replace")[-500:])
        return [
            [
                item["text"],
                item["confidence"],
                [x * d for x, d in zip(item["rect"], (w, h, w, h))],
                "",
                0,
            ]
            for item in json.loads(result.stdout)
        ]
    if kind == "tesseract":
        result = subprocess.run(
            ["tesseract", str(path), "stdout", "--psm", "6", "-l", language, "tsv"],
            capture_output=True,
            timeout=120,
        )
        require(not result.returncode, result.stderr.decode(errors="replace")[-500:])
        out = []
        for r in csv.DictReader(
            io.StringIO(result.stdout.decode()), delimiter="\t", quoting=csv.QUOTE_NONE
        ):
            if r.get("text", "").strip():
                x, y, width, height = [
                    int(r[k]) for k in ("left", "top", "width", "height")
                ]
                out.append(
                    [
                        r["text"],
                        float(r["conf"]) / 100,
                        [x, y, x + width, y + height],
                        "",
                        0,
                    ]
                )
        return out
    require(kind == "none", "Choose auto, vision, tesseract or none")
    return []
