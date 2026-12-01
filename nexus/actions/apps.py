"""Program, klasör ve dosya açma. Yalnızca izinli hedefler: bilinen uygulamalar, Başlat Menüsü
kısayolları, kullanıcı tanımlı uygulamalar ve PATH'teki zararsız programlar. Kabuk/betik ana
bilgisayarları (cmd, powershell, wscript...) engellidir."""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Optional

from ..textutil import fold, stem_candidates
from .registry import ActionResult, Param, action

IS_WIN = sys.platform == "win32"

APP_ALIASES = {
    "hesap makinesi": "calc.exe", "hesaplayici": "calc.exe", "not defteri": "notepad.exe",
    "notepad": "notepad.exe", "paint": "mspaint.exe", "gorev yoneticisi": "taskmgr.exe",
    "denetim masasi": "control.exe", "dosya gezgini": "explorer.exe", "gezgin": "explorer.exe",
    "ayarlar": "ms-settings:", "ekran alinti": "snippingtool.exe", "chrome": "chrome.exe",
    "google chrome": "chrome.exe", "edge": "msedge.exe", "microsoft edge": "msedge.exe",
    "firefox": "firefox.exe", "word": "winword.exe", "excel": "excel.exe", "powerpoint": "powerpnt.exe",
    "outlook": "outlook.exe", "spotify": "spotify.exe", "discord": "discord.exe",
    "vscode": "code", "vs code": "code", "visual studio code": "code", "takvim": "outlookcal:",
    "saat": "ms-clock:", "magaza": "ms-windows-store:", "fotograflar": "ms-photos:",
}
BLOCKED = {"cmd", "cmd.exe", "powershell", "powershell.exe", "pwsh", "pwsh.exe", "wscript", "wscript.exe",
           "cscript", "cscript.exe", "mshta", "mshta.exe", "rundll32", "rundll32.exe", "regsvr32",
           "regsvr32.exe", "bash", "sh", "zsh", "wsl", "wsl.exe", "reg", "reg.exe", "regedit",
           "regedit.exe", "msiexec", "msiexec.exe", "certutil", "certutil.exe", "bitsadmin",
           "bitsadmin.exe", "schtasks", "schtasks.exe", "sudo", "su"}
BLOCKED_EXT = {".exe", ".bat", ".cmd", ".com", ".msi", ".ps1", ".vbs", ".vbe", ".js", ".jse", ".wsf",
               ".scr", ".lnk", ".reg", ".hta", ".jar", ".cpl", ".dll", ".pif", ".msc", ".appref-ms"}

FOLDER_STEMS = {"masaustu": "masaustu", "belge": "belgeler", "indirilen": "indirilenler",
                "indirme": "indirilenler", "resim": "resimler", "foto": "resimler", "muzik": "muzik",
                "video": "videolar", "ev ": "ev", "kullanici": "ev", "home": "ev"}


def known_folders() -> dict[str, Path]:
    h = Path.home()
    base = {"masaustu": h / "Desktop", "belgeler": h / "Documents", "indirilenler": h / "Downloads",
            "resimler": h / "Pictures", "muzik": h / "Music", "videolar": h / "Videos", "ev": h}
    if IS_WIN:  # OneDrive vb. yönlendirmeleri için gerçek konumlar
        try:
            import ctypes
            from ctypes import wintypes
            buf = ctypes.create_unicode_buffer(wintypes.MAX_PATH)
            for key, csidl in (("masaustu", 0x10), ("belgeler", 0x05), ("resimler", 0x27),
                               ("muzik", 0x0D), ("videolar", 0x0E)):
                if ctypes.windll.shell32.SHGetFolderPathW(0, csidl, 0, 0, buf) == 0 and buf.value:
                    base[key] = Path(buf.value)
        except Exception:
            pass
    return base


def resolve_folder(text: str) -> Optional[Path]:
    """Takma ad ('masaüstü', 'indirilenleri') veya gerçek yol -> var olan klasör."""
    t = text.strip().strip('"').strip("'")
    if not t:
        return None
    if any(c in t for c in ("\\", "/", ":")) or t.startswith("~"):
        p = Path(os.path.expandvars(t)).expanduser()
        return p if p.is_dir() else None
    f = fold(t) + " "
    for stem, key in FOLDER_STEMS.items():
        if f.startswith(stem):
            p = known_folders().get(key)
            if p and p.is_dir():
                return p
    return None


