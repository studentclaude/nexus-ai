"""Zamanlama mantığı (arayüzden bağımsız, test edilebilir). Arayüz bir QTimer ile tick() çağırır."""
from __future__ import annotations

import re
import time
from dataclasses import dataclass
from datetime import datetime
from typing import Optional

CATCHUP_S = 1800   # kaçırılan günlük çalıştırma için en fazla 30 dk tolerans


@dataclass
class Event:
    kind: str       # reminder | automation
    row: dict
    missed: bool = False


def parse_schedule(s: str) -> Optional[tuple]:
    """'' | 'daily HH:MM' | 'every N' (dakika)."""
    s = (s or "").strip().lower()
    m = re.fullmatch(r"daily (\d{1,2}):(\d{2})", s)
    if m and int(m[1]) < 24 and int(m[2]) < 60:
        return ("daily", int(m[1]), int(m[2]))
    m = re.fullmatch(r"every (\d{1,4})", s)
    if m and int(m[1]) >= 1:
        return ("every", int(m[1]))
    return None


def schedule_label(s: str) -> str:
    p = parse_schedule(s)
    if not p:
        return "Manuel"
    return f"Her gün {p[1]:02d}:{p[2]:02d}" if p[0] == "daily" else f"Her {p[1]} dakikada"


def next_repeat(due: float, repeat: str, now: float) -> float:
    step = 604800 if repeat == "weekly" else 86400
    while due <= now:
        due += step
    return due


def automation_due(a: dict, now: float) -> bool:
    p = parse_schedule(a.get("schedule", ""))
    if not p or not a.get("enabled"):
        return False
    last = a.get("last_run") or 0
    if p[0] == "every":
        return now - max(last, a.get("created") or 0) >= p[1] * 60
    t = datetime.fromtimestamp(now).replace(hour=p[1], minute=p[2], second=0, microsecond=0).timestamp()
    return now >= t and last < t and now - t < CATCHUP_S


def tick(db, now: Optional[float] = None) -> list[Event]:
    now = now or time.time()
    events: list[Event] = []
    for r in db.due_reminders(now):
        missed = now - r["due"] > 120
        if r["repeat"]:
            db.update_reminder(r["id"], due=next_repeat(r["due"], r["repeat"], now))
        else:
            db.update_reminder(r["id"], done=1)
        events.append(Event("reminder", r, missed))
    for a in db.list_automations():
        if automation_due(a, now):
            db.mark_automation_run(a["name"])      # çift tetiklemeyi önlemek için hemen işaretle
            events.append(Event("automation", a))
    return events
