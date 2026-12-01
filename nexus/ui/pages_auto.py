from __future__ import annotations

import threading
from datetime import datetime

from PySide6.QtCore import QObject, Qt, QTime, Signal
from PySide6.QtWidgets import (QAbstractItemView, QComboBox, QDialog, QFormLayout, QHBoxLayout, QHeaderView, QLabel,
                               QLineEdit, QListWidget, QMessageBox, QPushButton, QSpinBox, QTableWidget,
                               QTableWidgetItem, QTabWidget, QTimeEdit, QVBoxLayout, QWidget)

from ..actions import registry
from ..actions.workspace import KIND_PARAM
from ..core.automation import FORBIDDEN, describe_step, run_steps
from ..core.scheduler import parse_schedule, schedule_label
from .pages_other import page_layout, title
from .widgets import muted


class AutomationRunner(QObject):
    finished = Signal(str, object)

    def __init__(self, ctx):
        super().__init__()
        self.ctx = ctx

    def run(self, name: str, steps: list):
        def work():
            try:
                res = run_steps(steps, self.ctx, name)
            except Exception as e:
                from ..actions.registry import ActionResult
                res = ActionResult(False, f"Otomasyon hatası: {e}")
            self.finished.emit(name, res)
        threading.Thread(target=work, daemon=True).start()


class StepDialog(QDialog):
    """Seçilen işlemin parametre şemasından dinamik form üretir."""

    def __init__(self, parent=None, kinds=None, step=None):
        super().__init__(parent)
        self.setWindowTitle("Adım")
        self.setMinimumWidth(420)
        self.kinds = kinds or [a for a in registry.all_actions() if a.name not in FORBIDDEN
                               and all(p.type != "json" for p in a.params)]
        lay = QVBoxLayout(self)
        self.combo = QComboBox()
        for a in self.kinds:
            self.combo.addItem(f"{a.title}", a.name)
        self.desc = muted("")
        self.desc.setWordWrap(True)
        self.form = QFormLayout()
        self.fields: dict[str, QWidget] = {}
        lay.addWidget(self.combo)
        lay.addWidget(self.desc)
        lay.addLayout(self.form)
        self.err = QLabel("")
        self.err.setStyleSheet("color: #E5484D;")
        lay.addWidget(self.err)
        row = QHBoxLayout()
        row.addStretch(1)
        no, ok = QPushButton("İptal"), QPushButton("Tamam")
        ok.setProperty("primary", True)
        no.clicked.connect(self.reject)
        ok.clicked.connect(self._ok)
        row.addWidget(no)
        row.addWidget(ok)
        lay.addLayout(row)
        self.combo.currentIndexChanged.connect(self._rebuild)
        self.result_step = None
        if step:
            self.combo.setCurrentIndex(max(0, self.combo.findData(step["action"])))
        self._rebuild()
        if step:
            for k, v in step["params"].items():
                w = self.fields.get(k)
                if isinstance(w, QLineEdit):
                    w.setText(";".join(v) if isinstance(v, list) else str(v))
                elif isinstance(w, QComboBox):
                    w.setCurrentText(str(v))

    def _rebuild(self):
        while self.form.rowCount():
            self.form.removeRow(0)
        self.fields.clear()
        a = registry.get(self.combo.currentData())
        self.desc.setText(a.desc)
        for p in a.params:
            if p.choices:
                w = QComboBox()
                w.addItems([str(c) for c in p.choices])
                if p.default is not None:
                    w.setCurrentText(str(p.default))
            else:
                w = QLineEdit()
                w.setPlaceholderText((p.desc or p.type) + ("" if p.required else " (isteğe bağlı)") +
                                     (" — ';' ile ayır" if p.type == "list" else ""))
            self.fields[p.name] = w
            self.form.addRow(p.name + ("*" if p.required else ""), w)

    def _ok(self):
        a = registry.get(self.combo.currentData())
        params = {}
        for k, w in self.fields.items():
            v = w.currentText() if isinstance(w, QComboBox) else w.text().strip()
            if v != "":
                params[k] = v
        try:
            registry.validate(a, params)
        except (ValueError, TypeError) as e:
            self.err.setText(str(e))
            return
        self.result_step = {"action": a.name, "params": params}
        self.accept()


