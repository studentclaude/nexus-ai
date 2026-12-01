"""Çalışan iş parçacıklarından (worker) GUI iş parçacığına güvenli onay köprüsü."""
from __future__ import annotations

import threading

from PySide6.QtCore import QObject, QThread, Signal, Slot

from .. import killswitch
from .dialogs import ConfirmDialog


class _Holder:
    def __init__(self):
        self.event = threading.Event()
        self.result = False


class ConfirmBridge(QObject):
    requested = Signal(object, object)

    def __init__(self, parent_widget_getter=lambda: None):
        super().__init__()
        self._parent = parent_widget_getter
        self.requested.connect(self._show)

    def ask(self, req) -> bool:
        """Herhangi bir iş parçacığından çağrılabilir; GUI'de diyalog gösterir ve bekler."""
        if QThread.currentThread() is self.thread():
            return self._exec(req)
        h = _Holder()
        self.requested.emit(req, h)
        while not h.event.wait(0.25):
            if killswitch.is_tripped():
                return False
        return h.result

    def _exec(self, req) -> bool:
        return ConfirmDialog(req, self._parent()).exec() == ConfirmDialog.DialogCode.Accepted

    @Slot(object, object)
    def _show(self, req, holder):
        try:
            holder.result = self._exec(req)
        finally:
            holder.event.set()
