from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog, QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout

from ..actions.registry import DANGER, ConfirmRequest

RISK_TEXT = {"safe": "Düşük risk", "confirm": "Onay gerekli", "danger": "Yüksek risk"}


class ConfirmDialog(QDialog):
    def __init__(self, req: ConfirmRequest, parent=None):
        super().__init__(parent)
        self.setWindowTitle("İşlem onayı")
        self.setModal(True)
        self.setMinimumWidth(460)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 20, 20, 16)
        lay.setSpacing(12)

        title = QLabel(req.title)
        title.setProperty("title", True)
        chip = QLabel(RISK_TEXT.get(req.risk, "Onay gerekli"))
        chip.setProperty("chip", True)
        row = QHBoxLayout()
        row.addWidget(title, 1)
        row.addWidget(chip)
        lay.addLayout(row)

        card = QFrame()
        card.setProperty("card", True)
        cl = QVBoxLayout(card)
        cl.setContentsMargins(14, 12, 14, 12)
        body = QLabel("\n".join(req.lines) or "Bu işlem onayınızı bekliyor.")
        body.setWordWrap(True)
        body.setTextInteractionFlags(Qt.TextSelectableByMouse)
        cl.addWidget(body)
        lay.addWidget(card)

        if req.cloud_notice:
            n = QLabel("⚠ " + req.cloud_notice)
            n.setWordWrap(True)
            n.setProperty("muted", True)
            lay.addWidget(n)

        btns = QHBoxLayout()
        btns.addStretch(1)
        no = QPushButton("İptal")
        yes = QPushButton("Onayla")
        yes.setProperty("primary", True)
        if req.risk == DANGER:
            yes.setText("Evet, devam et")
        no.setDefault(True)           # varsayılan güvenli seçenek: iptal
        no.clicked.connect(self.reject)
        yes.clicked.connect(self.accept)
        btns.addWidget(no)
        btns.addWidget(yes)
        lay.addLayout(btns)
