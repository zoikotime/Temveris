"""Task 2.6 (handoff X12): nothing reads the clipboard.

The desktop agent has no Electron clipboard module and grants web content only
sanitized clipboard *writes*. The web app writes (copy buttons) but never reads;
the one-time-code field reads the text a person pastes into it, digits only.
"""
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[2]
READS = re.compile(r"clipboard\.read|readText\s*\(|clipboard-read")


def _src(folder, exts):
    base = ROOT / folder
    return [p for p in base.rglob("*") if p.suffix in exts
            and "node_modules" not in p.parts and "__tests__" not in p.parts]


def test_the_desktop_agent_has_no_clipboard_access():
    for name in ("main.js", "preload.js"):
        text = (ROOT / "desktop-tracker" / name).read_text(encoding="utf-8")
        assert not re.search(r"\bclipboard\b(?!-sanitized-write)", text), name
        assert not READS.search(text), name


def test_the_web_app_never_reads_the_clipboard():
    files = _src("frontend/src", {".js", ".jsx"})
    assert files
    assert not [str(p) for p in files if READS.search(p.read_text(encoding="utf-8"))]
    pasted = {p.name for p in files if "clipboardData" in p.read_text(encoding="utf-8")}
    assert pasted == {"OtpInput.jsx"}, pasted
