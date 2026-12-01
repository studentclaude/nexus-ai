"""Global kısayollar (pynput). Pencere gizliyken de çalışır. Windows dışında/yetkisiz ortamda sessizce devre dışı kalır."""
from __future__ import annotations

from PySide6.QtCore import QObject, Signal


def to_pynput(seq: str) -> str:
    """'Ctrl+Alt+N' -> '<ctrl>+<alt>+n'."""
    out = []
    for p in seq.replace(" ", "").split("+"):
        pl = p.lower()
        if pl in ("ctrl", "alt", "shift", "esc", "space", "tab", "enter") or (pl.startswith("f") and pl[1:].isdigit()):
            out.append(f"<{'cmd' if pl == 'meta' else pl}>")
        elif pl == "meta" or pl == "win":
            out.append("<cmd>")
        elif pl == "esc":
            out.append("<esc>")
        else:
            out.append(pl)
    return "+".join(out)


class GlobalHotkeys(QObject):
    toggle = Signal()
    stop = Signal()

    def __init__(self):
        super().__init__()
        self._l = None

    def start(self, toggle_seq: str, stop_seq: str) -> bool:
        self.stop_listening()
        try:
            from pynput import keyboard
            self._l = keyboard.GlobalHotKeys({to_pynput(toggle_seq): self.toggle.emit, to_pynput(stop_seq): self.stop.emit})
            self._l.daemon = True
            self._l.start()
            return True
        except Exception:
            self._l = None
            return False

    def stop_listening(self):
        if self._l is not None:
            try:
                self._l.stop()
            except Exception:
                pass
            self._l = None
