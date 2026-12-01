from __future__ import annotations

import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import (QAbstractItemView, QCheckBox, QComboBox, QFileDialog, QGridLayout, QHBoxLayout,
                               QHeaderView, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMessageBox,
                               QPushButton, QScrollArea, QTableWidget, QTableWidgetItem, QTabWidget, QVBoxLayout,
                               QWidget)

from .. import sysmon
from ..paths import data_dir
from .widgets import apply_snapshot, card, muted
from .pages_chat import make_status_cards
from .workers import ProcessPoller


def title(text: str) -> QLabel:
    t = QLabel(text)
    t.setProperty("title", True)
    return t


def page_layout(w: QWidget) -> QVBoxLayout:
    lay = QVBoxLayout(w)
    lay.setContentsMargins(24, 18, 24, 18)
    lay.setSpacing(12)
    return lay


class SystemPage(QWidget):
    def __init__(self, poller):
        super().__init__()
        lay = page_layout(self)
        lay.addWidget(title("Sistem"))
        grid = QGridLayout()
        grid.setSpacing(12)
        self.cards = make_status_cards()
        for i, c in enumerate(self.cards.values()):
            grid.addWidget(c, i // 2, i % 2)
        lay.addLayout(grid)
        lay.addWidget(muted("Bellek kullanımına göre en büyük işlemler"))
        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(["İşlem", "PID", "Bellek"])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionMode(QAbstractItemView.NoSelection)
        lay.addWidget(self.table, 1)
        self.disks = muted("")
        lay.addWidget(self.disks)
        poller.ready.connect(self._snap)
        self.pp = ProcessPoller()
        self.pp.ready.connect(self._procs)
        self._t = QTimer(self)
        self._t.setInterval(4000)
        self._t.timeout.connect(self.pp.poll)

    def showEvent(self, e):
        super().showEvent(e)
        self.pp.poll()
        self._t.start()

    def hideEvent(self, e):
        super().hideEvent(e)
        self._t.stop()

    def _snap(self, s):
        if self.isVisible():
            apply_snapshot(self.cards, s)
            self.disks.setText("   ".join(f"{d['mount']} %{d['percent']:.0f}" for d in s["disks"]))

    def _procs(self, rows):
        self.table.setRowCount(len(rows))
        for i, r in enumerate(rows):
            for j, v in enumerate((r["name"], str(r["pid"]), sysmon.gb(r["rss"]))):
                self.table.setItem(i, j, QTableWidgetItem(v))


class HistoryPage(QWidget):
    openConversation = Signal(int)

    def __init__(self, state):
        super().__init__()
        self.state = state
        lay = page_layout(self)
        lay.addWidget(title("Geçmiş"))
        self.tabs = QTabWidget()
        lay.addWidget(self.tabs, 1)

        # sohbetler
        w1 = QWidget()
        l1 = QVBoxLayout(w1)
        self.q1 = QLineEdit()
        self.q1.setPlaceholderText("Sohbetlerde ara…")
        self.q1.textChanged.connect(self.refresh_chats)
        self.chats = QListWidget()
        self.chats.itemDoubleClicked.connect(self._open)
        r1 = QHBoxLayout()
        b_open = QPushButton("Aç")
        b_open.setProperty("primary", True)
        b_open.clicked.connect(lambda: self._open(self.chats.currentItem()))
        b_del = QPushButton("Sohbeti sil")
        b_del.clicked.connect(self._delete)
        r1.addStretch(1)
        r1.addWidget(b_del)
        r1.addWidget(b_open)
        l1.addWidget(self.q1)
        l1.addWidget(self.chats, 1)
        l1.addLayout(r1)
        self.tabs.addTab(w1, "Sohbetler")

        # işlemler
        w2 = QWidget()
        l2 = QVBoxLayout(w2)
        self.q2 = QLineEdit()
        self.q2.setPlaceholderText("İşlemlerde ara…")
        self.q2.textChanged.connect(self.refresh_actions)
        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["Zaman", "İşlem", "Durum", "Sonuç"])
        h = self.table.horizontalHeader()
        h.setSectionResizeMode(3, QHeaderView.Stretch)
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setWordWrap(False)
        r2 = QHBoxLayout()
        b_clear = QPushButton("İşlem geçmişini temizle")
        b_clear.clicked.connect(self._clear)
        r2.addStretch(1)
        r2.addWidget(b_clear)
        l2.addWidget(self.q2)
        l2.addWidget(self.table, 1)
        l2.addLayout(r2)
        self.tabs.addTab(w2, "İşlemler")

    def showEvent(self, e):
        super().showEvent(e)
        self.refresh_chats()
        self.refresh_actions()

    def refresh_chats(self):
        self.chats.clear()
        q = self.q1.text().strip()
        if q:
            seen = set()
            for m in self.state.db.search_messages(q):
                if m["conv_id"] in seen:
                    continue
                seen.add(m["conv_id"])
                self._add_chat(m["conv_id"], f"{m['title']}  —  …{m['content'][:60]}")
        else:
            for c in self.state.db.list_conversations():
                self._add_chat(c["id"], f"{c['title']}   ·   {datetime.fromtimestamp(c['created']):%d.%m.%Y %H:%M}")

    def _add_chat(self, cid: int, text: str):
        it = QListWidgetItem(text)
        it.setData(Qt.UserRole, cid)
        self.chats.addItem(it)

    def _open(self, item):
        if item:
            self.openConversation.emit(item.data(Qt.UserRole))

    def _delete(self):
        it = self.chats.currentItem()
        if it and QMessageBox.question(self, "Sohbeti sil", "Bu sohbet kalıcı olarak silinsin mi?") == QMessageBox.Yes:
            cid = it.data(Qt.UserRole)
            self.state.db.delete_conversation(cid)
            if self.state.conv_id == cid:
                self.state.new_conversation()
            self.refresh_chats()

    def refresh_actions(self):
        rows = self.state.db.list_history(300, self.q2.text().strip())
        self.table.setRowCount(len(rows))
        for i, r in enumerate(rows):
            vals = (datetime.fromtimestamp(r["ts"]).strftime("%d.%m %H:%M:%S"), r["action"],
                    "✓" if r["ok"] else "✗", r["message"].replace("\n", " ")[:200])
            for j, v in enumerate(vals):
                self.table.setItem(i, j, QTableWidgetItem(v))
        self.table.resizeColumnsToContents()

    def _clear(self):
        if QMessageBox.question(self, "Temizle", "İşlem geçmişi silinsin mi?") == QMessageBox.Yes:
            self.state.db.clear_history()
            self.refresh_actions()


