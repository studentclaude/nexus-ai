"""Dosya arama, tekrarlanan dosyalar, akıllı düzenleme ve güvenli silme (geri dönüşüm kutusu)."""
from __future__ import annotations

import hashlib
import os
import shutil
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Iterator, Optional

from .. import killswitch
from ..textutil import fold
from .apps import known_folders, resolve_folder
from .registry import (CONFIRM, DANGER, ActionResult, Param, action, confirm_inner)

SKIP_DIRS = {"node_modules", ".git", "__pycache__", "$recycle.bin", "system volume information",
             "windows", "program files", "program files (x86)", "programdata", "appdata", ".cache",
             "site-packages", ".venv", "venv"}
PARTIAL_EXT = {".crdownload", ".part", ".tmp", ".download", ".partial"}

CATEGORIES = {
    "Resimler": {"jpg", "jpeg", "png", "gif", "webp", "bmp", "svg", "heic", "tiff", "ico"},
    "Belgeler": {"pdf", "doc", "docx", "txt", "rtf", "odt", "md", "ppt", "pptx", "xls", "xlsx", "csv", "odp", "ods"},
    "Videolar": {"mp4", "mkv", "avi", "mov", "wmv", "webm", "flv"},
    "Müzikler": {"mp3", "wav", "flac", "m4a", "ogg", "aac", "wma"},
    "Arşivler": {"zip", "rar", "7z", "tar", "gz", "bz2", "xz", "iso"},
    "Programlar": {"exe", "msi", "apk", "dmg", "deb"},
    "Kodlar": {"py", "js", "ts", "html", "css", "json", "xml", "yml", "yaml", "java", "c", "cpp", "cs", "go", "rs", "sql", "sh"},
}


def is_protected(path: Path) -> bool:
    """Sistem klasörleri, sürücü kökleri ve ev dizininin kendisi korumalıdır."""
    try:
        p = path.resolve()
    except OSError:
        return True
    home = Path.home().resolve()
    if p == home or p.parent == p or p == Path(p.anchor):
        return True
    import tempfile
    tmp = Path(tempfile.gettempdir()).resolve()
    if p != tmp and tmp in p.parents:
        return False                      # geçici klasör içeriği korumalı değildir (AppData\Temp dahil)
    prot: list[Path] = []
    if sys.platform == "win32":
        for var in ("SystemRoot", "ProgramFiles", "ProgramFiles(x86)", "ProgramData", "APPDATA", "LOCALAPPDATA"):
            v = os.environ.get(var)
            if v:
                prot.append(Path(v))
        prot.append(home / "AppData")
    else:
        prot += [Path(x) for x in ("/etc", "/usr", "/bin", "/sbin", "/boot", "/sys", "/proc", "/dev",
                                   "/var", "/lib", "/lib64", "/opt")]
        prot += [home / ".ssh", home / ".config", home / ".gnupg"]
    for q in prot:
        try:
            q = q.resolve()
        except OSError:
            continue
        if p == q or q in p.parents:
            return True
    return False


def default_roots() -> list[Path]:
    kf = known_folders()
    return [kf[k] for k in ("masaustu", "belgeler", "indirilenler", "resimler", "videolar", "muzik") if kf[k].is_dir()]


def walk_files(roots: list[Path], max_depth: int = 8, deadline: Optional[float] = None) -> Iterator[Path]:
    n = 0
    stack = [(r, 0) for r in roots]
    while stack:
        d, depth = stack.pop()
        try:
            with os.scandir(d) as it:
                for e in it:
                    n += 1
                    if n % 500 == 0:
                        killswitch.check()
                        if deadline and time.time() > deadline:
                            return
                    try:
                        if e.is_dir(follow_symlinks=False):
                            if depth < max_depth and fold(e.name) not in SKIP_DIRS and not e.name.startswith("."):
                                stack.append((Path(e.path), depth + 1))
                        elif e.is_file(follow_symlinks=False):
                            yield Path(e.path)
                    except OSError:
                        continue
        except OSError:
            continue


def human_size(n: float) -> str:
    for u in ("B", "KB", "MB", "GB"):
        if n < 1024 or u == "GB":
            return f"{n:.0f} {u}" if u == "B" else f"{n:.1f} {u}"
        n /= 1024
    return ""