class AutomationDialog(QDialog):
    def __init__(self, parent=None, existing=None):
        super().__init__(parent)
        self.setWindowTitle("Otomasyon")
        self.setMinimumSize(520, 460)
        self.steps: list[dict] = list(existing["steps"]) if existing else []
        lay = QVBoxLayout(self)
        self.name = QLineEdit(existing["name"] if existing else "")
        self.name.setPlaceholderText("Otomasyon adı")
        if existing:
            self.name.setReadOnly(True)
        lay.addWidget(self.name)
        row = QHBoxLayout()
        self.mode = QComboBox()
        self.mode.addItems(["Manuel", "Her gün", "Her N dakikada"])
        self.time = QTimeEdit(QTime(9, 0))
        self.mins = QSpinBox()
        self.mins.setRange(1, 1440)
        self.mins.setValue(30)
        row.addWidget(QLabel("Zamanlama"))
        row.addWidget(self.mode)
        row.addWidget(self.time)
        row.addWidget(self.mins)
        row.addStretch(1)
        lay.addLayout(row)
        self.mode.currentIndexChanged.connect(self._mode)
        if existing:
            p = parse_schedule(existing["schedule"])
            if p and p[0] == "daily":
                self.mode.setCurrentIndex(1)
                self.time.setTime(QTime(p[1], p[2]))
            elif p:
                self.mode.setCurrentIndex(2)
                self.mins.setValue(p[1])
        self._mode()
        lay.addWidget(QLabel("Adımlar (sırayla çalışır; riskli adımlar için çalışırken tek seferde onay istenir)"))
        self.list = QListWidget()
        lay.addWidget(self.list, 1)
        r2 = QHBoxLayout()
        for txt, fn in (("Adım ekle", self._add), ("Düzenle", self._edit), ("Yukarı", lambda: self._move(-1)),
                        ("Aşağı", lambda: self._move(1)), ("Sil", self._del)):
            b = QPushButton(txt)
            b.clicked.connect(fn)
            r2.addWidget(b)
        lay.addLayout(r2)
        self.err = QLabel("")
        self.err.setStyleSheet("color: #E5484D;")
        lay.addWidget(self.err)
        r3 = QHBoxLayout()
        r3.addStretch(1)
        no, ok = QPushButton("İptal"), QPushButton("Kaydet")
        ok.setProperty("primary", True)
        no.clicked.connect(self.reject)
        ok.clicked.connect(self._save)
        r3.addWidget(no)
        r3.addWidget(ok)
        lay.addLayout(r3)
        self._refresh()

    def _mode(self):
        i = self.mode.currentIndex()
        self.time.setVisible(i == 1)
        self.mins.setVisible(i == 2)

    def schedule(self) -> str:
        i = self.mode.currentIndex()
        return "" if i == 0 else f"daily {self.time.time().toString('HH:mm')}" if i == 1 else f"every {self.mins.value()}"

    def _refresh(self):
        self.list.clear()
        for i, s in enumerate(self.steps, 1):
            self.list.addItem(f"{i}. {describe_step(s)}")

    def _add(self):
        d = StepDialog(self)
        if d.exec() and d.result_step:
            self.steps.append(d.result_step)
            self._refresh()

    def _edit(self):
        i = self.list.currentRow()
        if i >= 0:
            d = StepDialog(self, step=self.steps[i])
            if d.exec() and d.result_step:
                self.steps[i] = d.result_step
                self._refresh()

    def _move(self, d):
        i = self.list.currentRow()
        j = i + d
        if i >= 0 and 0 <= j < len(self.steps):
            self.steps[i], self.steps[j] = self.steps[j], self.steps[i]
            self._refresh()
            self.list.setCurrentRow(j)

    def _del(self):
        i = self.list.currentRow()
        if i >= 0:
            self.steps.pop(i)
            self._refresh()

    def _save(self):
        if not self.name.text().strip():
            self.err.setText("Ad gerekli.")
        elif not self.steps:
            self.err.setText("En az bir adım ekle.")
        else:
            self.accept()