class SettingsPage(QScrollArea):
    themeChanged = Signal(str)
    changed = Signal()

    def __init__(self, state):
        super().__init__()
        self.state = state
        self.setWidgetResizable(True)
        host = QWidget()
        self.col = page_layout(host)
        self.col.addWidget(title("Ayarlar"))
        self.setWidget(host)
        self._build_general()
        self._build_apps()
        self._build_data()
        self.col.addStretch(1)

    def section(self, name: str) -> QVBoxLayout:
        c = card()
        lay = QVBoxLayout(c)
        lay.setContentsMargins(16, 14, 16, 14)
        lay.setSpacing(10)
        h = QLabel(name)
        h.setStyleSheet("font-weight: 600; font-size: 11.5pt;")
        lay.addWidget(h)
        self.col.addWidget(c)
        return lay

    def check(self, lay, text: str, key: str, tip: str = "") -> QCheckBox:
        cb = QCheckBox(text)
        cb.setChecked(bool(self.state.settings.get(key)))
        cb.toggled.connect(lambda v: (self.state.settings.set(key, v), self.changed.emit()))
        if tip:
            cb.setToolTip(tip)
        lay.addWidget(cb)
        return cb

    def _build_general(self):
        lay = self.section("Genel")
        row = QHBoxLayout()
        row.addWidget(QLabel("Tema"))
        self.theme = QComboBox()
        self.theme.addItem("Koyu", "dark")
        self.theme.addItem("Açık", "light")
        self.theme.setCurrentIndex(0 if self.state.settings.get("theme") == "dark" else 1)
        self.theme.currentIndexChanged.connect(self._theme)
        row.addWidget(self.theme)
        row.addStretch(1)
        lay.addLayout(row)
        self.check(lay, "Pencereyi kapatınca sistem tepsisine küçült", "minimize_to_tray")
        self.check(lay, "Tüm işlemlerde onay iste (güvenli işlemler dahil)", "confirm_all")
        self.check(lay, "Küçültülmüş olarak başlat", "start_minimized")

    def _theme(self):
        v = self.theme.currentData()
        self.state.settings.set("theme", v)
        self.themeChanged.emit(v)

    def _build_apps(self):
        lay = self.section("Özel uygulamalar")
        lay.addWidget(muted("Komutlarda adıyla açılabilecek programlar. Örn: ad = Oyunum, yol = D:\\Oyunlar\\oyun.exe"))
        self.apps = QTableWidget(0, 2)
        self.apps.setHorizontalHeaderLabels(["Ad", "Yol"])
        self.apps.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.apps.verticalHeader().setVisible(False)
        self.apps.setMinimumHeight(140)
        lay.addWidget(self.apps)
        for k, v in (self.state.settings.get("custom_apps") or {}).items():
            self._app_row(k, v)
        row = QHBoxLayout()
        add = QPushButton("Program ekle…")
        add.clicked.connect(self._add_app)
        rm = QPushButton("Seçiliyi kaldır")
        rm.clicked.connect(self._rm_app)
        row.addWidget(add)
        row.addWidget(rm)
        row.addStretch(1)
        lay.addLayout(row)

    def _app_row(self, name, path):
        r = self.apps.rowCount()
        self.apps.insertRow(r)
        self.apps.setItem(r, 0, QTableWidgetItem(name))
        self.apps.setItem(r, 1, QTableWidgetItem(path))

    def _add_app(self):
        path, _ = QFileDialog.getOpenFileName(self, "Program seç")
        if path:
            self._app_row(Path(path).stem, path)
            self._save_apps()

    def _rm_app(self):
        r = self.apps.currentRow()
        if r >= 0:
            self.apps.removeRow(r)
            self._save_apps()

    def _save_apps(self):
        d = {}
        for r in range(self.apps.rowCount()):
            n, p = self.apps.item(r, 0), self.apps.item(r, 1)
            if n and p and n.text().strip() and p.text().strip():
                d[n.text().strip()] = p.text().strip()
        self.state.settings.set("custom_apps", d)

    def _build_data(self):
        lay = self.section("Veri ve gizlilik")
        lay.addWidget(muted(f"Veriler yalnızca bu bilgisayarda tutulur:\n{data_dir()}"))
        lay.addWidget(muted("API anahtarları işletim sistemi anahtarlığında (Windows Kimlik Bilgisi Yöneticisi) saklanır."))
        b = QPushButton("Veri klasörünü aç")
        b.clicked.connect(self._open_data)
        lay.addWidget(b, 0, Qt.AlignLeft)

    def _open_data(self):
        p = str(data_dir())
        if sys.platform == "win32":
            os.startfile(p)  # noqa: S606
        else:
            subprocess.Popen(["xdg-open", p])

    def hideEvent(self, e):
        super().hideEvent(e)
        self._save_apps()
