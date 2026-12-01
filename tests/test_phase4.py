import zipfile
from pathlib import Path

from nexus import voice
from nexus.actions import execute
from nexus.actions.docs import extract_text
from nexus.actions.screen import to_jpeg
from nexus.ai.manager import AIManager
from nexus.ui.hotkeys import to_pynput


def test_vad():
    assert not voice.vad_should_stop([0.0] * 20)
    assert voice.vad_should_stop([0.0] * 100)
    assert not voice.vad_should_stop([0.0, 0.05, 0.05, 0.0, 0.0])
    assert voice.vad_should_stop([0.05] * 5 + [0.001] * 8)
    assert voice.vad_should_stop([0.05] * 150)


def test_clean_speech_and_hotkey():
    assert voice.clean_for_speech("**Merhaba** [dosya](nexus-open:x) `kod`") == "Merhaba dosya kod"
    assert to_pynput("Ctrl+Alt+N") == "<ctrl>+<alt>+n"
    assert to_pynput("Ctrl+Shift+Esc") == "<ctrl>+<shift>+<esc>"


def test_docs(ctx, tmp_path):
    p = tmp_path / "a.docx"
    with zipfile.ZipFile(p, "w") as z:
        z.writestr("word/document.xml", "<w:p><w:t>Merhaba dünya</w:t></w:p>")
    assert "Merhaba dünya" in extract_text(p)
    t = tmp_path / "n.txt"
    t.write_text("Sözleşme metni " * 5, encoding="utf-8")
    r = execute("analyze_document", {"path": str(t)}, ctx)          # AI kapalı -> yerel önizleme
    assert r.ok and "AI kapalı" in r.message
    assert not execute("analyze_document", {"path": str(tmp_path / "x.exe")}, ctx).ok
    (tmp_path / "b.bin").write_bytes(b"\0")
    assert not execute("analyze_document", {"path": str(tmp_path / "b.bin")}, ctx).ok


def test_cloud_requires_confirmation(ctx, tmp_path):
    t = tmp_path / "n.txt"
    t.write_text("gizli")
    ctx.settings.set("provider", "gemini")
    ctx.ai = AIManager(ctx.settings)
    asked = []
    ctx.confirm = lambda req: asked.append(req.cloud_notice) or False
    r = execute("analyze_document", {"path": str(t)}, ctx)
    assert not r.ok and asked and "Gemini" in asked[0]
    asked.clear()
    execute("analyze_screen", {}, ctx)
    assert asked and "Gemini" in asked[0]


def test_screenshot_pipeline():
    from PIL import Image
    data = to_jpeg(Image.new("RGB", (4000, 2000), "red"))
    assert Image.open(__import__("io").BytesIO(data)).size[0] <= 1568
