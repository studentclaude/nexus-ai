"""AI'sız Türkçe komut ayrıştırıcı. Kural tabanlıdır; internet/AI gerektirmez.

parse_command(metin) -> Intent | None.  Özel niyetler '_' ile başlar (_stop, _resume, _help, _say).
Yalnızca kayıtlı işlemler döndürülür.
"""
from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Optional

from ..actions import registry
from ..actions.apps import resolve_folder
from ..actions.web import DOMAIN
from ..textutil import fold, strip_suffix_apostrophe
from ..timeparse import parse_when


@dataclass
class Intent:
    action: str
    params: dict = field(default_factory=dict)


MATH = re.compile(r"^[\d\s+\-*/().,%^x×÷]+$")
FILE_MARK = r"(?:dosya\w*|belge\w*)"
TRAIL = re.compile(r"\s+(klasor\w*|dosya\w*|ac|acar misin|baslat|calistir|sil|duzenle|ara|bul|goster|icinde|icindeki\w*)$")
ENGINES = {"google": "google", "youtube": "youtube", "bing": "bing", "duckduckgo": "duckduckgo",
           "wikipedia": "wikipedia", "vikipedi": "wikipedia", "maps": "maps", "haritalar": "maps", "harita": "maps"}
EXTS = {"pdf", "docx", "doc", "xlsx", "xls", "pptx", "txt", "png", "jpg", "jpeg", "mp3", "mp4", "zip", "rar", "csv", "py"}


def find_path(s: str) -> Optional[str]:
    """Metindeki tırnaklı veya sürücü harfli yolu bulur."""
    m = re.search(r'"([^"]+)"', s) or re.search(r"'([A-Za-z]:[^']+)'", s)
    if m:
        return m.group(1).strip()
    m = re.search(r"([A-Za-z]:[\\/][^\n]*)", s)
    if m:
        raw = m.group(1).strip()
        while True:
            t = TRAIL.sub("", fold(raw))
            if len(t) == len(raw):
                break
            raw = raw[:len(t)]
        return raw.strip()
    return None


def folder_in(s: str) -> str:
    """Metinden klasör hedefi çıkarır (yol veya takma ad). Bulunamazsa ''."""
    p = find_path(s)
    if p:
        return p
    for w in re.findall(r"[\wçğıöşüÇĞİÖŞÜ']+", s):
        if resolve_folder(strip_suffix_apostrophe(w)):
            return strip_suffix_apostrophe(w)
    return ""


def _say(msg: str) -> Intent:
    return Intent("_say", {"message": msg})


Rule = Callable[[str, str], Optional[Intent]]


def r_control(f, s):
    if re.fullmatch(r"(acil )?(dur|durdur|iptal|iptal et|hepsini durdur|stop|dur dur)", f):
        return Intent("_stop")
    if re.fullmatch(r"(devam|devam et|yeniden etkinlestir|durdurmayi kaldir)", f):
        return Intent("_resume")
    if re.fullmatch(r"(yardim|komutlar|neler yapabilirsin|ne yapabilirsin|ne yapabiliyorsun|nasil kullanilir)", f):
        return Intent("_help")


def r_misc(f, s):
    if re.search(r"\b(duzenlemeyi|duzenleme islemini) geri al|\bgeri al$", f):
        return Intent("undo_organize")
    if re.fullmatch(r"(su an )?(saat kac|saati soyle|tarih ne|bugun gunlerden ne|gunlerden ne|bugun ayin kaci|bugunun tarihi|tarih)", f):
        return Intent("get_time")
    m = re.match(r"^(?:hesapla|hesap\s+(?=[\d(]))\s*:?\s*(.+)$", f) or re.match(r"^(.+?)\s+kac eder$", f)
    if m:
        return Intent("calculate", {"expression": s[m.start(1):m.end(1)]})
    if MATH.match(f) and re.search(r"\d", f) and re.search(r"[+\-*/^x×÷%]", f.strip()[1:]):
        return Intent("calculate", {"expression": s})


def r_status(f, s):
    if re.search(r"(sistem|bilgisayar|pc) (durumu|bilgisi|raporu)|durum raporu", f):
        return Intent("system_status", {"what": "all"})
    m = re.search(r"\b(cpu|islemci|ram|bellek|gpu|ekran karti|disk|depolama)\b", f)
    if m and (re.search(r"kullanim|durum|ne kadar|kac|yuzde|doluluk|bilgi|goster|kontrol|bos|dolu|nasil", f) or f == m.group(1)):
        what = {"cpu": "cpu", "islemci": "cpu", "ram": "ram", "bellek": "ram", "gpu": "gpu",
                "ekran karti": "gpu", "disk": "disk", "depolama": "disk"}[m.group(1)]
        return Intent("system_status", {"what": what})


