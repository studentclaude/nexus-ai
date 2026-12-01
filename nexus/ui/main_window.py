from __future__ import annotations

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QIcon, QKeySequence, QShortcut
from PySide6.QtWidgets import (QApplication, QHBoxLayout, QLabel, QMainWindow, QPushButton, QStackedWidget,
                               QSystemTrayIcon, QVBoxLayout, QWidget, QMenu)

from .. import killswitch
from . import icons
from .. import voice
from .bridge import ConfirmBridge
from .hotkeys import GlobalHotkeys
from ..core import scheduler
from .pages_auto import AutomationsPage, RemindersPage
from .pages_chat import ChatPage
from .pages_other import HistoryPage, SettingsPage, SystemPage
from .theme import build_qss, palette
from .workers import StatusPoller

NAV_W = 208


class MainWindow(QMainWindow):
    def __init__(self, state):
        super().__init__()
        self.state = state
        self.setWindowTitle("NEXUS AI")
        self.resize(1180, 760)
        self.setMinimumSize(760, 520)
        self._quitting = False
        self.bridge = ConfirmBridge(lambda: self if self.isVisible() else None)
        state.ctx.confirm = self.bridge.ask
        self.poller = StatusPoller(state.settings.get("status_poll_ms", 2000))

        root = QWidget()
        h = QHBoxLayout(root)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(0)
        self.setCentralWidget(root)

        side = QWidget()
        side.setObjectName("sidebar")
        side.setFixedWidth(NAV_W)
        sl = QVBoxLayout(side)
        sl.setContentsMargins(12, 16, 12, 14)
        sl.setSpacing(4)
        logo = QLabel('NEXUS <span style="color:#7760ED">AI</span>')
        logo.setObjectName("logo")
        logo.setContentsMargins(8, 0, 0, 14)
        sl.addWidget(logo)

        self.stack = QStackedWidget()
        self.chat = ChatPage(state, self.poller)
        self.system = SystemPage(self.poller)
        self.history = HistoryPage(state)
        self.auto = AutomationsPage(state)
        self.reminders = RemindersPage(state)
        self.settings_page = SettingsPage(state)
        self.pages = [("chat", "Sohbet", self.chat), ("system", "Sistem", self.system),
                      ("zap", "Otomasyon", self.auto), ("bell", "Hatırlatıcılar", self.reminders),
                      ("history", "Geçmiş", self.history), ("settings", "Ayarlar", self.settings_page)]
        self.nav: list[tuple[QPushButton, str]] = []
        for i, (ic, label, page) in enumerate(self.pages):
            self.stack.addWidget(page)
            b = QPushButton("  " + label)
            b.setProperty("nav", True)
            b.setCheckable(True)
            b.setAutoExclusive(True)
            b.setIconSize(b.iconSize().expandedTo(b.iconSize()))
            b.clicked.connect(lambda _=False, k=i: self.goto(k))
            sl.addWidget(b)
            self.nav.append((b, ic))
        sl.addStretch(1)
        self.stop_btn = QPushButton("  Acil Durdur")
        self.stop_btn.setProperty("danger", True)
        self.stop_btn.setToolTip("Tüm otomasyonları ve fare/klavye kontrolünü anında durdurur")
        self.stop_btn.clicked.connect(self.toggle_stop)
        sl.addWidget(self.stop_btn)
        self.theme_btn = QPushButton("  Tema")
        self.theme_btn.setProperty("nav", True)
        self.theme_btn.clicked.connect(self.toggle_theme)
        sl.addWidget(self.theme_btn)
        h.addWidget(side)
        h.addWidget(self.stack, 1)

        self.history.openConversation.connect(self._open_conv)
        self.auto.posted.connect(self.chat.post_system)
        self.auto.runner.finished.connect(lambda n, r: self.notify("Otomasyon: " + n, r.message.splitlines()[0]))
        self._tick = QTimer(self)
        self._tick.setInterval(15000)
        self._tick.timeout.connect(self.tick)
        self._tick.start()
        QTimer.singleShot(2000, self.tick)
        self.settings_page.themeChanged.connect(self.apply_theme)
        self.settings_page.changed.connect(self.chat.refresh_chip)
        killswitch.on_change(lambda _s: self._stop_changed())

        self._shortcuts()
        self.settings_page.shortcutsChanged.connect(self.rebind)
        self.hotkeys = GlobalHotkeys()
        self.hotkeys.toggle.connect(self.toggle_visible)
        self.hotkeys.stop.connect(self.emergency_stop)
        self.rebind()
        self._tray()
        self.apply_theme(state.settings.get("theme"))
        self.nav[0][0].setChecked(True)
        self.chat.input.setFocus()
        self.poller.start()

    # --- gezinme ve tema ---
    def goto(self, i: int):
        self.stack.setCurrentIndex(i)
        self.nav[i][0].setChecked(True)

    def _open_conv(self, cid: int):
        self.chat.load_conversation(cid)
        self.goto(0)

    def apply_theme(self, name: str):
        c = palette(name)
        QApplication.instance().setStyleSheet(build_qss(name))
        for b, ic in self.nav:
            icn = QIcon()
            icn.addPixmap(icons.pixmap(ic, c["muted"], 20), QIcon.Normal, QIcon.Off)
            icn.addPixmap(icons.pixmap(ic, c["accent"], 20), QIcon.Normal, QIcon.On)
            b.setIcon(icn)
        self.stop_btn.setIcon(icons.icon("stop", c["danger"], 18))
        self.theme_btn.setIcon(icons.icon("sun" if name == "dark" else "moon", c["muted"], 18))
        self.theme_btn.setText("  Açık tema" if name == "dark" else "  Koyu tema")
        self.chat.apply_theme(name)
        self._stop_changed()
        self.setWindowIcon(icons.icon("logo", c["accent"], 32))
        if hasattr(self, "tray"):
            self.tray.setIcon(self.windowIcon())

    def toggle_theme(self):
        new = "light" if self.state.settings.get("theme") == "dark" else "dark"
        self.state.settings.set("theme", new)
        self.settings_page.theme.blockSignals(True)
        self.settings_page.theme.setCurrentIndex(0 if new == "dark" else 1)
        self.settings_page.theme.blockSignals(False)
        self.apply_theme(new)

    # --- acil durdurma ---
    def toggle_stop(self):
        if killswitch.is_tripped():
            killswitch.reset()
            self.chat.post_system("Acil durdurma kaldırıldı.")
        else:
            self.emergency_stop()

    def emergency_stop(self):
        killswitch.trip()
        voice.stop_speaking()
        self.chat.post_system("⛔ Acil durdurma etkin: otomasyonlar ve fare/klavye kontrolü durduruldu.")

    def _stop_changed(self):
        tripped = killswitch.is_tripped()
        c = palette(self.state.settings.get("theme"))
        if tripped:
            self.stop_btn.setText("  Yeniden etkinleştir")
            self.stop_btn.setIcon(icons.icon("play", c["danger"], 18))
        else:
            self.stop_btn.setText("  Acil Durdur")
            self.stop_btn.setIcon(icons.icon("stop", c["danger"], 18))

    # --- kısayollar ---
    def _shortcuts(self):
        sc = self.state.settings.get("shortcuts") or {}
        self._sc: dict[str, QShortcut] = {}

        def bind(key, fn):
            s = QShortcut(QKeySequence(sc.get(key, "")), self)
            s.setContext(Qt.ApplicationShortcut)
            s.activated.connect(fn)
            self._sc[key] = s
        bind("focus_input", lambda: (self.goto(0), self.chat.input.setFocus()))
        bind("new_chat", self.chat.new_chat)
        bind("emergency_stop", self.emergency_stop)
        bind("voice", self.chat.toggle_voice)
        for i in range(len(self.pages)):
            s = QShortcut(QKeySequence(f"Ctrl+{i + 1}"), self)
            s.activated.connect(lambda k=i: self.goto(k))

    def tick(self):
        """Hatırlatıcı ve zamanlanmış otomasyonları kontrol eder (15 sn'de bir, ucuz SQLite sorgusu)."""
        for ev in scheduler.tick(self.state.db):
            if ev.kind == "reminder":
                txt = ev.row["text"] + (" (kaçırıldı)" if ev.missed else "")
                self.chat.post_system(f"⏰ Hatırlatma: {txt}")
                self.notify("Hatırlatma", txt)
                self.reminders.refresh()
            else:
                self.auto.start(ev.row["name"], ev.row["steps"])
                self.auto.refresh()

    def rebind(self):
        sc = self.state.settings.get("shortcuts") or {}
        for k, s in self._sc.items():
            s.setKey(QKeySequence(sc.get(k, "")))
        if self.state.settings.get("global_hotkeys") and sc.get("global_toggle") and sc.get("global_stop"):
            self.hotkeys.start(sc["global_toggle"], sc["global_stop"])
        else:
            self.hotkeys.stop_listening()

    # --- sistem tepsisi ---
    def _tray(self):
        self.tray = QSystemTrayIcon(self)
        if not QSystemTrayIcon.isSystemTrayAvailable():
            return
        m = QMenu()
        m.addAction("Göster / Gizle", self.toggle_visible)
        m.addAction("Acil Durdur", self.emergency_stop)
        m.addSeparator()
        m.addAction("Çıkış", self.quit)
        self.tray.setContextMenu(m)
        self.tray.setToolTip("NEXUS AI")
        self.tray.activated.connect(lambda r: self.toggle_visible() if r == QSystemTrayIcon.Trigger else None)
        self.tray.show()

    def toggle_visible(self):
        if self.isVisible() and not self.isMinimized():
            self.hide()
        else:
            self.showNormal()
            self.raise_()
            self.activateWindow()

    def notify(self, title: str, msg: str):
        if self.tray.isVisible():
            self.tray.showMessage(title, msg, QSystemTrayIcon.Information, 8000)

    def quit(self):
        self._quitting = True
        self.close()
        QApplication.quit()

    def closeEvent(self, e):
        if (not self._quitting and self.state.settings.get("minimize_to_tray")
                and self.tray.isVisible()):
            e.ignore()
            self.hide()
            return
        self.poller.stop()
        self.hotkeys.stop_listening()
        super().closeEvent(e)

    def hideEvent(self, e):
        super().hideEvent(e)
        self.poller.stop()                      # tepsideyken CPU/GPU yoklaması yapma

    def showEvent(self, e):
        super().showEvent(e)
        self.poller.start()

    def changeEvent(self, e):
        super().changeEvent(e)
        if hasattr(self, "poller"):
            (self.poller.stop if self.isMinimized() else self.poller.start)()
