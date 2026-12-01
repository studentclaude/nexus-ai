from __future__ import annotations

import threading
from pathlib import Path
from urllib.parse import unquote

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from .. import voice
from ..actions import registry
from . import icons
from .theme import palette
from .widgets import ChatView, InputBox, StatCard, apply_snapshot, card, muted
from .workers import CommandWorker

SUGGESTIONS = ["Sistem durumu", "İndirilenler klasörünü aç", "Tekrarlanan dosyaları bul", "Saat kaç", "Yardım"]


def make_status_cards() -> dict[str, StatCard]:
    return {"cpu": StatCard("CPU"), "ram": StatCard("RAM"), "gpu": StatCard("GPU"), "disk": StatCard("Disk")}


class ChatPage(QWidget):
    replied = Signal(object)
    heard = Signal(str, str)

    def __init__(self, state, poller):
        super().__init__()
        self.state, self.worker, self.busy = state, None, False
        self._acc = ""
        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        left = QVBoxLayout()
        left.setContentsMargins(24, 18, 16, 18)
        left.setSpacing(12)
        head = QHBoxLayout()
        t = QLabel("Sohbet")
        t.setProperty("title", True)
        self.chip = QLabel("")
        self.chip.setProperty("chip", True)
        self.new_btn = QPushButton("Yeni sohbet")
        self.new_btn.clicked.connect(self.new_chat)
        head.addWidget(t)
        head.addWidget(self.chip)
        head.addStretch(1)
        head.addWidget(self.new_btn)
        left.addLayout(head)

        self.welcome = QWidget()
        wl = QVBoxLayout(self.welcome)
        wl.addStretch(1)
        h = QLabel("Merhaba, ben NEXUS")
        h.setStyleSheet("font-size: 22pt; font-weight: 700;")
        h.setAlignment(Qt.AlignCenter)
        s = muted("Türkçe komut ver; programları aç, dosya ara, sistemi izle, hatırlatıcı kur.")
        s.setAlignment(Qt.AlignCenter)
        wl.addWidget(h)
        wl.addWidget(s)
        chips = QHBoxLayout()
        chips.addStretch(1)
        for txt in SUGGESTIONS:
            b = QPushButton(txt)
            b.setProperty("chipbtn", True)
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda _=False, x=txt: self.send(x))
            chips.addWidget(b)
        chips.addStretch(1)
        wl.addLayout(chips)
        wl.addStretch(2)
        left.addWidget(self.welcome, 1)

        self.chat = ChatView()
        self.chat.linkClicked.connect(self.on_link)
        self.chat.hide()
        left.addWidget(self.chat, 1)

        row = QHBoxLayout()
        self.input = InputBox()
        self.input.submitted.connect(lambda: self.send())
        self.mic = QPushButton()
        self.mic.setProperty("ghost", True)
        self.mic.setToolTip("Sesli komut (Ctrl+M)")
        self.mic.setFixedSize(46, 46)
        self.mic.setVisible(voice.stt_available())
        self.mic.clicked.connect(self.toggle_voice)
        self._listen_cancel = None
        self.heard.connect(self._on_heard)
        self.send_btn = QPushButton("Gönder")
        self.send_btn.setProperty("primary", True)
        self.send_btn.setFixedHeight(46)
        self.send_btn.clicked.connect(self._send_clicked)
        row.addWidget(self.input, 1)
        row.addWidget(self.mic)
        row.addWidget(self.send_btn)
        left.addLayout(row)
        root.addLayout(left, 1)

        self.panel = QWidget()
        self.panel.setFixedWidth(270)
        pl = QVBoxLayout(self.panel)
        pl.setContentsMargins(0, 18, 20, 18)
        pl.setSpacing(10)
        ph = QLabel("Sistem durumu")
        ph.setStyleSheet("font-weight: 600;")
        pl.addWidget(ph)
        self.cards = make_status_cards()
        for c in self.cards.values():
            pl.addWidget(c)
        pl.addStretch(1)
        root.addWidget(self.panel)
        poller.ready.connect(self._snap)
        self.refresh_chip()

    def _snap(self, s):
        apply_snapshot(self.cards, s)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.panel.setVisible(self.width() >= 880)

    def refresh_chip(self):
        p = self.state.settings.get("provider")
        self.chip.setText({"ollama": f"Ollama · {self.state.settings.get('ollama_model')}",
                           "gemini": f"Gemini · {self.state.settings.get('gemini_model')}"}.get(p, "AI kapalı · temel komutlar"))

    def apply_theme(self, name: str):
        c = palette(name)
        self.send_btn.setIcon(icons.icon("send", c["on_accent"], 18))
        self.mic.setIcon(icons.icon("mic", c["muted"], 20))

    def set_input(self, text: str):
        self.input.setPlainText(text)
        self.input.setFocus()

    def toggle_voice(self):
        """Sesli komut: tıkla -> konuş -> sessizlikte otomatik gönderilir (çevrimdışı Whisper)."""
        if not voice.stt_available():
            self.post_system("Sesli komut için `pip install -r requirements-voice.txt` gerekir.")
            return
        if self._listen_cancel is not None:
            self._listen_cancel.set()
            return
        if self.busy:
            return
        cancel = self._listen_cancel = threading.Event()
        self.mic.setToolTip("Dinleniyor… (durdurmak için tıkla)")
        self.mic.setProperty("danger", True)
        self.mic.style().unpolish(self.mic)
        self.mic.style().polish(self.mic)
        size = self.state.settings.get("voice_model")

        def work():
            try:
                self.heard.emit(voice.listen(size, cancel), "")
            except Exception as e:
                self.heard.emit("", str(e))
        threading.Thread(target=work, daemon=True).start()

    def _on_heard(self, text: str, err: str):
        self._listen_cancel = None
        self.mic.setProperty("danger", False)
        self.mic.style().unpolish(self.mic)
        self.mic.style().polish(self.mic)
        self.mic.setToolTip("Sesli komut (Ctrl+M)")
        if err:
            self.post_system("Ses hatası: " + err)
        elif text:
            self.send(text)
        else:
            self.post_system("Ses algılanamadı.")

    def new_chat(self):
        if self.busy:
            return
        self.state.new_conversation()
        self.chat.clear()
        self.chat.hide()
        self.welcome.show()

    def load_conversation(self, conv_id: int):
        if self.busy:
            return
        self.state.conv_id = conv_id
        self.chat.clear()
        for m in self.state.db.messages(conv_id, 200):
            self.chat.add(m["role"] if m["role"] in ("user", "assistant") else "system", m["content"])
        self.welcome.hide()
        self.chat.show()

    def post_system(self, text: str):
        self._show_chat()
        self.chat.add("system", text)

    def _show_chat(self):
        self.welcome.hide()
        self.chat.show()

    def send(self, text: str | None = None):
        text = (text if text is not None else self.input.toPlainText()).strip()
        if not text or self.busy:
            return
        self.input.clear()
        self._show_chat()
        conv = self.state.ensure_conversation(text)
        self.chat.add("user", text)
        self.pending = self.chat.add("assistant", "…")
        self._acc = ""
        self.set_busy(True)
        self.worker = CommandWorker(self.state.assistant, text, conv)
        self.worker.token.connect(self._on_token)
        self.worker.done.connect(self._on_done)
        self.worker.start()

    def _send_clicked(self):
        if self.busy:
            self.state.ai_handler.cancel.set()       # akan yanıtı durdur
        else:
            self.send()

    def set_busy(self, b: bool):
        self.busy = b
        self.send_btn.setText("Durdur" if b else "Gönder")
        self.new_btn.setEnabled(not b)

    def _on_token(self, tok: str):
        self._acc += tok
        self.pending.set_text(self._acc)

    def _on_done(self, reply):
        self.pending.set_text(reply.text or "(boş yanıt)")
        self.set_busy(False)
        self.input.setFocus()
        self.worker = None
        if self.state.settings.get("voice_reply") and reply.text:
            threading.Thread(target=voice.speak, args=(reply.text,), daemon=True).start()
        self.replied.emit(reply)

    def on_link(self, url: str):
        """Yalnızca uygulamanın kendi ürettiği nexus-open: bağlantıları işlenir; diğerleri yok sayılır."""
        if not url.startswith("nexus-open:"):
            return
        path = unquote(url[len("nexus-open:"):])
        name = "open_folder" if Path(path).is_dir() else "open_file"
        key = "path"
        res = registry.execute(name, {key: path}, self.state.ctx, source="bağlantı")
        if not res.ok:
            self.post_system(res.message)