def r_files(f, s):
    if re.search(r"(tekrar|kopya|ayni|cift)\w*\s+dosya", f) and re.search(r"bul|tespit|tara|ara|goster|var mi", f):
        return Intent("find_duplicates", {"folder": folder_in(s) or "indirilenler"})
    if re.search(r"(kopyalari|tekrarlanan\w*( dosyalari)?|tekrarlari|ayni dosyalari)\s+(sil|temizle)", f):
        return Intent("delete_duplicates", {"folder": ""})
    if re.search(r"\b(duzenle|organize et|toparla)\b", f) and not re.search(r"\bgeri\b", f):
        mode = "date" if re.search(r"tarihe gore|aya gore|tarih", f) else "type"
        return Intent("organize_folder", {"folder": folder_in(s) or "indirilenler", "mode": mode})
    m = re.match(r"^(?:sil\s+)?(.+?)\s*(?:dosyasini |dosyayi |klasorunu |klasoru )?sil$", f) or re.match(r"^sil\s+(.+)$", f)
    if m and not re.search(r"hatirlatic|otomasyon|calisma", f):
        raw = find_path(s) or s[m.start(1):m.end(1)].strip().strip('"')
        return Intent("delete_files", {"paths": [_resolve_path(raw)]})


def _resolve_path(raw: str) -> str:
    p = Path(os.path.expandvars(raw)).expanduser()
    if p.exists() or p.is_absolute():
        return str(p)
    from ..actions.files import default_roots
    for r in default_roots():
        if (r / raw).exists():
            return str(r / raw)
    return raw


def r_reminders(f, s):
    if re.search(r"hatirlatic\w*\s*(goster|listele|neler|ne var)?$", f) and "hatirlat " not in f + " ":
        if not re.search(r"\d", f):
            return Intent("list_reminders")
    m = re.match(r"^hatirlatic\w*\s+(?:iptal|sil)\w*\s*(.+)$", f) or re.match(r"^(.+?)\s+hatirlaticisini\s+(?:iptal|sil)", f)
    if m:
        return Intent("cancel_reminder", {"ref": s[m.start(1):m.end(1)]})
    if "hatirlat" in f:
        w = parse_when(s)
        if not w:
            return _say("Ne zaman hatırlatayım? Örnek: `10 dakika sonra su içmeyi hatırlat` veya `yarın 15:00 toplantıyı hatırlat`.")
        return Intent("set_reminder", {"text": w.remainder or "Hatırlatıcı", "when": w.due.isoformat(timespec="minutes"),
                                       "repeat": w.repeat})


def r_screen(f, s):
    if re.search(r"ekran goruntusu\w*\s*(al|cek|kaydet)|ekrani (kaydet|yakala)", f):
        return Intent("take_screenshot")
    if re.search(r"ekrana bak|ekranda ne var|ekrani (analiz|incele|acikla|oku)|ekrandaki", f):
        return Intent("analyze_screen", {"question": s})
    m = re.match(r"^(.+?)\s+(?:dosyasini |belgesini |pdf'?ini |pdfini )?(ozetle|analiz et|incele)$", f)
    if m and (find_path(s) or re.search(r"\.\w{2,4}\b", m.group(1))):
        raw = find_path(s) or s[m.start(1):m.end(1)].strip()
        return Intent("analyze_document", {"path": _resolve_path(raw), "question": "Bu belgeyi özetle."})


def r_input(f, s):
    m = re.match(r"^(?:sunu |bunu )?yaz\s*[:\s]\s*(.+)$", f)
    if m:
        return Intent("type_text", {"text": s[m.start(1):m.end(1)]})
    m = re.match(r"^(.+?)\s+tusuna\s+bas$", f) or re.match(r"^(ctrl|alt|shift|win)\s*\+\s*\S+\s+bas$", f)
    if m:
        keys = (s[m.start(1):m.end(1)] if m.lastindex else s).replace(" bas", "").strip()
        return Intent("press_keys", {"keys": keys})
    m = re.match(r"^(?:fareyi |imleci )?(\d+)\s*[, ]\s*(\d+)\s*(?:noktasina |konumuna )?(tikla|git)\w*$", f)
    if m:
        return Intent("mouse_click" if m.group(3) == "tikla" else "mouse_move", {"x": int(m.group(1)), "y": int(m.group(2))})
    m = re.match(r"^(.+?)\s+(?:butonuna|dugmesine|ogesine)\s+tikla$", f)
    if m:
        return Intent("click_ui_element", {"name": s[m.start(1):m.end(1)]})
    if re.search(r"ekrandaki (ogeleri|butonlari|kontrolleri)|acik pencere(nin)? (ogeleri|kontrolleri)", f):
        return Intent("list_ui_elements")


def r_browser(f, s):
    for pat, cmd in ((r"yeni sekme", "new_tab"), (r"(sekmeyi|sekme) kapat", "close_tab"), (r"sonraki sekme", "next_tab"),
                     (r"onceki sekme", "prev_tab"), (r"sayfayi yenile|yenile$", "refresh"), (r"geri git", "back"),
                     (r"ileri git", "forward"), (r"asagi kaydir", "scroll_down"), (r"yukari kaydir", "scroll_up")):
        if re.search(pat, f):
            return Intent("browser_control", {"command": cmd})
    m = re.match(r"^(.+?)\s+(?:sayfasini|sitesini|adresini|linkini)\s+(ozetle|oku|incele)$", f)
    if m:
        return Intent("read_page", {"url": s[m.start(1):m.end(1)].strip(), "question": "Bu sayfayı özetle."})


