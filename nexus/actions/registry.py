"""Önceden tanımlanmış, doğrulanmış işlem fonksiyonları. Serbest shell komutu YOKTUR.

Her işlem: ad, parametre şeması, risk seviyesi. Çalıştırma akışı:
doğrula -> acil durdurma kontrolü -> (gerekirse) kullanıcı onayı -> çalıştır -> geçmişe yaz.
"""
from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from typing import Any, Callable, Optional

from .. import killswitch

log = logging.getLogger("nexus.actions")

SAFE, CONFIRM, DANGER = "safe", "confirm", "danger"


@dataclass
class Param:
    name: str
    type: str = "str"           # str | int | float | bool | list
    required: bool = True
    default: Any = None
    desc: str = ""
    choices: Optional[tuple] = None


@dataclass
class ActionResult:
    ok: bool
    message: str
    data: Any = None


@dataclass
class ConfirmRequest:
    action: str
    title: str
    lines: list[str]
    risk: str
    params: dict
    cloud_notice: str = ""


@dataclass
class Ctx:
    """İşlemlerin ihtiyaç duyduğu servisler."""
    settings: Any = None
    db: Any = None
    ai: Any = None                                  # AIManager | None
    confirm: Optional[Callable[[ConfirmRequest], bool]] = None
    say: Callable[[str], None] = lambda _m: None     # ilerleme bildirimi
    extras: dict = field(default_factory=dict)


@dataclass
class Action:
    name: str
    title: str
    desc: str
    params: list[Param]
    risk: str
    func: Callable[..., Any]
    cloud_sensitive: bool = False                    # içerik bulut AI'ya gidebilir
    describe: Optional[Callable[[dict], list[str]]] = None
    input_control: bool = False                      # fare/klavye: acil durdurma sonrası engelli
    self_confirm: bool = False                       # işlev, somut ayrıntılarla kendi onayını sorar


_REG: dict[str, Action] = {}


def action(name: str, title: str, desc: str, params: Optional[list[Param]] = None, risk: str = SAFE,
           cloud_sensitive: bool = False, describe=None, input_control: bool = False,
           self_confirm: bool = False):
    def deco(fn):
        _REG[name] = Action(name, title, desc, params or [], risk, fn, cloud_sensitive, describe,
                            input_control, self_confirm)
        return fn
    return deco


def get(name: str) -> Optional[Action]:
    return _REG.get(name)


def all_actions() -> list[Action]:
    return list(_REG.values())


_TRUE = {"true", "1", "evet", "e", "yes", "on", "açık", "acik"}


def coerce(p: Param, v: Any) -> Any:
    if p.type == "str":
        s = str(v).strip()
        if len(s) > 4000:
            raise ValueError(f"'{p.name}' çok uzun")
        out: Any = s
    elif p.type == "int":
        out = int(float(v))
    elif p.type == "float":
        out = float(v)
    elif p.type == "bool":
        out = v if isinstance(v, bool) else str(v).strip().lower() in _TRUE
    elif p.type == "json":
        if isinstance(v, str):
            v = json.loads(v)
        out = v
    elif p.type == "list":
        if isinstance(v, str):
            try:
                v = json.loads(v)
            except ValueError:
                v = [x.strip() for x in v.split(";") if x.strip()]
        if not isinstance(v, (list, tuple)):
            raise ValueError(f"'{p.name}' liste olmalı")
        out = [str(x).strip() for x in v][:200]
    else:
        raise ValueError(f"bilinmeyen tür {p.type}")
    if p.choices and out not in p.choices:
        raise ValueError(f"'{p.name}' şunlardan biri olmalı: {', '.join(map(str, p.choices))}")
    return out


def validate(act: Action, params: Any) -> dict:
    if not isinstance(params, dict):
        raise ValueError("parametreler nesne olmalı")
    known = {p.name for p in act.params}
    extra = set(params) - known
    if extra:
        raise ValueError(f"bilinmeyen parametre: {', '.join(sorted(extra))}")
    out: dict[str, Any] = {}
    for p in act.params:
        v = params.get(p.name)
        if v is None or v == "":
            if p.required and p.default is None:
                raise ValueError(f"'{p.name}' gerekli")
            out[p.name] = p.default
        else:
            out[p.name] = coerce(p, v)
    return out


def needs_confirm(act: Action, ctx: Ctx) -> tuple[bool, str]:
    cloud = ""
    if act.cloud_sensitive and ctx.ai is not None and getattr(ctx.ai, "is_cloud", False):
        cloud = "Bu işlemin içeriği harici bir servise (Gemini) gönderilecek."
    forced = bool(ctx.settings and ctx.settings.get("confirm_all"))
    return (act.risk != SAFE or bool(cloud) or forced), cloud


def execute(name: str, params: dict, ctx: Ctx, source: str = "user", pre_approved: bool = False) -> ActionResult:
    act = get(name)
    if act is None:
        return ActionResult(False, f"Bilinmeyen işlem: {name}")
    try:
        p = validate(act, params or {})
    except (ValueError, TypeError) as e:
        return _log(ctx, name, params, source, ActionResult(False, f"Geçersiz parametre: {e}"))
    try:
        if act.risk != SAFE or act.input_control:
            killswitch.check()
        need, cloud = needs_confirm(act, ctx)
        ai_force = source == "ai" and bool(ctx.settings and ctx.settings.get("ai_confirm_all", True))
        if ai_force and not pre_approved:
            need = True      # AI'nın önerdiği her işlem kullanıcı onayı gerektirir (yanlış anlama koruması)
        if need and not pre_approved and not (act.self_confirm and not cloud and not ai_force):
            lines = act.describe(p) if act.describe else [f"{k}: {v}" for k, v in p.items() if v not in (None, "")]
            req = ConfirmRequest(name, act.title, lines, act.risk, p, cloud)
            if ctx.confirm is None or not ctx.confirm(req):
                return _log(ctx, name, p, source, ActionResult(False, "İşlem kullanıcı tarafından onaylanmadı."))
        killswitch.check() if (act.risk != SAFE or act.input_control) else None
        res = act.func(ctx, **p)
        if not isinstance(res, ActionResult):
            res = ActionResult(True, str(res) if res is not None else "Tamam.")
    except killswitch.Aborted:
        res = ActionResult(False, "Acil durdurma nedeniyle işlem iptal edildi.")
    except Exception as e:  # işlem hataları uygulamayı düşürmemeli
        log.exception("İşlem hatası: %s", name)
        res = ActionResult(False, f"Hata: {e}")
    return _log(ctx, name, p, source, res)


def confirm_inner(ctx: Ctx, name: str, title: str, lines: list[str], risk: str = DANGER) -> bool:
    """İşlevin somut ayrıntılarla sorduğu onay. Otomasyon ön onayı bunu ASLA atlamaz."""
    killswitch.check()
    if ctx.confirm is None:
        return False
    return bool(ctx.confirm(ConfirmRequest(name, title, lines, risk, {})))


def _log(ctx: Ctx, name: str, params: Any, source: str, res: ActionResult) -> ActionResult:
    if ctx.db is not None:
        try:
            ctx.db.add_history(name, params if isinstance(params, dict) else {}, source, res.ok, res.message)
        except Exception:
            log.exception("Geçmiş yazılamadı")
    return res


def catalog_text() -> str:
    """LLM istemi için işlem kataloğu (kısa)."""
    rows = []
    for a in _REG.values():
        ps = ", ".join(f"{p.name}{'' if p.required else '?'}:{p.type}" for p in a.params)
        rows.append(f"- {a.name}({ps}): {a.desc}")
    return "\n".join(rows)
