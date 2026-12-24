import re

from ocr import engine
from shared import require

from pages import analyze, raster

MODE = "pdf-word"
options = dict(pages="all", ocr="auto", lang="eng")
caption = {
    "pdf-word": "PDF 段落与表格复核",
    "pdf-ppt": "PDF 与可编辑幻灯片对照",
    "image-word": "扫描件与可编辑文字对照",
}[MODE]


def extras():
    return dict(ocr=engine())


def inspect(src, a):
    pages = analyze(src, a, MODE)
    flags = [p["page"] for p in pages if p["method"] != "pdf"]
    notes = ["文字按行提取。请核对阅读顺序、换行、公式和复杂图形。"]
    if flags:
        notes.append("需逐行复核的扫描页 " + str(flags))
    if any(not p["lines"] and not p["tables"] for p in pages):
        notes.append("存在未识别文字的页面，请补录或明确排除。")
    return dict(
        pages=pages,
        summary=dict(pages=len(pages), lines=sum(len(p["lines"]) for p in pages)),
        warnings=notes,
    )


def steps(plan):
    return [
        [
            "原生文字" if p["method"] == "pdf" else "人工核对",
            f"第 {p['page']} 页",
            f"{len(p['lines'])} 行文字，{len(p['tables'])} 张表，{len(p['images'])} 个图像区域。",
            i if i < 12 else None,
        ]
        for i, p in enumerate(plan["pages"])
    ]


def fontname(f):
    if re.search("Times|Serif", f, re.I):
        return "Times New Roman"
    if re.search("Courier|Mono", f, re.I):
        return "Courier New"
    return "Arial"


def word_page(doc, p, im, index, ratio):
    from io import BytesIO

    from docx.enum.section import WD_SECTION
    from docx.oxml.ns import qn
    from docx.shared import Pt, RGBColor

    w, h = p["width"], p["height"]
    sec = doc.add_section(WD_SECTION.NEW_PAGE) if index else doc.sections[0]
    sec.page_width = Pt(max(170, min(1550, w)))
    sec.page_height = Pt(max(240, min(1550, h + 25)))
    block = (
        [(line["box"], "line", line) for line in p["lines"]]
        + [(t["box"], "table", t) for t in p["tables"]]
        + [(r, "image", r) for r in p["images"]]
    )
    block.sort(key=lambda t: (t[0][1], t[0][0]))
    left = max(4, min([x[0][0] for x in block] + [48]))
    sec.left_margin = Pt(left)
    sec.right_margin = sec.bottom_margin = Pt(5)
    sec.top_margin = Pt(max(4, min(54, block[0][0][1])))
    last = sec.top_margin.pt
    for (x, y, X, Y), kind, t in block:
        if kind == "table":
            cells = t["cells"]
            from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_TABLE_ALIGNMENT

            if doc.paragraphs:
                doc.paragraphs[-1].paragraph_format.space_after = Pt(
                    max(4, min(80, y - last))
                )
            tab = doc.add_table(rows=len(cells), cols=len(cells[0]))
            tab.style = "Table Grid"
            tab.alignment = WD_TABLE_ALIGNMENT.LEFT
            tab.autofit = False
            for col in tab.columns:
                col.width = Pt((X - x) / len(cells[0]))
            for row in tab.rows:
                row.height = Pt(max(15, (Y - y) / len(cells)))
            for i, row in enumerate(cells):
                for j, s in enumerate(row):
                    c = tab.cell(i, j)
                    c.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
                    c.width = Pt((X - x) / len(row))
                    c.text = str(s)
                    for run in c.paragraphs[0].runs:
                        run.bold = i == 0
                        run.font.size = Pt(11)
                        run.font.name = "Arial"
        else:
            q = doc.add_paragraph()
            pf = q.paragraph_format
            pf.space_after = Pt(0)
            pf.space_before = Pt(max(0, min(110, y - last)))
            pf.left_indent = Pt(max(0, x - left))
            if kind == "line":
                size = t["size"]
                run = q.add_run(t["text"])
                run.font.size = Pt(size)
                run.font.name = fontname(t["font"])
                run.bold = t["bold"]
                run.font.color.rgb = RGBColor.from_string(
                    t["color"] if t["color"] != "FFFFFF" else "172C43"
                )
                run._element.rPr.rFonts.set(qn("w:eastAsia"), "Microsoft YaHei")
                if size > 15 and t["bold"]:
                    q.style = "Heading 1"
                pf.line_spacing = Pt(max(size * 1.15, Y - y))
            else:
                stream = BytesIO()
                im.crop(tuple(round(a * ratio) for a in t)).save(stream, "PNG")
                q.add_run().add_picture(stream, width=Pt(X - x))
        last = max(last, Y)


def generate(src, plan, path, tick, notes):
    ppt = MODE == "pdf-ppt"
    pages = plan["pages"]
    if ppt:
        from slides import deck, page, picture, rect, text

        w, h = pages[0]["width"], pages[0]["height"]
        factor = min(1, 4032 / max(w, h))
        doc = deck(w * factor, h * factor)
    else:
        from docx import Document

        doc = Document()
    for i, p in enumerate(pages):
        tick(i)
        require(
            p["lines"] or p["tables"],
            f"Page {p['page']} has no editable text. Add transcribed lines in the plan or exclude the page.",
        )
        im = raster(src, p["page"])
        ratio = im.width / p["width"]
        if i < 12:
            prev = im.copy()
            prev.thumbnail((1150, 1150))
            prev.save(path.parent / f"source-{i + 1:03d}.png")
        if not ppt:
            word_page(doc, p, im, i, ratio)
            continue
        slide = page(doc)
        scale = min(w / p["width"], h / p["height"]) * factor
        for r in p["rects"]:
            x, y, X, Y = [a * scale for a in r["box"]]
            rect(slide, x, y, X - x, Y - y, r["color"], "PDF rule")
        for r in p["images"]:
            region = im.crop(tuple(round(a * ratio) for a in r))
            x, y, X, Y = [a * scale for a in r]
            picture(slide, region, x, y, X - x, Y - y, "Source image")
        for j, t in enumerate(p["lines"]):
            x, y, X, Y = [a * scale for a in t["box"]]
            size = t["size"] * scale
            text(
                slide,
                x,
                max(0, y - size * 0.13),
                max(2, min(w * factor - x, (X - x) * 1.12)),
                max(Y - y, size * 1.25),
                t["text"],
                size,
                t["color"],
                t["bold"],
                f"Line {j + 1}",
                font=fontname(t["font"]),
                shrink=False,
            )
    doc.save(path)
    return dict(
        pages=len(pages),
        lines=sum(len(p["lines"]) for p in pages),
        tables=sum(len(p["tables"]) for p in pages),
    )


def verify(path, plan, metrics):
    expected = [
        line["text"] for p in plan["pages"] for line in p["lines"] if line["text"]
    ]
    if MODE == "pdf-ppt":
        from pptx import Presentation

        d = Presentation(path)
        got = [
            s.text
            for slide in d.slides
            for s in slide.shapes
            if s.has_text_frame and s.text
        ]
        require(len(d.slides) == metrics["pages"], "Slide count mismatch")
    else:
        from docx import Document

        d = Document(path)
        got = [p.text for p in d.paragraphs if p.text]
        require(
            [[c.text for r in t.rows for c in r.cells] for t in d.tables]
            == [
                [str(s) for row in t["cells"] for s in row]
                for p in plan["pages"]
                for t in p["tables"]
            ],
            "Table mismatch",
        )
    require(
        got == expected if MODE == "pdf-ppt" else sorted(got) == sorted(expected),
        "Text mismatch",
    )