def link(path: str) -> str:
    from urllib.parse import quote
    return f"[{Path(path).name}](nexus-open:{quote(path)})"


@action("search_files", "Dosya ara", "Bilgisayarda dosya adına göre arar.",
        [Param("query", "str", False, "", "dosya adında geçen kelimeler"),
         Param("folder", "str", False, "", "aranacak klasör (boşsa masaüstü/belgeler/indirilenler/...)"),
         Param("ext", "str", False, "", "uzantı, ör. pdf"),
         Param("limit", "int", False, 15)])
def search_files(ctx, query="", folder="", ext="", limit=15):
    roots = [resolve_folder(folder)] if folder else default_roots()
    if folder and roots[0] is None:
        return ActionResult(False, f"'{folder}' klasörünü bulamadım.")
    toks = [t for t in fold(query).split() if t]
    ext = ext.lower().lstrip(".")
    if not toks and not ext:
        return ActionResult(False, "Ne aramamı istersin? Örnek: `rapor dosyasını ara`")
    limit = max(1, min(int(limit), 50))
    hits: list[tuple[float, Path]] = []
    deadline = time.time() + 10
    for p in walk_files([r for r in roots if r], deadline=deadline):
        name = fold(p.name)
        if ext and p.suffix.lower().lstrip(".") != ext:
            continue
        if all(t in name for t in toks):
            try:
                hits.append((p.stat().st_mtime, p))
            except OSError:
                pass
    hits.sort(key=lambda x: x[0], reverse=True)
    if not hits:
        return ActionResult(True, "Eşleşen dosya bulunamadı.", [])
    rows = []
    for m, p in hits[:limit]:
        try:
            sz = human_size(p.stat().st_size)
        except OSError:
            sz = "?"
        rows.append(f"- {link(str(p))} — {sz}, {datetime.fromtimestamp(m):%d.%m.%Y}  \n  `{p.parent}`")
    more = f"\n\n_{len(hits)} sonuçtan ilk {limit} gösteriliyor._" if len(hits) > limit else ""
    return ActionResult(True, f"**{len(hits)} dosya bulundu:**\n\n" + "\n".join(rows) + more,
                        [str(p) for _, p in hits[:limit]])


def _hash(p: Path, partial: bool = False) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        if partial:
            h.update(f.read(65536))
        else:
            for chunk in iter(lambda: f.read(1 << 20), b""):
                h.update(chunk)
    return h.hexdigest()


def scan_duplicates(root: Path, min_size: int = 1024, max_files: int = 100_000, budget_s: int = 90) -> list[list[Path]]:
    deadline = time.time() + budget_s
    by_size: dict[int, list[Path]] = {}
    for i, p in enumerate(walk_files([root], max_depth=12, deadline=deadline)):
        if i >= max_files:
            break
        try:
            sz = p.stat().st_size
        except OSError:
            continue
        if sz >= min_size:
            by_size.setdefault(sz, []).append(p)
    groups: list[list[Path]] = []
    for sz, paths in by_size.items():
        if len(paths) < 2:
            continue
        killswitch.check()
        by_part: dict[str, list[Path]] = {}
        for p in paths:
            try:
                by_part.setdefault(_hash(p, True), []).append(p)
            except OSError:
                pass
        for cand in by_part.values():
            if len(cand) < 2:
                continue
            full: dict[str, list[Path]] = {}
            for p in cand:
                try:
                    full.setdefault(_hash(p), []).append(p)
                except OSError:
                    pass
            groups += [sorted(g, key=lambda x: (x.stat().st_mtime, len(str(x)))) for g in full.values() if len(g) > 1]
    groups.sort(key=lambda g: g[0].stat().st_size * (len(g) - 1), reverse=True)
    return groups


@action("find_duplicates", "Tekrarlanan dosyaları bul", "Bir klasördeki içeriği birebir aynı dosyaları bulur (silmez).",
        [Param("folder", "str", False, "indirilenler", "klasör adı veya yolu"), Param("min_kb", "int", False, 1)])
