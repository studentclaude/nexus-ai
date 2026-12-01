"""Yeniden kullanılabilir arayüz bileşenleri."""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QFrame, QHBoxLayout, QLabel, QPlainTextEdit, QProgressBar, QScrollArea,
                               QSizePolicy, QVBoxLayout, QWidget)

from .. import sysmon


def card(parent=None) -> QFrame:
    f = QFrame(parent)
    f.setProperty("card", True)
    return f


def muted(text: str = "") -> QLabel:
    lb = QLabel(text)
    lb.setProperty("muted", True)
    return lb


class Bubble(QFrame):
    linkClicked = Signal(str)

    def __init__(self, role: str, text: str = ""):
        super().__init__()
        self.role = role
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setObjectName({"user": "bubbleUser", "assistant": "bubbleAi"}.get(role, "bubbleSys"))
        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 10, 14, 10) if role != "system" else lay.setContentsMargins(4, 2, 4, 2)
        self.label = QLabel()
        self.label.setWordWrap(True)
        self.label.setTextInteractionFlags(Qt.TextSelectableByMouse | Qt.LinksAccessibleByMouse)
        self.label.setOpenExternalLinks(False)           # harici bağlantılar kendiliğinden açılmaz
        self.label.setTextFormat(Qt.MarkdownText if role == "assistant" else Qt.PlainText)
        self.label.linkActivated.connect(self.linkClicked)
        lay.addWidget(self.label)
        self.set_text(text)

    def set_text(self, text: str) -> None:
        self.label.setText(text)


class ChatView(QScrollArea):
    linkClicked = Signal(str)

    def __init__(self):
        super().__init__()
        self.setWidgetResizable(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.inner = QWidget()
        self.col = QVBoxLayout(self.inner)
        self.col.setContentsMargins(20, 16, 20, 16)
        self.col.setSpacing(10)
        self.col.addStretch(1)
        self.setWidget(self.inner)
        self._bubbles: list[Bubble] = []
        self.verticalScrollBar().rangeChanged.connect(self._stick)
        self._stick_bottom = True

    def _stick(self, _min, mx):
        if self._stick_bottom:
            self.verticalScrollBar().setValue(mx)

    def add(self, role: str, text: str = "") -> Bubble:
        b = Bubble(role, text)
        b.linkClicked.connect(self.linkClicked)
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        b.setMaximumWidth(max(360, int(self.width() * 0.78)))
        if role == "user":
            row.addStretch(1)
            row.addWidget(b)
        elif role == "system":
            row.addStretch(1)
            row.addWidget(b)
            row.addStretch(1)
        else:
            row.addWidget(b)
            row.addStretch(1)
        self.col.insertLayout(self.col.count() - 1, row)
        self._bubbles.append(b)
        self._stick_bottom = True
        return b

    def clear(self) -> None:
        for b in self._bubbles:
            b.setParent(None)
            b.deleteLater()
        self._bubbles.clear()
        while self.col.count() > 1:
            it = self.col.takeAt(0)
            if it.layout():
                while it.layout().count():
                    it.layout().takeAt(0)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        for b in self._bubbles:
            b.setMaximumWidth(max(360, int(self.width() * 0.78)))


class InputBox(QPlainTextEdit):
    submitted = Signal()

    def __init__(self):
        super().__init__()
        self.setPlaceholderText("Bir komut yaz… (Enter: gönder, Shift+Enter: yeni satır)")
        self.setFixedHeight(46)
        self.setTabChangesFocus(True)
        self.textChanged.connect(self._fit)

    def _fit(self):
        h = int(self.document().size().height()) + 18
        self.setFixedHeight(max(46, min(h, 140)))

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key_Return, Qt.Key_Enter) and not (e.modifiers() & Qt.ShiftModifier):
            self.submitted.emit()
            return
        super().keyPressEvent(e)


class StatCard(QFrame):
    """Başlık + büyük yüzde + ince ilerleme çubuğu + alt metin."""

    def __init__(self, title: str):
        super().__init__()
        self.setProperty("card", True)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 12, 14, 12)
        lay.setSpacing(6)
        top = QHBoxLayout()
        self.title = muted(title)
        self.value = QLabel("—")
        self.value.setStyleSheet("font-size: 15pt; font-weight: 600; background: transparent;")
        top.addWidget(self.title)
        top.addStretch(1)
        top.addWidget(self.value)
        self.bar = QProgressBar()
        self.bar.setRange(0, 100)
        self.bar.setTextVisible(False)
        self.sub = muted("")
        self.sub.setWordWrap(True)
        lay.addLayout(top)
        lay.addWidget(self.bar)
        lay.addWidget(self.sub)

    def set(self, percent, sub: str = "") -> None:
        if percent is None:
            self.value.setText("—")
            self.bar.setValue(0)
        else:
            self.value.setText(f"%{percent:.0f}")
            self.bar.setValue(int(percent))
            lvl = "high" if percent >= 90 else "warn" if percent >= 75 else ""
            if self.bar.property("level") != lvl:
                self.bar.setProperty("level", lvl)
                self.bar.style().unpolish(self.bar)
                self.bar.style().polish(self.bar)
        self.sub.setText(sub)


def apply_snapshot(cards: dict[str, StatCard], s: dict) -> None:
    c, r = s["cpu"], s["ram"]
    cards["cpu"].set(c["percent"], f"{c['cores']} çekirdek" + (f" · {c['freq'] / 1000:.1f} GHz" if c.get("freq") else ""))
    cards["ram"].set(r["percent"], f"{sysmon.gb(r['used'])} / {sysmon.gb(r['total'])}")
    g = s.get("gpu")
    if g:
        mem = f"VRAM {g['mem_used']:.0f}/{g['mem_total']:.0f} MB" if g.get("mem_total") else ""
        tmp = f" · {g['temp']:.0f}°C" if g.get("temp") is not None else ""
        cards["gpu"].set(g["util"], f"{g['name']}\n{mem}{tmp}")
    else:
        cards["gpu"].set(None, "NVIDIA GPU bilgisi yok")
    d = s["disks"]
    if d:
        main = d[0]
        cards["disk"].set(main["percent"], f"{main['mount']} · {sysmon.gb(main['used'])} / {sysmon.gb(main['total'])}")