class RemindersPage(QWidget):
    def __init__(self, state):
        super().__init__()
        self.state = state
        lay = page_layout(self)
        lay.addWidget(title("Hatırlatıcılar"))
        row = QHBoxLayout()
        self.text = QLineEdit()
        self.text.setPlaceholderText("Ne hatırlatılsın?")
        self.when = QLineEdit()
        self.when.setPlaceholderText("Ne zaman? (10 dakika sonra · yarın 15:00 · her sabah 09:00)")
        add = QPushButton("Ekle")
        add.setProperty("primary", True)
        add.clicked.connect(self._add)
        row.addWidget(self.text, 2)
        row.addWidget(self.when, 3)
        row.addWidget(add)
        lay.addLayout(row)
        self.msg = muted("")
        lay.addWidget(self.msg)
        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(["Zaman", "Hatırlatıcı", "Tekrar"])
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        lay.addWidget(self.table, 1)
        d = QPushButton("Seçiliyi sil")
        d.clicked.connect(self._del)
        lay.addWidget(d, 0, Qt.AlignRight)

    def showEvent(self, e):
        super().showEvent(e)
        self.refresh()

    def refresh(self):
        rows = self.state.db.list_reminders()
        self.table.setRowCount(len(rows))
        for i, r in enumerate(rows):
            vals = (datetime.fromtimestamp(r["due"]).strftime("%d.%m.%Y %H:%M"), r["text"],
                    {"daily": "Her gün", "weekly": "Her hafta"}.get(r["repeat"], "—"))
            for j, v in enumerate(vals):
                it = QTableWidgetItem(v)
                it.setData(Qt.UserRole, r["id"])
                self.table.setItem(i, j, it)

    def _add(self):
        if not self.text.text().strip() or not self.when.text().strip():
            self.msg.setText("Metin ve zaman gerekli.")
            return
        res = registry.execute("set_reminder", {"text": self.text.text(), "when": self.when.text()}, self.state.ctx, "arayüz")
        self.msg.setText(res.message)
        if res.ok:
            self.text.clear()
            self.when.clear()
            self.refresh()

    def _del(self):
        r = self.table.currentRow()
        if r >= 0:
            self.state.db.delete_reminder(self.table.item(r, 0).data(Qt.UserRole))
            self.refresh()


