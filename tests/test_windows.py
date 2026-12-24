"""Simulate a Windows install layout without starting a GUI or modifying the registry."""

import sys
import tempfile
import types
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import shared


def missing(*args):
    raise OSError()


reg = types.SimpleNamespace(
    HKEY_CURRENT_USER=1,
    HKEY_LOCAL_MACHINE=2,
    KEY_WOW64_64KEY=64,
    KEY_WOW64_32KEY=32,
    KEY_READ=1,
    OpenKey=missing,
)
with tempfile.TemporaryDirectory() as t:
    folder = Path(t)
    for app, exe, native in [
        ("word", "Microsoft Office/root/Office16/WINWORD.EXE", "word"),
        ("wps", "Kingsoft/WPS Office/12/office6/wps.exe", "word"),
        ("wps", "Kingsoft/WPS Office/12/office6/et.exe", "excel"),
        ("wps", "Kingsoft/WPS Office/12/office6/wpp.exe", "powerpoint"),
        ("excel", "Microsoft Office/root/Office16/EXCEL.EXE", "excel"),
        ("powerpoint", "Microsoft Office/root/Office16/POWERPNT.EXE", "powerpoint"),
    ]:
        fn = folder / exe
        fn.parent.mkdir(parents=True, exist_ok=True)
        fn.touch()
        userfile = folder / "中文 Example 1"
        fake = types.SimpleNamespace(name="nt", environ={"LOCALAPPDATA": str(folder)})
        from contextlib import ExitStack

        with ExitStack() as stack:
            stack.enter_context(patch.object(shared, "os", fake))
            stack.enter_context(patch.object(shared.sys, "platform", "win32"))
            stack.enter_context(patch.dict(sys.modules, {"winreg": reg}))
            start = stack.enter_context(patch.object(shared.subprocess, "Popen"))
            shared.launch(userfile, app, native)
            assert start.call_args.args[0] == [str(fn), str(userfile)]
print("Windows path and command simulation passed")
