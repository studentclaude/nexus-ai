import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import pytest

from nexus import actions, killswitch
from nexus.actions.registry import Ctx
from nexus.db import Database
from nexus.settings import Settings


@pytest.fixture(autouse=True)
def _env(tmp_path, monkeypatch):
    home = tmp_path / "home"
    for d in ("Desktop", "Documents", "Downloads"):
        (home / d).mkdir(parents=True)
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("USERPROFILE", str(home))
    monkeypatch.setenv("NEXUS_DATA_DIR", str(tmp_path / "data"))
    killswitch.reset()
    actions.load_all()
    from nexus.actions import apps, files
    fake = lambda: {"masaustu": home / "Desktop", "belgeler": home / "Documents", "indirilenler": home / "Downloads",
                    "resimler": home / "Pictures", "muzik": home / "Music", "videolar": home / "Videos", "ev": home}
    monkeypatch.setattr(apps, "known_folders", fake)
    monkeypatch.setattr(files, "known_folders", fake)
    yield


@pytest.fixture
def ctx(tmp_path):
    c = Ctx(settings=Settings(tmp_path / "s.json"), db=Database(tmp_path / "t.db"))
    c.confirm = lambda req: True
    return c
