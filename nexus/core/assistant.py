"""Asistan çekirdeği: komutu al -> kural ayrıştırıcı / (varsa) AI -> doğrulanmış işlem -> yanıt."""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Callable, Optional

from .. import killswitch
from ..actions import registry
from ..actions.registry import ActionResult, Ctx
from .commands import Intent, parse_command

log = logging.getLogger("nexus.assistant")

HELP = """**Neler yapabilirim?** (AI kapalıyken de çalışır)

- **Aç:** `Spotify'ı aç` · `masaüstünü aç` · `youtube.com aç` · `D:\\Projeler klasörünü aç`
- **Dosya ara:** `rapor dosyasını ara` · `pdf dosyalarını ara` · `indirilenlerde fatura ara`
- **Dosya düzeni:** `indirilenleri düzenle` · `tekrarlanan dosyaları bul` · `kopyaları sil` · `düzenlemeyi geri al`
- **Sistem:** `sistem durumu` · `cpu kullanımı` · `ram ne kadar` · `gpu`
- **Hatırlatıcı:** `10 dakika sonra su içmeyi hatırlat` · `yarın 15:00 toplantıyı hatırlat` · `hatırlatıcıları göster`
- **Web:** `google'da kedi videoları ara` · `youtube'da lofi ara`
- **Çalışma ortamı:** `iş çalışma ortamını aç` · `çalışma ortamlarını göster`
- **Diğer:** `saat kaç` · `hesapla 12*5+3` · `dur` (acil durdurma) · `devam`

Serbest cümlelerle konuşmak için Ayarlar'dan bir AI sağlayıcısı (Ollama / Gemini) seç.
"""


@dataclass
class Reply:
    text: str
    ok: bool = True
    action: str = ""
    data: object = None


@dataclass
class Assistant:
    ctx: Ctx
    ai_handler: Optional[Callable[..., Optional[Reply]]] = None   # Faz 2: AI yolu
    log: list = field(default_factory=list)

    def handle(self, text: str, conv_id: Optional[int] = None,
               on_token: Optional[Callable[[str], None]] = None) -> Reply:
        db = self.ctx.db
        if db and conv_id:
            db.add_message(conv_id, "user", text)
        try:
            reply = self._route(text, conv_id, on_token)
        except Exception as e:  # hiçbir komut uygulamayı düşürmemeli
            log.exception("Komut işlenemedi")
            reply = Reply(f"Beklenmeyen bir hata oluştu: {e}", False)
        if db and conv_id:
            db.add_message(conv_id, "assistant", reply.text)
        return reply

    def _route(self, text: str, conv_id, on_token) -> Reply:
        intent = parse_command(text)
        if intent is not None:
            return self.run_intent(intent)
        if self.ai_handler is not None:
            r = self.ai_handler(text, conv_id, on_token)
            if r is not None:
                return r
        return Reply("Bu komutu anlayamadım. Neler yapabildiğimi görmek için `yardım` yaz"
                     + ("" if getattr(self.ctx.ai, "enabled", False) else "; serbest cümleler için Ayarlar'dan bir AI sağlayıcısı seçebilirsin."), False)

    def run_intent(self, intent: Intent, source: str = "komut") -> Reply:
        a = intent.action
        if a == "_stop":
            killswitch.trip()
            return Reply("⛔ **Acil durdurma etkin.** Çalışan otomasyonlar ve fare/klavye işlemleri durduruldu. "
                         "Devam etmek için `devam` yaz veya sol alttaki düğmeyi kullan.", True, a)
        if a == "_resume":
            killswitch.reset()
            return Reply("Acil durdurma kaldırıldı. Devam edebilirsin.", True, a)
        if a == "_help":
            return Reply(HELP, True, a)
        if a == "_say":
            return Reply(intent.params["message"], False, a)
        res: ActionResult = registry.execute(a, intent.params, self.ctx, source=source)
        return Reply(res.message, res.ok, a, res.data)
