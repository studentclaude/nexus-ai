"""Uygulama durumu: ayarlar, veritabanı, işlem bağlamı ve asistan tek yerde toplanır."""
from __future__ import annotations

import logging
from logging.handlers import RotatingFileHandler

from . import actions
from .actions.registry import Ctx
from .ai.manager import AIManager
from .core.ai_router import AIHandler
from .core.assistant import Assistant
from .db import Database
from .paths import sub_dir
from .settings import Settings


def setup_logging() -> None:
    root = logging.getLogger()
    if any(isinstance(h, RotatingFileHandler) for h in root.handlers):
        return
    h = RotatingFileHandler(sub_dir("logs") / "nexus.log", maxBytes=1_000_000, backupCount=2, encoding="utf-8")
    h.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    root.addHandler(h)
    root.setLevel(logging.INFO)


class AppState:
    def __init__(self, settings: Settings | None = None, db: Database | None = None):
        actions.load_all()
        self.settings = settings or Settings()
        self.db = db or Database()
        self.db.prune_history()
        self.ai = AIManager(self.settings)
        self.ctx = Ctx(settings=self.settings, db=self.db, ai=self.ai)
        self.ai_handler = AIHandler(self.ctx, self.ai)
        self.assistant = Assistant(self.ctx, ai_handler=self.ai_handler)
        self.conv_id: int | None = None

    def new_conversation(self) -> None:
        self.conv_id = None

    def ensure_conversation(self, first_text: str) -> int:
        if self.conv_id is None:
            self.conv_id = self.db.new_conversation(first_text.strip().replace("\n", " ")[:48] or "Yeni sohbet")
        return self.conv_id
