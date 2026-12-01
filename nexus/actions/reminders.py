from __future__ import annotations

from datetime import datetime

from ..timeparse import parse_when
from .registry import CONFIRM, ActionResult, Param, action


def fmt(ts: float) -> str:
    return datetime.fromtimestamp(ts).strftime("%d.%m.%Y %H:%M")


@action("set_reminder", "Hatırlatıcı kur", "Hatırlatıcı oluşturur. when: '10 dakika sonra', 'yarın 15:00', 'her sabah 9:00' gibi.",
        [Param("text", "str", desc="hatırlatılacak şey"), Param("when", "str", desc="zaman ifadesi"),
         Param("repeat", "str", False, "", "boş|daily|weekly", ("", "daily", "weekly"))])
def set_reminder(ctx, text, when, repeat=""):
    try:
        due, rep = datetime.fromisoformat(when), repeat or ""
    except ValueError:
        w = parse_when(when)
        if w is None:
            return ActionResult(False, "Zamanı anlayamadım. Örnek: `10 dakika sonra`, `yarın 15:00`.")
        due, rep = w.due, repeat or w.repeat
    rid = ctx.db.add_reminder(due.timestamp(), text, rep)
    extra = {"daily": " (her gün)", "weekly": " (her hafta)"}.get(rep, "")
    return ActionResult(True, f"Hatırlatıcı kuruldu: **{text}** — {fmt(due.timestamp())}{extra}", {"id": rid})


@action("list_reminders", "Hatırlatıcıları göster", "Bekleyen hatırlatıcıları listeler.", [])
def list_reminders(ctx):
    rows = ctx.db.list_reminders()
    if not rows:
        return ActionResult(True, "Bekleyen hatırlatıcı yok.", [])
    return ActionResult(True, "**Hatırlatıcılar:**\n\n" + "\n".join(
        f"- `#{r['id']}` {fmt(r['due'])} — {r['text']}" for r in rows), rows)


@action("cancel_reminder", "Hatırlatıcı iptal", "Hatırlatıcıyı numarasına veya metnine göre siler.",
        [Param("ref", "str", desc="numara veya metin")], risk=CONFIRM)
def cancel_reminder(ctx, ref):
    ref = ref.lstrip("#")
    rows = ctx.db.list_reminders()
    hit = [r for r in rows if str(r["id"]) == ref] or [r for r in rows if ref.lower() in r["text"].lower()]
    if not hit:
        return ActionResult(False, "Böyle bir hatırlatıcı bulamadım.")
    for r in hit:
        ctx.db.delete_reminder(r["id"])
    return ActionResult(True, f"{len(hit)} hatırlatıcı silindi.")