def find_duplicates(ctx, folder="indirilenler", min_kb=1):
    root = resolve_folder(folder or "indirilenler")
    if not root:
        return ActionResult(False, f"'{folder}' klasörünü bulamadım.")
    ctx.say("Dosyalar taranıyor…")
    groups = scan_duplicates(root, min_size=max(1, int(min_kb)) * 1024)
    if not groups:
        return ActionResult(True, f"`{root}` içinde tekrarlanan dosya bulunamadı.", [])
    wasted = sum(g[0].stat().st_size * (len(g) - 1) for g in groups)
    out = [f"**{len(groups)} grup tekrarlanan dosya** — geri kazanılabilir alan: **{human_size(wasted)}**\n"]
    for g in groups[:10]:
        out.append(f"- {human_size(g[0].stat().st_size)} × {len(g)}: " + ", ".join(link(str(p)) for p in g[:4]))
    if len(groups) > 10:
        out.append(f"\n_…ve {len(groups) - 10} grup daha._")
    out.append("\nİstersen `kopyaları sil` diyerek en eski kopyayı tutup diğerlerini geri dönüşüm kutusuna taşıtabilirsin.")
    if ctx.extras is not None:
        ctx.extras["last_duplicates"] = [[str(p) for p in g] for g in groups]
        ctx.extras["last_duplicates_root"] = str(root)
    return ActionResult(True, "\n".join(out), [[str(p) for p in g] for g in groups])


def trash(paths: list[Path]) -> list[str]:
    """Yalnızca geri dönüşüm kutusu. send2trash yoksa SİLMEZ."""
    try:
        from send2trash import send2trash
    except ImportError as e:
        raise RuntimeError("send2trash kurulu değil; güvenlik nedeniyle kalıcı silme yapılmaz.") from e
    done = []
    for p in paths:
        killswitch.check()
        send2trash(str(p))
        done.append(str(p))
    return done


@action("delete_duplicates", "Tekrarlanan dosyaları sil",
        "Son bulunan tekrarlanan dosyaların fazlalıklarını (en eskisini tutarak) geri dönüşüm kutusuna taşır.",
        [Param("folder", "str", False, "", "boşsa son taranan klasör")], risk=DANGER, self_confirm=True)
def delete_duplicates(ctx, folder=""):
    groups = ctx.extras.get("last_duplicates")
    if folder or not groups:
        root = resolve_folder(folder or "indirilenler")
        if not root:
            return ActionResult(False, "Önce `tekrarlanan dosyaları bul` komutunu çalıştır.")
        groups = [[str(p) for p in g] for g in scan_duplicates(root)]
    victims = [Path(p) for g in groups for p in g[1:] if not is_protected(Path(p))]
    if not victims:
        return ActionResult(True, "Silinecek tekrarlanan dosya yok.")
    size = sum(p.stat().st_size for p in victims if p.exists())
    lines = [f"{len(victims)} dosya geri dönüşüm kutusuna taşınacak ({human_size(size)}). Her grupta en eski kopya korunur."]
    lines += [f"• {p}" for p in victims[:12]] + ([f"… +{len(victims) - 12} dosya"] if len(victims) > 12 else [])
    if not confirm_inner(ctx, "delete_duplicates", "Tekrarlanan dosyaları sil", lines):
        return ActionResult(False, "İşlem kullanıcı tarafından onaylanmadı.")
    done = trash(victims)
    ctx.extras.pop("last_duplicates", None)
    return ActionResult(True, f"{len(done)} dosya geri dönüşüm kutusuna taşındı ({human_size(size)}).")


@action("delete_files", "Dosya sil (geri dönüşüm)", "Dosya veya klasörleri GERİ DÖNÜŞÜM KUTUSUNA taşır; kalıcı silmez.",
        [Param("paths", "list", desc="silinecek yollar")], risk=DANGER, self_confirm=True)
