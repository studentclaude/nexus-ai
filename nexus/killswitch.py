"""Acil durdurma: çalışan otomasyonları ve girdi kontrolünü anında keser.

Tetiklenince kullanıcı yeniden etkinleştirene kadar riskli işlemler engellenir.
"""
from __future__ import annotations

import threading
from typing import Callable

_stop = threading.Event()
_listeners: list[Callable[[bool], None]] = []


class Aborted(Exception):
    """Acil durdurma nedeniyle işlem kesildi."""


def trip() -> None:
    _stop.set()
    _notify(True)


def reset() -> None:
    _stop.clear()
    _notify(False)


def is_tripped() -> bool:
    return _stop.is_set()


def check() -> None:
    if _stop.is_set():
        raise Aborted("Acil durdurma etkin.")


def sleep(seconds: float) -> None:
    """Kesilebilir bekleme."""
    if _stop.wait(timeout=max(0.0, seconds)):
        raise Aborted("Acil durdurma etkin.")


def on_change(cb: Callable[[bool], None]) -> None:
    _listeners.append(cb)


def _notify(state: bool) -> None:
    for cb in list(_listeners):
        try:
            cb(state)
        except Exception:  # dinleyici hatası durdurmayı engellememeli
            pass
