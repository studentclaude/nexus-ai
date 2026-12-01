from __future__ import annotations

import ast
import math
import operator as op
from datetime import datetime

from .registry import ActionResult, Param, action

GUN = ["Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi", "Pazar"]
AY = ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"]

_OPS = {ast.Add: op.add, ast.Sub: op.sub, ast.Mult: op.mul, ast.Div: op.truediv, ast.FloorDiv: op.floordiv,
        ast.Mod: op.mod, ast.Pow: op.pow, ast.USub: op.neg, ast.UAdd: op.pos}
_FUNCS = {"sqrt": math.sqrt, "abs": abs, "round": round, "sin": math.sin, "cos": math.cos, "log": math.log10, "ln": math.log}


def safe_eval(expr: str) -> float:
    def ev(n):
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)) and not isinstance(n.value, bool):
            return n.value
        if isinstance(n, ast.BinOp) and type(n.op) in _OPS:
            a, b = ev(n.left), ev(n.right)
            if isinstance(n.op, ast.Pow) and abs(b) > 100:
                raise ValueError("üs çok büyük")
            return _OPS[type(n.op)](a, b)
        if isinstance(n, ast.UnaryOp) and type(n.op) in _OPS:
            return _OPS[type(n.op)](ev(n.operand))
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in _FUNCS and not n.keywords:
            return _FUNCS[n.func.id](*[ev(a) for a in n.args])
        raise ValueError("desteklenmeyen ifade")
    return ev(ast.parse(expr.strip(), mode="eval").body)


@action("calculate", "Hesapla", "Matematik ifadesini hesaplar (+ - * / ** % sqrt).",
        [Param("expression", "str")])
def calculate(ctx, expression):
    e = expression.replace(",", ".").replace("x", "*").replace("×", "*").replace("÷", "/").replace("^", "**")
    try:
        r = safe_eval(e)
    except (ValueError, SyntaxError, ZeroDivisionError, TypeError, OverflowError) as ex:
        return ActionResult(False, f"Hesaplanamadı: {ex}")
    txt = f"{r:.10g}".replace(".", ",") if isinstance(r, float) else str(r)
    return ActionResult(True, f"**{expression.strip()} = {txt}**", r)


@action("get_time", "Saat ve tarih", "Şu anki saat ve tarihi söyler.", [])
def get_time(ctx):
    n = datetime.now()
    return ActionResult(True, f"Saat **{n:%H:%M}** — {n.day} {AY[n.month - 1]} {n.year}, {GUN[n.weekday()]}")
