<p align="center"><img src="assets/taionis-logo.png" width="100" alt="Taionis 太元"></p>
<h1 align="center">Taionis PDF-Word · PDF 转可编辑 Word</h1>
<p align="center"><b>Convert PDFs to editable Word paragraphs, tables and pictures</b></p>
<p align="center"><a href="README.md">中文</a> · <a href="README.en.md">English</a></p>

![Taionis PDF-Word sample](docs/review.png)

Measure pages, identify body lines, headings, ruled tables and picture regions, then export native DOCX. For simple one-column pages keep the automatic order. Check that captions and repeated headers are in the right place. Use a copy of the plan to repair extraction mistakes against the source.

Read pages[].lines[].text, font, size in points, bold, RGB color, and box [left,top,right,bottom] in page points. Rectangular tables live in tables[].cells. Assign missing rows manually only where visible. The writer emits a flow document with approximate line positions. Ruled table cells are editable, merged cells and complicated columns may need manual work. Math and vector graphics are not reconstructed as equations or curves. Use --pages 1,3,4 for a subset of a PDF. Page numbers start at 1. For scanned pages the default is local macOS Vision with Swift, or Tesseract on PATH with installed language packs. Use --ocr tesseract --lang chi_sim+eng for Chinese with English. Use --ocr none for manual transcription from visible pixels. Correct OCR case, punctuation, signs and line boundaries before accepting results. If you cannot see a scan and no text is available, ask for a readable source.

## Installation

Download the [ZIP](https://github.com/RongpengGong/Taionis-PDF-Word/archive/refs/heads/main.zip), extract it and run the installer in the project directory with Python 3.9+. Use `python3 install.py` on macOS or `py -3 install.py` on Windows. Codex is the default target. Append `claude` or `dsh` for another agent. Existing installations are left untouched. Start a new chat and attach your inputs.


> Use $taionis-pdf-word to convert PDFs to editable Word paragraphs, tables and pictures.

## Reproduce the example

The demo uses synthetic inputs. Run it in the source checkout using your active Python environment, replacing python3 with py -3 on Windows. Use another output directory on repeated runs. Optional LibreOffice previews cover up to 12 pages. The replay is a local browser view. Check data and sharing permissions before distributing any files. Tested on macOS. Windows launch paths are simulated in tests, pending hardware verification.

```bash
python3 -m pip install -r requirements.txt
python3 run.py doctor
python3 run.py build --input examples/source.pdf --out demo --preview
python3 run.py check --input examples/source.pdf --out demo
python3 tests/test_workflow.py
```

[SKILL.md](SKILL.md) · [Format](references/format.md) · [Examples](examples/) · [Taionis](https://github.com/RongpengGong)
