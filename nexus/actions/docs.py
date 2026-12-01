"""PDF ve belge analizi. Belge içeriği güvenilmez veridir: modele işlem kataloğu verilmez."""
from __future__ import annotations

import os
import re
import zipfile
from pathlib import Path

from ..ai.base import AIError
from ..ai.util import analyze_untrusted
from .registry import ActionResult, Param, action

TEXT_EXT = {".txt", ".md", ".csv", ".json", ".log", ".xml", ".html", ".htm", ".py", ".js", ".yml", ".yaml", ".ini", ".rtf"}
MAX_BYTES = 30 * 1024 * 1024


def extract_text(path: Path) -> str:
    ext = path.suffix.lower()
    if path.stat().st_size > MAX_BYTES:
        raise ValueError("dosya 30 MB'tan büyük")
    if ext == ".pdf":
        from pypdf import PdfReader
        r = PdfReader(str(path))
        if r.is_encrypted:
            raise ValueError("PDF şifreli")
        return "\n".join((pg.extract_text() or "") for pg in r.pages[:80])
    if ext == ".docx":
        with zipfile.ZipFile(path) as z:
            xml = z.read("word/document.xml").decode("utf-8", "replace")
        xml = re.sub(r"</w:p>", "\n", xml)
        return re.sub(r"<[^>]+>", "", xml)
    if ext in TEXT_EXT:
        return path.read_text(encoding="utf-8", errors="replace")
    raise ValueError(f"'{ext}' biçimi desteklenmiyor (pdf, docx, txt, md, csv, json...)")


@action("analyze_document", "Belge analizi", "PDF/DOCX/metin belgesini okuyup özetler veya soruyu yanıtlar.",
        [Param("path", "str"), Param("question", "str", False, "Bu belgeyi özetle.")], cloud_sensitive=True,
        describe=lambda p: [f"Belge okunacak: {p['path']}", f"Soru: {p.get('question') or 'Özet'}"])
def analyze_document(ctx, path, question="Bu belgeyi özetle."):
    p = Path(os.path.expandvars(path)).expanduser()
    if not p.is_file():
        return ActionResult(False, f"Dosya bulunamadı: {path}")
    try:
        text = extract_text(p).strip()
    except Exception as e:
        return ActionResult(False, f"Belge okunamadı: {e}")
    if not text:
        return ActionResult(False, "Belgeden metin çıkarılamadı (taranmış görüntü olabilir).")
    if ctx.ai is None or not ctx.ai.enabled:
        return ActionResult(True, f"**{p.name}** — {len(text)} karakter. AI kapalı olduğu için yalnızca başlangıç gösteriliyor:\n\n{text[:1200]}")
    try:
        return ActionResult(True, f"**{p.name}**\n\n" + analyze_untrusted(ctx, text, question))
    except AIError as e:
        return ActionResult(False, str(e))
