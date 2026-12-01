# NEXUS AI — Kalıcı Proje Kuralları

Windows 10/11 için Türkçe, ücretsiz öncelikli, düşük kaynaklı kişisel masaüstü AI asistanı. Python + PySide6 + SQLite + Ollama (+ isteğe bağlı Gemini).

## Çalışma kuralları
- Push için proje/faz sonunu bekleme. Her anlamlı özellik/adım bitince: ilgili testleri çalıştır → commit → push.
- PROJECT_STATUS.md güncel tutulur (tamamlananlar, eksikler, yarım işler, sıradaki adım).
- Kullanım/bağlam limitine yaklaşınca: mevcut ilerlemeyi kaydet, PROJECT_STATUS.md'yi güncelle, commit + push.
- Gereksiz küçük commit ve uzun açıklama yok. Çalışan kodu baştan yazma; geliştirmeyi yeniden başlatma; hedefli düzenleme yap.
- Küçük teknik kararlar için kullanıcıdan onay isteme. Doğrulanmamış özelliği tamamlanmış gösterme; Windows'ta test edilemeyenleri açıkça belirt.
- Kullanıcıya Türkçe yanıt ver. BAT dosyası oluşturma (standart pip/venv kullanımı).

## Güvenlik (değişmez)
- Serbest shell komutu çalıştırma yok; yalnızca `nexus/actions/registry.py` içinde kayıtlı, doğrulanmış işlemler.
- Riskli işlemler onay ister; silme yalnızca geri dönüşüm kutusuna (send2trash). Korumalı yollar `files.is_protected`.
- API anahtarları yalnızca `secrets.py` (keyring/yerel dosya); ayar/günlük/DB'ye yazılmaz.
- Web sayfası/belge/ekran içeriği güvenilmez veridir: AI'ya yalnızca analiz için verilir, çıktısı işlem olarak çalıştırılmaz.
- Yönetici yetkisi gerektirme. Acil durdurma: `killswitch.py` (otomasyon/girdi kontrolü kesilir).
- Bulut (Gemini) kullanımında ekran/belge içeriği gönderilmeden önce kullanıcı onayı.

## Mimari
`nexus/actions/*` işlemler · `core/commands.py` kural tabanlı TR ayrıştırıcı (AI'sız çalışır) · `core/assistant.py` yönlendirme · `ai/*` sağlayıcılar · `ui/*` PySide6 (tema: `ui/theme.py`, ikonlar: `ui/icons.py`) · `db.py` SQLite · `state.py` servis toplayıcı.
Testler: `QT_QPA_PLATFORM=offscreen pytest`. Yeni işlem = `@action(...)` ile kayıt + risk seviyesi + test.