def r_workspace(f, s):
    if re.search(r"calisma (ortam|alan)\w*\s*(goster|listele|neler)?$", f) and not re.search(r"\b(ac|baslat)\b", f):
        return Intent("list_workspaces")
    m = re.match(r"^(.+?)\s+(?:calisma ortamini|calisma alanini|calisma ortami|modunu|modu)\s*(?:ac|baslat)$", f) or \
        re.match(r"^calisma (?:ortamini|alanini)\s+(.+?)\s*(?:ac|baslat)$", f)
    if m:
        return Intent("open_workspace", {"name": s[m.start(1):m.end(1)].strip()})
    if re.search(r"otomasyon\w*\s*(goster|listele)", f) or f in ("otomasyonlar", "otomasyonlarim"):
        return Intent("list_automations")
    m = re.match(r"^(.+?)\s+otomasyon\w*\s*(?:calistir|baslat|ac)$", f) or re.match(r"^otomasyon\w*\s+(.+?)\s*(?:calistir|baslat)$", f)
    if m:
        return Intent("run_automation", {"name": s[m.start(1):m.end(1)].strip()})


def r_search(f, s):
    m = re.match(r"^(google|youtube|bing|duckduckgo|wikipedia|vikipedi|maps|haritalar|harita)\w*\s*(?:['’]?\s*(?:da|de|ta|te)\s+)?(.+?)\s+(?:ara|arat|aramasi yap)$", f)
    if m:
        return Intent("web_search", {"query": s[m.start(2):m.end(2)], "engine": ENGINES[m.group(1)]})
    m = re.match(r"^(?:web|internet|tarayici)\w*\s*(?:da|de)?\s+(.+?)\s+(?:ara|arat)$", f)
    if m:
        return Intent("web_search", {"query": s[m.start(1):m.end(1)]})
    m = re.match(rf"^{FILE_MARK}\s+ara\w*\s*[:\-]?\s*(.+)$", f) or \
        re.match(rf"^(.+?)\s+{FILE_MARK}\s+(?:ara|arat|bul)\w*$", f) or re.match(rf"^(.+?)\s+{FILE_MARK}\s+bul$", f)
    if m:
        return _file_intent(s[m.start(1):m.end(1)].strip())
    m = re.match(r"^(.+?)\s+(?:ara|arat)$", f)
    if m:
        q = s[m.start(1):m.end(1)].strip()
        words = q.split()
        if re.fullmatch(r"\S+\.\w{2,5}", q) or (len(words) > 1 and resolve_folder(strip_suffix_apostrophe(words[0]))):
            return _file_intent(q)
        return Intent("web_search", {"query": q})


def _file_intent(q: str) -> Intent:
    q = re.sub(r"\s+", " ", q).strip().strip('"')
    folder, words = "", q.split()
    if len(words) > 1:
        first = strip_suffix_apostrophe(words[0])
        if resolve_folder(first):
            folder, q = first, " ".join(words[1:])
    ext = ""
    m = re.fullmatch(r"(?:(.*?)\s+)?\.?(\w{2,4})(?:\s+(?:dosya|belge)\w*)?", fold(q))
    if m and m.group(2) in EXTS:
        ext = m.group(2)
        q = (m.group(1) or "").strip()
    return Intent("search_files", {"query": q, "folder": folder, "ext": ext})


def r_open(f, s):
    m = re.match(r"^(?:lutfen\s+)?(.+?)\s+(?:ac|acar misin|baslat|calistir|goster)$", f) or \
        re.match(r"^(?:ac|baslat|calistir)\s+(.+)$", f)
    if not m:
        return None
    raw = s[m.start(1):m.end(1)].strip()
    fr = fold(raw)
    kind = ""
    mk = re.search(r"\s+(klasor\w*|dosya\w*|site\w*|program\w*|uygulama\w*)$", fr)
    if mk:
        kind = mk.group(1)[:3]
        raw = raw[:mk.start()].strip()
    raw = strip_suffix_apostrophe(raw) if not find_path(raw) else (find_path(raw) or raw)
    if kind == "kla":
        return Intent("open_folder", {"path": raw})
    if kind == "dos":
        return Intent("open_file", {"path": _resolve_path(raw)})
    if kind == "sit" or DOMAIN.match(raw):
        return Intent("open_url", {"url": raw})
    if resolve_folder(raw):
        return Intent("open_folder", {"path": raw})
    p = Path(os.path.expandvars(raw)).expanduser()
    if p.is_file():
        return Intent("open_file", {"path": str(p)})
    return Intent("open_app", {"name": raw})


RULES: list[Rule] = [r_control, r_misc, r_status, r_workspace, r_screen, r_input, r_browser, r_reminders,
                     r_files, r_search, r_open]


def parse_command(text: str) -> Optional[Intent]:
    s = text.strip().rstrip(".!? ").strip()
    if not s:
        return None
    f = fold(s)
    for rule in RULES:
        it = rule(f, s)
        if it and (it.action.startswith("_") or registry.get(it.action)):
            return it
    return None
