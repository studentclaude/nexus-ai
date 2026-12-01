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


def _public_host(host: str) -> bool:
    """SSRF koruması: yerel/özel ağ adreslerine istek yapılmaz."""
    import ipaddress
    import socket
    try:
        infos = socket.getaddrinfo(host, None)
    except OSError:
        return False
    for info in infos:
        ip = ipaddress.ip_address(info[4][0])
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast:
            return False
    return True


def html_to_text(html: str) -> str:
    from html.parser import HTMLParser

    class P(HTMLParser):
        skip = 0

        def __init__(self):
            super().__init__()
            self.out: list[str] = []

        def handle_starttag(self, tag, attrs):
            if tag in ("script", "style", "noscript", "svg", "head"):
                self.skip += 1
            elif tag in ("p", "br", "div", "li", "h1", "h2", "h3", "tr"):
                self.out.append("\n")

        def handle_endtag(self, tag):
            if tag in ("script", "style", "noscript", "svg", "head") and self.skip:
                self.skip -= 1

        def handle_data(self, d):
            if not self.skip and d.strip():
                self.out.append(d.strip() + " ")
    p = P()
    p.feed(html)
    import re
    return re.sub(r"\n\s*\n+", "\n", "".join(p.out)).strip()


def fetch_page_text(url: str, max_bytes: int = 2_000_000) -> str:
    import requests
    u = normalize_url(url)
    host = urlparse(u).hostname or ""
    if not _public_host(host):
        raise ValueError("yerel veya özel ağ adreslerine erişim engellendi")
    r = requests.get(u, timeout=10, stream=True, headers={"User-Agent": "Mozilla/5.0 (NexusAI)"}, allow_redirects=True)
    r.raise_for_status()
    final = urlparse(r.url).hostname or ""
    if final != host and not _public_host(final):
        raise ValueError("yönlendirme özel ağa gidiyor, engellendi")
    data = r.raw.read(max_bytes, decode_content=True)
    return html_to_text(data.decode(r.encoding or "utf-8", "replace"))


@action("read_page", "Web sayfasını oku/özetle", "Bir web sayfasının içeriğini indirip yapay zekâ ile özetler veya soruyu yanıtlar.",
        [Param("url", "str"), Param("question", "str", False, "Bu sayfayı özetle.")])
def read_page(ctx, url, question="Bu sayfayı özetle."):
    from ..ai.base import AIError
    from ..ai.util import analyze_untrusted
    try:
        text = fetch_page_text(url)
    except Exception as e:
        return ActionResult(False, f"Sayfa alınamadı: {e}")
    if not text:
        return ActionResult(False, "Sayfada okunabilir metin bulunamadı.")
    try:
        return ActionResult(True, analyze_untrusted(ctx, text, question))
    except AIError as e:
        return ActionResult(False, str(e))


@action("browser_control", "Tarayıcı kontrolü", "Etkin tarayıcı penceresinde kısayol uygular: new_tab, close_tab, next_tab, prev_tab, refresh, back, forward, scroll_down, scroll_up.",
        [Param("command", "str", choices=("new_tab", "close_tab", "next_tab", "prev_tab", "refresh", "back", "forward", "scroll_down", "scroll_up"))],
        risk="confirm", input_control=True)
def browser_control(ctx, command):
    from .inputctl import send_keys
    keys = {"new_tab": ["ctrl", "t"], "close_tab": ["ctrl", "w"], "next_tab": ["ctrl", "tab"],
            "prev_tab": ["ctrl", "shift", "tab"], "refresh": ["f5"], "back": ["alt", "left"], "forward": ["alt", "right"],
            "scroll_down": ["pagedown"], "scroll_up": ["pageup"]}[command]
    send_keys(keys)
    return ActionResult(True, f"Tarayıcı: {command}")
