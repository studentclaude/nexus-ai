from __future__ import annotations

import logging
import sys

from PySide6.QtCore import QLockFile
from PySide6.QtWidgets import QApplication, QMessageBox

from .paths import data_dir
from .state import AppState, setup_logging


def main(argv=None) -> int:
    setup_logging()
    app = QApplication(argv or sys.argv)
    app.setApplicationName("NEXUS AI")
    app.setQuitOnLastWindowClosed(False)

    lock = QLockFile(str(data_dir() / "nexus.lock"))
    lock.setStaleLockTime(0)
    if not lock.tryLock(100):
        QMessageBox.information(None, "NEXUS AI", "NEXUS AI zaten çalışıyor (sistem tepsisine bak).")
        return 0

    def hook(et, ev, tb):
        logging.getLogger("nexus").error("Yakalanmamış hata", exc_info=(et, ev, tb))
    sys.excepthook = hook

    from .ui.main_window import MainWindow
    state = AppState()
    win = MainWindow(state)
    if not state.settings.get("start_minimized"):
        win.show()
    code = app.exec()
    lock.unlock()
    return code
