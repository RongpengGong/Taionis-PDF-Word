"""Read text, tables and primitive drawing bounds. OCR is a fallback for scans."""

import re
import tempfile
from pathlib import Path

from ocr import engine, ocr
from PIL import Image, ImageOps
from shared import pdf_page, require


def raster(src, p):
    if src.suffix.lower() == ".pdf":
        return pdf_page(src, p, 2)[0]
    with Image.open(src) as f:
        f = ImageOps.exif_transpose(f).convert("RGBA")
        im = Image.new("RGB", f.size, "white")
        im.paste(f, mask=f.getchannel("A"))
        return im


def color(c, default="152942"):
    if not isinstance(c, (list, tuple)):
        return default
    if len(c) == 1:
        c = list(c) * 3
    if len(c) == 4:
        c = [(1 - x) * (1 - c[3]) for x in c[:3]]
    if len(c) != 3:
        return default
    return "".join(f"{round(255 * min(1, max(0, k))):02X}" for k in c)


def scan(src, n, w, h, a):
    im = raster(src, n)
    ratio = w / im.width
    kind = engine() if a.ocr == "auto" else a.ocr
    with tempfile.TemporaryDirectory() as temp:
        file = Path(temp) / "input.png"
        im.save(file)
        words = ocr(file, im.size, kind, a.lang)
    words = [
        [
            t,
            c,
            [v * ratio for v in b],
            "Arial",
            max(7, min(40, (b[3] - b[1]) * ratio * 1.12)),
            None,
        ]
        for t, c, b, _, _ in words
    ]
    return kind, words


def lines(words):
    rows = []
    for word in sorted(words, key=lambda a: ((a[2][1] + a[2][3]) / 2, a[2][0])):
        x, y, X, Y = word[2]
        center = (y + Y) / 2
        if not rows or abs(center - rows[-1][0]) > max(2, 0.38 * (Y - y)):
            rows.append([center, []])
        rows[-1][1].append(word)
    result = []
    for _, row in rows:
        groups = []
        for word in sorted(row, key=lambda t: t[2][0]):
            if not groups or word[2][0] - groups[-1][-1][2][2] > max(25, word[4] * 2.1):
                groups.append([])
            groups[-1].append(word)
        for group in groups:
            main = max(group, key=lambda t: len(t[0]))
            value = ""
            for part in group:
                if value and not re.search(r"[\u3400-\u9fff]$", value):
                    value += " "
                value += part[0]
            box = [
                fn(t[2][i] for t in group) for i, fn in enumerate([min, min, max, max])
            ]
            result.append(
                dict(
                    text=value,
                    box=[round(v, 2) for v in box],
                    size=round(main[4], 1),
                    font=main[3].split("+")[-1],
                    bold="bold" in main[3].lower(),
                    color=color(main[5]),
                    confidence=round(min(t[1] for t in group), 3),
                )
            )
    return result


def analyze(src, a, mode):
    result = []
    if mode == "image-word":
        require(
            src.suffix.lower()
            in (".png", ".jpg", ".jpeg", ".tif", ".tiff", ".webp", ".bmp"),
            "Use a single raster image",
        )
        im = raster(src, 1)
        w = 595
        h = round(w * im.height / im.width, 2)
        kind, words = scan(src, 1, w, h, a)
        result.append(
            dict(
                page=1,
                width=w,
                height=h,
                method=kind,
                lines=lines(words),
                images=[],
                tables=[],
                rects=[],
            )
        )
    else:
        import pdfplumber

        require(src.suffix.lower() == ".pdf", "Expected PDF")
        with pdfplumber.open(src) as doc:
            ids = (
                list(range(1, len(doc.pages) + 1))
                if a.pages == "all"
                else [int(k) for k in a.pages.split(",")]
            )
            require(
                ids and len(ids) <= 200 and all(1 <= n <= len(doc.pages) for n in ids),
                "Choose up to 200 one-based pages",
            )
            for n in ids:
                p = doc.pages[n - 1]
                kind = "pdf"
                words = []
                tables = []
                images = []
                shapes = []
                if p.chars and a.ocr == "auto":
                    if mode == "pdf-word":
                        for tb in p.find_tables():
                            cells = tb.extract()
                            if len(cells) > 1 and len(cells[0]) > 1:
                                tables.append(
                                    dict(
                                        box=list(tb.bbox),
                                        cells=[[s or "" for s in row] for row in cells],
                                    )
                                )
                    for t in p.extract_words(
                        extra_attrs=["fontname", "size", "non_stroking_color"]
                    ):
                        x, y, X, Y = [t[k] for k in ("x0", "top", "x1", "bottom")]
                        if any(
                            u < (x + X) / 2 < U and v < (y + Y) / 2 < V
                            for u, v, U, V in (b["box"] for b in tables)
                        ):
                            continue
                        words.append(
                            [
                                t["text"],
                                1,
                                [x, y, X, Y],
                                t["fontname"],
                                t["size"],
                                t.get("non_stroking_color"),
                            ]
                        )
                    for im in p.images:
                        if (
                            im["width"] * im["height"] < 0.92 * p.width * p.height
                            and min(im["width"], im["height"]) > 3
                        ):
                            images.append([im["x0"], im["top"], im["x1"], im["bottom"]])
                    for m in (p.rects + p.lines)[:500]:
                        if m.get("fill") or m["height"] < 1 or m["width"] < 1:
                            shapes.append(
                                dict(
                                    box=[m["x0"], m["top"], m["x1"], m["bottom"]],
                                    color=color(
                                        m.get("non_stroking_color")
                                        if m.get("fill")
                                        else m.get("stroking_color"),
                                        "DDE6EE",
                                    ),
                                )
                            )
                else:
                    kind, words = scan(src, n, p.width, p.height, a)
                result.append(
                    dict(
                        page=n,
                        width=p.width,
                        height=p.height,
                        method=kind,
                        lines=lines(words),
                        images=images,
                        tables=tables,
                        rects=shapes,
                    )
                )
                p.close()
    return result