def _open_native(target: str) -> None:
    if IS_WIN:
        os.startfile(target)  # noqa: S606 - hedef izin listesinden gelir
    elif sys.platform == "darwin":
        subprocess.Popen(["open", target])
    else:
        subprocess.Popen(["xdg-open", target], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


_menu_cache: tuple[float, dict[str, str]] = (0.0, {})


def start_menu_index() -> dict[str, str]:
    global _menu_cache
    if time.time() - _menu_cache[0] < 300 and _menu_cache[1]:
        return _menu_cache[1]
    idx: dict[str, str] = {}
    if IS_WIN:
        roots = [os.environ.get("ProgramData", "C:\\ProgramData"), os.environ.get("APPDATA", "")]
        for r in roots:
            d = Path(r) / "Microsoft" / "Windows" / "Start Menu" / "Programs"
            if d.is_dir():
                for lnk in d.rglob("*.lnk"):
                    idx.setdefault(fold(lnk.stem), str(lnk))
    _menu_cache = (time.time(), idx)
    return idx


def match_name(name: str, keys) -> Optional[str]:
    """Türkçe ek toleranslı eşleşme: tam eşleşme > önek eşleşmesi (en kısa anahtar)."""
    cands = stem_candidates(name)
    keys = list(keys)
    for c in cands:
        if c in keys:
            return c
    c = cands[0]  # önek eşleşmesi yalnızca kırpılmamış kelimeyle (ör. "hesap" -> "hesap makinesi")
    if len(c) >= 4:
        hits = sorted((k for k in keys if k.startswith(c)), key=len)
        if hits:
            return hits[0]
    return None


def resolve_app(name: str, custom: Optional[dict] = None) -> Optional[str]:
    custom = {fold(k): v for k, v in (custom or {}).items()}
    for table in (custom, APP_ALIASES, start_menu_index()):
        k = match_name(name, table.keys())
        if k:
            return table[k]
    base = fold(name).strip()
    if base and base not in BLOCKED and " " not in base:
        found = shutil.which(name.strip())
        if found and Path(found).stem.lower() not in BLOCKED:
            return found
    return None


@action("open_app", "Program aç", "Bir programı adıyla açar (ör. Spotify, Hesap Makinesi, Chrome).",
        [Param("name", "str", desc="program adı")])
def open_app(ctx, name):
    if fold(name).strip() in BLOCKED:
        return ActionResult(False, "Bu program güvenlik nedeniyle engellendi.")
    custom = ctx.settings.get("custom_apps") if ctx.settings else {}
    target = resolve_app(name, custom)
    if not target:
        return ActionResult(False, f"'{name}' adlı bir program bulamadım. Ayarlar'dan özel uygulama ekleyebilirsin.")
    if Path(target).stem.lower() in BLOCKED:
        return ActionResult(False, "Bu program güvenlik nedeniyle engellendi.")
    _open_native(target)
    return ActionResult(True, f"**{name}** açılıyor.")


@action("open_folder", "Klasör aç", "Bir klasörü Dosya Gezgini'nde açar (masaüstü, belgeler, indirilenler veya tam yol).",
        [Param("path", "str", desc="klasör adı veya yolu")])
def open_folder(ctx, path):
    p = resolve_folder(path)
    if not p:
        return ActionResult(False, f"'{path}' klasörünü bulamadım.")
    _open_native(str(p))
    return ActionResult(True, f"Klasör açılıyor: `{p}`")


@action("open_file", "Dosya aç", "Bir dosyayı varsayılan uygulamasıyla açar (çalıştırılabilir dosyalar hariç).",
        [Param("path", "str", desc="dosya yolu")])
def open_file(ctx, path):
    p = Path(os.path.expandvars(path)).expanduser()
    if not p.is_file():
        return ActionResult(False, f"Dosya bulunamadı: {path}")
    if p.suffix.lower() in BLOCKED_EXT:
        return ActionResult(False, f"Güvenlik nedeniyle '{p.suffix}' dosyaları buradan açılamaz.")
    _open_native(str(p))
    return ActionResult(True, f"Dosya açılıyor: `{p.name}`")


@action("reveal_file", "Klasörde göster", "Dosyayı içeren klasörü açar.",
        [Param("path", "str", desc="dosya yolu")])
def reveal_file(ctx, path):
    p = Path(os.path.expandvars(path)).expanduser()
    if not p.exists():
        return ActionResult(False, f"Bulunamadı: {path}")
    if IS_WIN and p.is_file():
        subprocess.Popen(["explorer.exe", "/select,", str(p)])
    else:
        _open_native(str(p.parent if p.is_file() else p))
    return ActionResult(True, "Klasör gösteriliyor.")