def delete_files(ctx, paths):
    targets, errors = [], []
    for raw in paths:
        p = Path(os.path.expandvars(raw)).expanduser()
        if not p.exists():
            errors.append(f"Bulunamadı: {raw}")
        elif is_protected(p):
            errors.append(f"Korumalı konum, silinmez: {raw}")
        else:
            targets.append(p)
    if not targets:
        return ActionResult(False, "\n".join(errors) or "Silinecek öğe yok.")
    lines = ["Aşağıdaki öğeler geri dönüşüm kutusuna taşınacak:"] + [f"• {p}" for p in targets[:15]]
    if len(targets) > 15:
        lines.append(f"… +{len(targets) - 15} öğe")
    if not confirm_inner(ctx, "delete_files", "Dosya sil (geri dönüşüm)", lines):
        return ActionResult(False, "İşlem kullanıcı tarafından onaylanmadı.")
    done = trash(targets)
    msg = f"{len(done)} öğe geri dönüşüm kutusuna taşındı."
    return ActionResult(True, msg + ("\n" + "\n".join(errors) if errors else ""))


def category_of(p: Path) -> str:
    e = p.suffix.lower().lstrip(".")
    for cat, exts in CATEGORIES.items():
        if e in exts:
            return cat
    return "Diğer"


def plan_organize(root: Path, mode: str) -> list[tuple[Path, Path]]:
    plan = []
    taken: set[Path] = set()
    for p in sorted(root.iterdir()):
        if not p.is_file() or p.name.startswith(".") or p.suffix.lower() in PARTIAL_EXT or p.name.lower() == "desktop.ini":
            continue
        sub = category_of(p) if mode == "type" else datetime.fromtimestamp(p.stat().st_mtime).strftime("%Y-%m")
        dest = root / sub / p.name
        i = 1
        while dest.exists() or dest in taken:
            dest = root / sub / f"{p.stem} ({i}){p.suffix}"
            i += 1
        taken.add(dest)
        plan.append((p, dest))
    return plan


@action("organize_folder", "Klasörü düzenle", "Klasördeki dosyaları türe (mode=type) veya aya (mode=date) göre alt klasörlere ayırır. Geri alınabilir.",
        [Param("folder", "str", False, "indirilenler"), Param("mode", "str", False, "type", "type|date", ("type", "date"))],
        risk=CONFIRM, self_confirm=True)
def organize_folder(ctx, folder="indirilenler", mode="type"):
    root = resolve_folder(folder or "indirilenler")
    if not root:
        return ActionResult(False, f"'{folder}' klasörünü bulamadım.")
    if is_protected(root):
        return ActionResult(False, "Bu klasör korumalı olduğu için düzenlenemez.")
    plan = plan_organize(root, mode)
    if not plan:
        return ActionResult(True, "Düzenlenecek dosya yok.")
    summary: dict[str, int] = {}
    for _, d in plan:
        summary[d.parent.name] = summary.get(d.parent.name, 0) + 1
    lines = [f"`{root}` içindeki {len(plan)} dosya taşınacak (alt klasörler oluşturulur):"]
    lines += [f"• {k}: {v} dosya" for k, v in sorted(summary.items())]
    lines.append("Sonradan `düzenlemeyi geri al` diyebilirsin.")
    if not confirm_inner(ctx, "organize_folder", "Klasörü düzenle", lines, CONFIRM):
        return ActionResult(False, "İşlem kullanıcı tarafından onaylanmadı.")
    moved = []
    try:
        for src, dst in plan:
            killswitch.check()
            dst.parent.mkdir(exist_ok=True)
            shutil.move(str(src), str(dst))
            moved.append([str(src), str(dst)])
    finally:
        if moved and ctx.db:
            ctx.db.push_undo("organize", moved)
    return ActionResult(True, f"{len(moved)} dosya düzenlendi. " + ", ".join(f"{k}: {v}" for k, v in sorted(summary.items())))


@action("undo_organize", "Düzenlemeyi geri al", "Son klasör düzenleme işlemini geri alır.", [], risk=CONFIRM)
def undo_organize(ctx):
    rec = ctx.db.pop_undo("organize") if ctx.db else None
    if not rec:
        return ActionResult(False, "Geri alınacak düzenleme yok.")
    n = 0
    for src, dst in rec["data"]:
        s, d = Path(src), Path(dst)
        if d.exists() and not s.exists():
            shutil.move(str(d), str(s))
            n += 1
        try:
            d.parent.rmdir()
        except OSError:
            pass
    return ActionResult(True, f"{n} dosya eski yerine taşındı.")
