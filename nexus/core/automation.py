"""Otomasyon motoru: kayıtlı çok adımlı görevler. Her adım doğrulanmış bir işlemdir; shell yoktur."""
from __future__ import annotations

from .. import killswitch
from ..actions import registry
from ..actions.registry import CONFIRM, ActionResult, ConfirmRequest, Param, action
from .scheduler import parse_schedule, schedule_label

MAX_STEPS = 20
FORBIDDEN = {"run_automation", "save_automation", "delete_automation"}   # özyineleme / kendini değiştirme yok


def validate_steps(steps) -> list[dict]:
    if not isinstance(steps, list) or not steps or len(steps) > MAX_STEPS:
        raise ValueError(f"1-{MAX_STEPS} adım gerekli")
    out = []
    for i, st in enumerate(steps, 1):
        if not isinstance(st, dict) or "action" not in st:
            raise ValueError(f"{i}. adım geçersiz")
        name, params = st["action"], st.get("params") or {}
        act = registry.get(name)
        if act is None or name in FORBIDDEN:
            raise ValueError(f"{i}. adımda kullanılamayan işlem: {name}")
        registry.validate(act, params)
        out.append({"action": name, "params": params})
    return out


def describe_step(st: dict) -> str:
    act = registry.get(st["action"])
    ps = ", ".join(f"{v}" for v in st["params"].values() if v not in (None, ""))
    return f"{act.title if act else st['action']}" + (f": {ps}" if ps else "")


def run_steps(steps: list[dict], ctx, name: str = "") -> ActionResult:
    steps = validate_steps(steps)
    risky = [s for s in steps if (a := registry.get(s["action"])).risk != registry.SAFE and not a.self_confirm]
    approved = False
    if risky:
        lines = [f"“{name or 'Otomasyon'}” çalıştırılacak. Onay gerektiren adımlar:"] + [f"• {describe_step(s)}" for s in risky]
        if ctx.confirm is None or not ctx.confirm(ConfirmRequest("run_automation", "Otomasyonu çalıştır", lines, CONFIRM, {})):
            return ActionResult(False, "Otomasyon onaylanmadı, çalıştırılmadı.")
        approved = True
    done, msgs = 0, []
    for i, st in enumerate(steps, 1):
        try:
            killswitch.check()
        except killswitch.Aborted:
            return ActionResult(False, f"Acil durdurma: {done}/{len(steps)} adım tamamlandı.\n" + "\n".join(msgs))
        ctx.say(f"Adım {i}/{len(steps)}: {describe_step(st)}")
        a = registry.get(st["action"])
        res = registry.execute(st["action"], st["params"], ctx, source=f"otomasyon:{name}" if name else "otomasyon",
                               pre_approved=approved and a.risk != registry.SAFE and not a.self_confirm)
        msgs.append(f"{i}. {res.message}")
        if not res.ok:
            return ActionResult(False, f"{i}. adımda durdu ({done}/{len(steps)} tamam).\n" + "\n".join(msgs))
        done += 1
    return ActionResult(True, f"**{name or 'Otomasyon'}** tamamlandı ({done} adım).\n" + "\n".join(msgs))


@action("wait", "Bekle", "Otomasyonda belirtilen saniye kadar bekler (en fazla 300).",
        [Param("seconds", "int", True, None, "saniye")])
def wait(ctx, seconds):
    s = max(0, min(int(seconds), 300))
    killswitch.sleep(s)
    return ActionResult(True, f"{s} sn beklendi.")


@action("save_automation", "Otomasyon kaydet",
        "Çok adımlı otomasyon kaydeder. steps: [{action,params}...]; schedule: '' | 'daily 09:00' | 'every 30' (dakika).",
        [Param("name", "str"), Param("steps", "json"), Param("schedule", "str", False, "")], risk=CONFIRM,
        describe=lambda p: [f"Ad: {p['name']}", f"Zamanlama: {schedule_label(p.get('schedule') or '')}"] +
                           [f"• {describe_step(s)}" for s in (p["steps"] if isinstance(p["steps"], list) else [])
                            if isinstance(s, dict) and "action" in s])
def save_automation(ctx, name, steps, schedule=""):
    try:
        steps = validate_steps(steps)
    except (ValueError, TypeError) as e:
        return ActionResult(False, f"Geçersiz otomasyon: {e}")
    if schedule and not parse_schedule(schedule):
        return ActionResult(False, "Zamanlama biçimi: 'daily 09:00' veya 'every 30'.")
    ctx.db.save_automation(name, steps, schedule or "")
    return ActionResult(True, f"**{name}** otomasyonu kaydedildi ({len(steps)} adım, {schedule_label(schedule or '')}).")


@action("run_automation", "Otomasyonu çalıştır", "Kayıtlı otomasyonu çalıştırır.", [Param("name", "str")])
def run_automation(ctx, name):
    a = ctx.db.get_automation(name)
    if not a:
        names = ", ".join(x["name"] for x in ctx.db.list_automations()) or "yok"
        return ActionResult(False, f"'{name}' otomasyonu yok. Kayıtlılar: {names}")
    return run_steps(a["steps"], ctx, a["name"])


@action("list_automations", "Otomasyonlar", "Kayıtlı otomasyonları listeler.", [])
def list_automations(ctx):
    rows = ctx.db.list_automations()
    if not rows:
        return ActionResult(True, "Kayıtlı otomasyon yok. Otomasyon sayfasından oluşturabilirsin.")
    return ActionResult(True, "**Otomasyonlar:**\n\n" + "\n".join(
        f"- **{r['name']}** — {len(r['steps'])} adım, {schedule_label(r['schedule'])}{'' if r['enabled'] else ' (kapalı)'}" for r in rows), rows)


@action("delete_automation", "Otomasyonu sil", "Kayıtlı otomasyonu siler.", [Param("name", "str")], risk=CONFIRM)
def delete_automation(ctx, name):
    ok = ctx.db.delete_automation(name)
    return ActionResult(ok, "Silindi." if ok else "Bulunamadı.")
