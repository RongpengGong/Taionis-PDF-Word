"""Small local CLI, file and preview primitives shared by Taionis skills."""

import argparse
import base64
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NAME = "Taionis PDF-Word"


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def write(path, data):
    with Path(path).open("x", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2, allow_nan=False)


def fresh(path):
    d = Path(path).resolve()
    d.mkdir(parents=True, exist_ok=False)
    return d


def sha(p):
    digest = hashlib.sha256()
    with Path(p).open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def require(test, reason):
    if not test:
        raise ValueError(reason)


def uri(path):
    path = Path(path)
    return (
        "data:image/"
        + path.suffix[1:].replace("jpg", "jpeg")
        + ";base64,"
        + base64.b64encode(path.read_bytes()).decode()
    )


def doctor():
    return dict(
        skill=NAME,
        platform=sys.platform,
        python=sys.version.split()[0],
        version="1.0.0",
    )


_running = None


def cli(fn):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    try:
        result = fn()
        print(
            json.dumps(
                {"ok": True, **result}, ensure_ascii=False, default=str, allow_nan=False
            )
        )
    except Exception as e:
        if _running:
            try:
                _running(0, "error")
            except OSError:
                pass
        print(
            json.dumps(
                {"ok": False, "error": str(e), "type": type(e).__name__},
                ensure_ascii=False,
            )
        )
        sys.exit(1)


def parse(spec):
    parser = argparse.ArgumentParser(prog=NAME)
    subs = parser.add_subparsers(dest="cmd", required=True)
    for name, args in {"doctor": {}, **spec}.items():
        p = subs.add_parser(name)
        for k, v in args.items():
            opt = (
                {"required": True}
                if v is ...
                else {"action": "store_true"}
                if v is False
                else {"default": v, "type": type(v)}
                if v is not None
                else {}
            )
            p.add_argument("--" + k.replace("_", "-"), **opt)
    return parser.parse_args()


def find_app(app):
    if app == "libreoffice":
        paths = [
            "/Applications/LibreOffice.app/Contents/MacOS/soffice",
            shutil.which("soffice"),
        ]
        for var in ("ProgramFiles", "ProgramFiles(x86)"):
            if os.environ.get(var):
                paths.append(
                    str(Path(os.environ[var]) / "LibreOffice/program/soffice.exe")
                )
        return next((p for p in paths if p and Path(p).is_file()), None)
    names = {
        "word": ["Microsoft Word"],
        "excel": ["Microsoft Excel"],
        "powerpoint": ["Microsoft PowerPoint"],
        "wps": ["wpsoffice", "WPS Office", "WPS"],
    }
    if sys.platform == "darwin":
        for folder in [Path("/Applications"), Path.home() / "Applications"]:
            for name in names[app]:
                p = folder / (name + ".app")
                if p.exists():
                    return str(p)
    if os.name == "nt":
        import winreg

        exe = {
            "word": "WINWORD.EXE",
            "excel": "EXCEL.EXE",
            "powerpoint": "POWERPNT.EXE",
            "wps": "wps.exe",
            "et": "et.exe",
            "wpp": "wpp.exe",
        }[app]
        for reg in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
            for flag in (winreg.KEY_WOW64_64KEY, winreg.KEY_WOW64_32KEY):
                try:
                    with winreg.OpenKey(
                        reg,
                        r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths"
                        + chr(92)
                        + exe,
                        0,
                        winreg.KEY_READ | flag,
                    ) as key:
                        p = winreg.QueryValueEx(key, "")[0].strip('"')
                        if Path(p).is_file():
                            return p
                except OSError:
                    pass
        for var in ("LOCALAPPDATA", "ProgramFiles", "ProgramFiles(x86)"):
            if not os.environ.get(var):
                continue
            for sub in (
                "Microsoft Office/root/Office*",
                "Microsoft Office/Office*",
                "Kingsoft/WPS Office/*/office6",
                "Kingsoft/WPS Office/office6",
            ):
                paths = sorted(Path(os.environ[var]).glob(sub + "/" + exe))
                if paths:
                    return str(paths[-1])
        return shutil.which(exe)


def launch(path, app, native):
    require(app in ("none", "wps", native), "Choose " + native + ", wps or none")
    if app == "none":
        return
    prog = None
    if os.name == "nt" and app == "wps":
        prog = find_app({"word": "wps", "excel": "et", "powerpoint": "wpp"}[native])
    prog = prog or find_app(app)
    require(prog, "Output saved. Requested desktop app unavailable.")
    args = (
        ["open", "-a", prog, str(path)]
        if sys.platform == "darwin"
        else [prog, str(path)]
    )
    subprocess.Popen(
        args,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def pdf_page(path, index=1, scale=2):
    import pypdfium2 as pdf

    doc = pdf.PdfDocument(path)
    try:
        require(1 <= index <= len(doc), "Page out of range")
        page = doc[index - 1]
        w, h = page.get_size()
        require(w * h * scale * scale <= 45000000, "Page too large")
        bitmap = page.render(scale=scale)
        image = bitmap.to_pil().convert("RGB").copy()
        bitmap.close()
        page.close()
        return image, len(doc)
    finally:
        doc.close()


def office_preview(path, folder, indices):
    lo = find_app("libreoffice")
    require(lo, "LibreOffice unavailable")
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)
        local = base / ("input" + Path(path).suffix)
        shutil.copyfile(path, local)
        cp = subprocess.run(
            [
                lo,
                "-env:UserInstallation=" + (base / "profile").as_uri(),
                "--headless",
                "--norestore",
                "--convert-to",
                "pdf",
                "--outdir",
                tmp,
                str(local),
            ],
            capture_output=True,
            timeout=180,
        )
        pdf = local.with_suffix(".pdf")
        require(cp.returncode == 0 and pdf.exists(), "LibreOffice conversion failed")
        shutil.copyfile(pdf, folder / "preview.pdf")
        import pypdfium2 as pdfium

        check = pdfium.PdfDocument(pdf)
        total = len(check)
        check.close()
        result = []
        for i in indices:
            if i > total:
                break
            image, total = pdf_page(pdf, i, 1.3)
            out = folder / f"page-{i}.png"
            image.thumbnail((1400, 1100))
            image.save(out)
            result.append(out)
        return result, total


def report(folder, subtitle, steps, pairs, notes):
    payload = dict(
        name=NAME,
        subtitle=subtitle,
        steps=steps,
        notes=notes,
        pairs=[
            [title, uri(left) if left else None, uri(right) if right else None]
            for title, left, right in pairs
        ],
    )
    src = (
        (ROOT / "assets/review.html")
        .read_text(encoding="utf-8")
        .replace("LOGO_URI", uri(ROOT / "assets/taionis-logo.png"))
        .replace(
            "PAYLOAD_JSON",
            json.dumps(payload, ensure_ascii=False, default=str).replace(
                "<", r"\u003c"
            ),
        )
    )
    with (folder / "review.html").open("x", encoding="utf-8") as f:
        f.write(src)
    return folder / "review.html"


def live(folder, steps, enabled):
    if not enabled:
        return lambda *_: None
    report(folder, "正在处理 · 本地实时进度", steps, [], [])
    out = folder / "live.html"
    (folder / "review.html").rename(out)

    def tick(n, status="working"):
        tmp = folder / "state.tmp"
        tmp.write_text(
            "window.advance(" + str(n) + "," + json.dumps(status) + ")",
            encoding="utf-8",
        )
        tmp.replace(folder / "state.js")
        if status == "working":
            time.sleep(0.32)

    global _running
    _running = tick
    tick(0)
    webbrowser.open(out.as_uri())
    return tick
