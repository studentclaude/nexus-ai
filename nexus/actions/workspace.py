"""Kişiselleştirilebilir çalışma ortamları: uygulama / klasör / site / dosya grupları."""
from __future__ import annotations

from .registry import CONFIRM, ActionResult, Param, action, execute

KIND = {"app": "open_app", "uygulama": "open_app", "folder": "open_folder", "klasor": "open_folder",
        "url": "open_url", "site": "open_url", "file": "open_file", "dosya": "open_file"}
KIND_PARAM = {"open_app": "name", "open_folder": "path", "open_url": "url", "open_file": "path"}


def parse_items(items: list[str]) -> list[dict]:
    out = []
    for it in items:
        if ":" in it and it.split(":", 1)[0].strip().lower() in KIND:
            k, v = it.split(":", 1)
            out.append({"type": KIND[k.strip().lower()], "value": v.strip()})
        elif it.strip():
            raise ValueError(f"'{it}' biçimi geçersiz; 'app:Spotify', 'folder:indirilenler', 'url:site.com' gibi yaz.")
    if not out or len(out) > 15:
        raise ValueError("1-15 öğe gerekli")
    return out


@action("save_workspace", "Çalışma ortamı kaydet", "Birlikte açılacak öğeleri kaydeder. items: ['app:Spotify','folder:belgeler','url:github.com']",
        [Param("name", "str"), Param("items", "list")], risk=CONFIRM)
def save_workspace(ctx, name, items):
    try:
        parsed = parse_items(items)
    except ValueError as e:
        return ActionResult(False, str(e))
    ctx.db.save_workspace(name, parsed)
    return ActionResult(True, f"**{name}** çalışma ortamı kaydedildi ({len(parsed)} öğe).")


@action("open_workspace", "Çalışma ortamını aç", "Kayıtlı çalışma ortamındaki her şeyi açar.",
        [Param("name", "str")])
def open_workspace(ctx, name):
    ws = ctx.db.get_workspace(name)
    if not ws:
        names = ", ".join(w["name"] for w in ctx.db.list_workspaces()) or "yok"
        return ActionResult(False, f"'{name}' çalışma ortamı yok. Kayıtlılar: {names}")
    ok, msgs = 0, []
    for it in ws["items"]:
        r = execute(it["type"], {KIND_PARAM[it["type"]]: it["value"]}, ctx, source="workspace")
        ok += r.ok
        if not r.ok:
            msgs.append(r.message)
    return ActionResult(ok > 0, f"**{ws['name']}** açıldı ({ok}/{len(ws['items'])})." + ("\n" + "\n".join(msgs) if msgs else ""))


@action("list_workspaces", "Çalışma ortamları", "Kayıtlı çalışma ortamlarını listeler.", [])
def list_workspaces(ctx):
    rows = ctx.db.list_workspaces()
    if not rows:
        return ActionResult(True, "Kayıtlı çalışma ortamı yok.")
    return ActionResult(True, "**Çalışma ortamları:**\n\n" + "\n".join(
        f"- **{r['name']}**: " + ", ".join(i["value"] for i in r["items"]) for r in rows), rows)


@action("delete_workspace", "Çalışma ortamını sil", "Kayıtlı çalışma ortamını siler.",
        [Param("name", "str")], risk=CONFIRM)
def delete_workspace(ctx, name):
    return ActionResult(ctx.db.delete_workspace(name), "Silindi." if ctx.db.get_workspace(name) is None else "Bulunamadı.")
