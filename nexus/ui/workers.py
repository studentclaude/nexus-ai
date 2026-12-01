from __future__ import annotations

import threading

from PySide6.QtCore import QObject, QThread, QTimer, Signal

from .. import sysmon


class CommandWorker(QThread):
    token = Signal(str)
    done = Signal(object)

    def __init__(self, assistant, text: str, conv_id: int):
        super().__init__()
        self.assistant, self.text, self.conv_id = assistant, text, conv_id

    def run(self):
        reply = self.assistant.handle(self.text, self.conv_id, on_token=self.token.emit)
        self.done.emit(reply)


class StatusPoller(QObject):
    """Sistem ölçümlerini arka planda toplar; pencere gizliyken durur."""
    ready = Signal(dict)

    def __init__(self, interval_ms: int = 2000):
        super().__init__()
        self._busy = False
        self._t = QTimer(self)
        self._t.setInterval(interval_ms)
        self._t.timeout.connect(self.poll)

    def set_interval(self, ms: int) -> None:
        self._t.setInterval(max(1000, ms))

    def start(self):
        if not self._t.isActive():
            self.poll()
            self._t.start()

    def stop(self):
        self._t.stop()

    def poll(self):
        if self._busy:
            return
        self._busy = True

        def work():
            try:
                self.ready.emit(sysmon.snapshot())
            finally:
                self._busy = False
        threading.Thread(target=work, daemon=True).start()


class ProcessPoller(QObject):
    ready = Signal(list)

    def poll(self):
        threading.Thread(target=lambda: self.ready.emit(sysmon.top_processes()), daemon=True).start()
