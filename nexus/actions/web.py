"""Tarayıcı işlemleri. Yalnızca http/https adresleri açılır."""
from __future__ import annotations

import re
import webbrowser
from urllib.parse import quote_plus, urlparse

from .registry import ActionResult, Param, action

ENGINES = {
    "google": "https://www.google.com/search?q={}", "youtube": "https://www.youtube.com/results?search_query={}",
    "duckduckgo": "https://duckduckgo.com/?q={}", "bing": "https://www.bing.com/search?q={}",
    "wikipedia": "https://tr.wikipedia.org/w/index.php?search={}", "maps": "https://www.google.com/maps/search/{}",
}
DOMAIN = re.compile(r"^(?:https?://)?(?:[\w-]+\.)+[a-z]{2,}(?:[:/?#]\S*)?$", re.I)


def normalize_url(url: str) -> str:
    u = url.strip().strip("<>\"'")
    if "://" not in u:
        if not DOMAIN.match(u):
            raise ValueError("geçerli bir web adresi değil")
        u = "https://" + u
    pr = urlparse(u)
    if pr.scheme not in ("http", "https") or not pr.netloc:
        raise ValueError("yalnızca http/https adresleri açılabilir")
    return u


@action("open_url", "Web sitesi aç", "Bir web adresini varsayılan tarayıcıda açar.",
        [Param("url", "str", desc="adres, ör. youtube.com")])
def open_url(ctx, url):
    try:
        u = normalize_url(url)
    except ValueError as e:
        return ActionResult(False, f"Adres açılamadı: {e}")
    webbrowser.open(u)
    return ActionResult(True, f"Tarayıcıda açılıyor: {u}")


@action("web_search", "Web'de ara", "Tarayıcıda arama yapar (google, youtube, duckduckgo, bing, wikipedia, maps).",
        [Param("query", "str"), Param("engine", "str", False, "google", "arama motoru", tuple(ENGINES))])
def web_search(ctx, query, engine="google"):
    webbrowser.open(ENGINES[engine].format(quote_plus(query)))
    return ActionResult(True, f"**{engine.capitalize()}**'da aranıyor: {query}")