class AutomationsPage(QWidget):
    posted = Signal(str)

    def __init__(self, state):
        super().__init__()
        self.state = state
        self.runner = AutomationRunner(state.ctx)
        self.runner.finished.connect(self._finished)
        lay = page_layout(self)
        lay.addWidget(title("Otomasyon"))
        tabs = QTabWidget()
        lay.addWidget(tabs, 1)

        w1 = QWidget()
        l1 = QVBoxLayout(w1)
        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["Ad", "Zamanlama", "Adım", "Durum"])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        l1.addWidget(self.table, 1)
        self.status = muted("Acil durdurma düğmesi çalışan otomasyonu anında keser.")
        l1.addWidget(self.status)
        r = QHBoxLayout()
        for txt, fn, prim in (("Yeni", self._new, False), ("Düzenle", self._edit, False), ("Aç/Kapat", self._toggle, False),
                              ("Sil", self._delete, False), ("Çalıştır", self._run, True)):
            b = QPushButton(txt)
            b.setProperty("primary", prim)
            b.clicked.connect(fn)
            r.addWidget(b)
        r.insertStretch(0, 1)
        l1.addLayout(r)
        tabs.addTab(w1, "Otomasyonlar")

        w2 = QWidget()
        l2 = QVBoxLayout(w2)
        l2.addWidget(muted("Çalışma ortamı: tek komutla birlikte açılan program, klasör, site ve dosyalar."))
        self.ws = QListWidget()
        l2.addWidget(self.ws, 1)
        r2 = QHBoxLayout()
        r2.addStretch(1)
        for txt, fn, prim in (("Yeni", self._ws_new, False), ("Düzenle", self._ws_edit, False),
                              ("Sil", self._ws_del, False), ("Aç", self._ws_open, True)):
            b = QPushButton(txt)
            b.setProperty("primary", prim)
            b.clicked.connect(fn)
            r2.addWidget(b)
        l2.addLayout(r2)
        tabs.addTab(w2, "Çalışma ortamları")

    def showEvent(self, e):
        super().showEvent(e)
        self.refresh()

    def refresh(self):
        rows = self.state.db.list_automations()
        self.table.setRowCount(len(rows))
        for i, a in enumerate(rows):
            for j, v in enumerate((a["name"], schedule_label(a["schedule"]), str(len(a["steps"])),
                                   "Açık" if a["enabled"] else "Kapalı")):
                self.table.setItem(i, j, QTableWidgetItem(v))
        self.ws.clear()
        for w in self.state.db.list_workspaces():
            self.ws.addItem(f"{w['name']}  —  {len(w['items'])} öğe")

    def _sel(self):
        r = self.table.currentRow()
        return self.state.db.get_automation(self.table.item(r, 0).text()) if r >= 0 else None

    def _new(self):
        self._dialog(None)

    def _edit(self):
        a = self._sel()
        if a:
            self._dialog(a)

    def _dialog(self, a):
        d = AutomationDialog(self, a)
        if d.exec():
            from ..core.automation import validate_steps
            try:
                steps = validate_steps(d.steps)
            except ValueError as e:
                QMessageBox.warning(self, "Geçersiz", str(e))
                return
            self.state.db.save_automation(d.name.text().strip(), steps, d.schedule(), True)
            self.refresh()

    def _toggle(self):
        a = self._sel()
        if a:
            self.state.db.set_automation_enabled(a["name"], not a["enabled"])
            self.refresh()

    def _delete(self):
        a = self._sel()
        if a and QMessageBox.question(self, "Sil", f"“{a['name']}” silinsin mi?") == QMessageBox.Yes:
            self.state.db.delete_automation(a["name"])
            self.refresh()

    def _run(self):
        a = self._sel()
        if a:
            self.start(a["name"], a["steps"])

    def start(self, name, steps):
        self.status.setText(f"“{name}” çalışıyor…")
        self.runner.run(name, steps)

    def _finished(self, name, res):
        self.status.setText(("✓ " if res.ok else "✗ ") + res.message.splitlines()[0])
        self.posted.emit(res.message)

    # --- çalışma ortamları ---
    def _ws_name(self):
        it = self.ws.currentItem()
        return it.text().split("  —  ")[0] if it else None

    def _ws_new(self):
        self._ws_dialog(None)

    def _ws_edit(self):
        n = self._ws_name()
        if n:
            self._ws_dialog(self.state.db.get_workspace(n))

    def _ws_del(self):
        n = self._ws_name()
        if n and QMessageBox.question(self, "Sil", f"“{n}” silinsin mi?") == QMessageBox.Yes:
            self.state.db.delete_workspace(n)
            self.refresh()

    def _ws_open(self):
        n = self._ws_name()
        if n:
            self.posted.emit(registry.execute("open_workspace", {"name": n}, self.state.ctx, "arayüz").message)

    def _ws_dialog(self, ws):
        d = QDialog(self)
        d.setWindowTitle("Çalışma ortamı")
        d.setMinimumWidth(520)
        lay = QVBoxLayout(d)
        name = QLineEdit(ws["name"] if ws else "")
        name.setPlaceholderText("Ad (ör. İş, Ders, Oyun)")
        lay.addWidget(name)
        t = QTableWidget(0, 2)
        t.setHorizontalHeaderLabels(["Tür", "Değer (program adı, klasör/dosya yolu veya adres)"])
        t.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        lay.addWidget(t)
        kinds = [("Program", "open_app"), ("Klasör", "open_folder"), ("Site", "open_url"), ("Dosya", "open_file")]

        def add(kind="open_app", value=""):
            r = t.rowCount()
            t.insertRow(r)
            c = QComboBox()
            for lbl, k in kinds:
                c.addItem(lbl, k)
            c.setCurrentIndex(max(0, c.findData(kind)))
            t.setCellWidget(r, 0, c)
            t.setItem(r, 1, QTableWidgetItem(value))
        for it in (ws["items"] if ws else []):
            add(it["type"], it["value"])
        row = QHBoxLayout()
        a = QPushButton("Öğe ekle")
        a.clicked.connect(lambda: add())
        rm = QPushButton("Seçiliyi sil")
        rm.clicked.connect(lambda: t.removeRow(t.currentRow()) if t.currentRow() >= 0 else None)
        ok = QPushButton("Kaydet")
        ok.setProperty("primary", True)
        ok.clicked.connect(d.accept)
        row.addWidget(a)
        row.addWidget(rm)
        row.addStretch(1)
        row.addWidget(ok)
        lay.addLayout(row)
        if d.exec():
            items = []
            for r in range(t.rowCount()):
                v = t.item(r, 1).text().strip() if t.item(r, 1) else ""
                if v:
                    items.append({"type": t.cellWidget(r, 0).currentData(), "value": v})
            if name.text().strip() and items:
                self.state.db.save_workspace(name.text().strip(), items[:15])
                self.refresh()
