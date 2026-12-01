"""Türkçe zaman ifadesi ayrıştırma: '10 dakika sonra', 'yarın 15:00', 'akşam 8', 'her sabah' ..."""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Optional

from .textutil import fold

WEEKDAYS = {"pazartesi": 0, "sali": 1, "carsamba": 2, "persembe": 3, "cuma": 4, "cumartesi": 5, "pazar": 6}
NUMW = r"(?:bir bucuk|yarim|(?:on|yirmi|otuz|kirk|elli) (?:bir|iki|uc|dort|bes|alti|yedi|sekiz|dokuz)|on|yirmi|otuz|kirk|elli|altmis|bir|iki|uc|dort|bes|alti|yedi|sekiz|dokuz)"
_ONES = {"bir": 1, "iki": 2, "uc": 3, "dort": 4, "bes": 5, "alti": 6, "yedi": 7, "sekiz": 8, "dokuz": 9}
_TENS = {"on": 10, "yirmi": 20, "otuz": 30, "kirk": 40, "elli": 50, "altmis": 60}
UNITS = {"saniye": 1, "sn": 1, "dakika": 60, "dk": 60, "saat": 3600, "gun": 86400, "hafta": 604800}
REL = re.compile(rf"(?<![\w:])(?P<n>\d+(?:[.,]\d+)?|{NUMW})\s*(?P<u>saniye|sn|dakika|dk|saat|gun|hafta)\s*(?:sonra|icinde)(?!\w)")
TIME = re.compile(r"(?<![\w:])(?:saat\s*)?(?P<h>[01]?\d|2[0-3])\s*[:.]\s*(?P<m>[0-5]\d)(?:'?(?:da|de|ta|te))?(?!\w)"
                  r"|(?<!\w)saat\s*(?P<h2>[01]?\d|2[0-3])(?:'?(?:da|de|ta|te))?(?![\w:.])"
                  r"|(?<!\w)(?P<h3>[01]?\d|2[0-3])\s*(?:'?(?:da|de|ta|te))(?!\w)")
PERIOD = re.compile(r"(?<!\w)(sabah|ogleden sonra|ogle|aksam|gece)(?:leyin|ları|lari)?(?!\w)")
DAYWORD = re.compile(r"(?<!\w)(bugun|yarin|obur gun|haftaya|gelecek hafta)(?!\w)")
WEEKDAY = re.compile(r"(?<!\w)(pazartesi|sali|carsamba|persembe|cumartesi|cuma|pazar)(?:ya|ye|ya|a|e|da|de)?(?!\w)")
EVERY = re.compile(r"(?<!\w)her\s+(gun|sabah|aksam|hafta|pazartesi|sali|carsamba|persembe|cuma|cumartesi|pazar)(?!\w)")
FILLER = re.compile(r"(?<!\w)(bana|beni|lutfen|hatirlat\w*)(?!\w)")


@dataclass
class When:
    due: datetime
    repeat: str       # '' | 'daily' | 'weekly'
    remainder: str


def _num(tok: str) -> float:
    tok = tok.strip()
    if tok == "yarim":
        return 0.5
    if tok == "bir bucuk":
        return 1.5
    if re.fullmatch(r"\d+(?:[.,]\d+)?", tok):
        return float(tok.replace(",", "."))
    total = 0
    for w in tok.split():
        total += _TENS.get(w) or _ONES.get(w, 0)
    return float(total)


def parse_when(text: str, now: Optional[datetime] = None) -> Optional[When]:
    now = now or datetime.now()
    f = fold(text)
    spans: list[tuple[int, int]] = []
    repeat = ""

    m = REL.search(f)
    if m:
        delta = _num(m["n"]) * UNITS[m["u"]]
        spans.append(m.span())
        return When(now + timedelta(seconds=delta), "", _clean(text, f, spans))

    ev = EVERY.search(f)
    day_offset: Optional[int] = None
    if ev:
        spans.append(ev.span())
        w = ev[1]
        repeat = "weekly" if w in WEEKDAYS or w == "hafta" else "daily"
        if w in WEEKDAYS:
            day_offset = (WEEKDAYS[w] - now.weekday()) % 7
        period_default = {"sabah": 9, "aksam": 20}.get(w)
    else:
        period_default = None

    dm = DAYWORD.search(f)
    if dm and day_offset is None:
        spans.append(dm.span())
        day_offset = {"bugun": 0, "yarin": 1, "obur gun": 2, "haftaya": 7, "gelecek hafta": 7}[dm[1]]
    wm = WEEKDAY.search(f) if day_offset is None or dm is None else None
    if wm and not ev and day_offset in (None, 7):
        spans.append(wm.span())
        off = (WEEKDAYS[wm[1]] - now.weekday()) % 7
        day_offset = off if off else 7

    tm = TIME.search(f)
    pm = PERIOD.search(f)
    hour = minute = None
    if tm:
        spans.append(tm.span())
        hour = int(tm["h"] or tm["h2"] or tm["h3"])
        minute = int(tm["m"] or 0)
    if pm:
        spans.append(pm.span())
        p = pm[1]
        if hour is None:
            hour, minute = {"sabah": 9, "ogle": 12, "ogleden sonra": 15, "aksam": 20, "gece": 22}[p], 0
        elif hour < 12 and p in ("aksam", "ogleden sonra", "gece"):
            hour += 12
        elif hour == 12 and p == "gece":
            hour = 0
    if hour is None and period_default is not None:
        hour, minute = period_default, 0
    if hour is None and day_offset is None:
        return None
    if hour is None:
        hour, minute = 9, 0
    due = now.replace(hour=hour, minute=minute or 0, second=0, microsecond=0)
    if day_offset is not None:
        due += timedelta(days=day_offset)
    if due <= now:
        due += timedelta(days=7 if repeat == "weekly" else 1)
    return When(due, repeat, _clean(text, f, spans))


def _clean(text: str, f: str, spans: list[tuple[int, int]]) -> str:
    keep = [True] * len(text)
    for a, b in spans:
        for i in range(a, min(b, len(text))):
            keep[i] = False
    rest = "".join(c if k else " " for c, k in zip(text, keep))
    rf = fold(rest)
    out, last = [], 0
    for m in FILLER.finditer(rf):
        out.append(rest[last:m.start()])
        last = m.end()
    out.append(rest[last:])
    cleaned = re.sub(r"\s+", " ", "".join(out)).strip(" ,.:;-'\"")
    return cleaned
