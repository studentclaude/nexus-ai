"""İşlem kayıt defteri. Alt modüller içe aktarılınca kendilerini kaydeder."""
from . import registry  # noqa: F401
from .registry import (ActionResult, Ctx, ConfirmRequest, Param, SAFE, CONFIRM, DANGER,  # noqa: F401
                       all_actions, catalog_text, execute, get)


def load_all() -> None:
    from . import apps, files, system, web, reminders, workspace, misc, inputctl, screen, docs  # noqa: F401
    from ..core import automation  # noqa: F401
