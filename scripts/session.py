"""Standard Taionis inspect, build, review, and verification commands."""

from pathlib import Path

import task
from shared import (
    cli,
    doctor,
    find_app,
    fresh,
    launch,
    live,
    office_preview,
    parse,
    read,
    report,
    require,
    sha,
    write,
)

NATIVE = "word"
ARTIFACT = "document.docx"
SLUG = "taionis-pdf-word"


def verify(folder, source=None):
    audit = read(folder / "check.json")
    require(audit["skill"] == SLUG, "Wrong skill for this export")
    require(ARTIFACT in audit["files"], "Output missing from manifest")
    for name, value in audit["files"].items():
        require(
            Path(name).name == name and sha(folder / name) == value,
            "Changed output: " + name,
        )
    if source:
        require(sha(source) == audit["input_sha256"], "Source changed")
    task.verify(folder / ARTIFACT, read(folder / "plan.json"), audit["metrics"])
    return dict(
        verified=True,
        source_checked=bool(source),
        metrics=audit["metrics"],
        warnings=audit["warnings"],
    )


def main():
    common = dict(input=..., out=..., **task.options)
    a = parse(
        {
            "inspect": common,
            "build": dict(**common, plan=None, preview=False, live=False, app="none"),
            "check": dict(out=..., input=None),
        }
    )
    if a.cmd == "doctor":
        return dict(
            **doctor(),
            native=find_app(NATIVE),
            wps=find_app("wps"),
            preview=find_app("libreoffice"),
            **getattr(task, "extras", lambda: {})(),
        )
    if a.cmd == "check":
        return verify(Path(a.out).resolve(), a.input)
    src = Path(a.input).resolve()
    require(src.is_file(), "Input must be a saved file")
    original = sha(src)
    if getattr(a, "plan", None):
        plan = read(a.plan)
        require(
            plan.get("skill") == SLUG and plan.get("input_sha256") == original,
            "Re-inspect this source. Profile mismatch.",
        )
    else:
        plan = task.inspect(src, a)
        plan.update(skill=SLUG, input_sha256=original)
    folder = fresh(a.out)
    write(folder / "plan.json", plan)
    if a.cmd == "inspect":
        return dict(
            plan=folder / "plan.json",
            summary=plan.get("summary"),
            warnings=plan.get("warnings", []),
        )
    require(a.app in ("none", "wps", NATIVE), f"Choose {NATIVE}, wps or none")
    steps = task.steps(plan)
    require(steps, "Nothing selected for output")
    tick = live(folder, steps, a.live)
    path = folder / ARTIFACT
    notes = list(plan.get("warnings", []))
    task.CLI = a
    result = task.generate(src, plan, path, tick, notes)
    require(original == sha(src), "Source changed during build")
    task.verify(path, plan, result)
    refs = sorted(folder.glob("source-*.png"))
    previews = []
    if a.preview:
        try:
            previews, total = office_preview(path, folder, range(1, 13))
            notes.append(
                f"LibreOffice 预览 {len(previews)} 页，共 {total} 页。请在目标软件核对字体与分页。"
            )
        except Exception as e:
            notes.append("预览未完成 " + str(e))
    pairs = [
        (
            f"第 {i + 1} 页",
            refs[i] if i < len(refs) else None,
            previews[i] if i < len(previews) else None,
        )
        for i in range(max(len(refs), len(previews)))
    ]
    for i, step in enumerate(steps):
        if len(step) == 3:
            step.append(i if len(steps) == len(pairs) else None)
    if not notes:
        notes.append("文件回读已完成，请结合原始材料复核。")
    review = report(folder, task.caption, steps, pairs, notes)
    files = {
        f.name: sha(f)
        for f in folder.iterdir()
        if f.is_file() and f.name not in ("live.html", "state.js")
    }
    write(
        folder / "check.json",
        dict(
            skill=SLUG,
            input_sha256=original,
            files=files,
            metrics=result,
            warnings=notes,
        ),
    )
    tick(len(steps) - 1, "done")
    launch(path, a.app, NATIVE)
    return dict(output=path, review=review, metrics=result, warnings=notes)


if __name__ == "__main__":
    cli(main)
