# Proje Durumu

## Tamamlanan
- **Faz 1 (Linux'ta test edildi, 14 test geçti):** ayarlar, gizli anahtar saklama, SQLite, işlem kayıt sistemi (risk/onay/acil durdurma), TR komut ayrıştırıcı, zaman ayrıştırıcı, program/klasör/dosya açma, dosya arama, tekrarlanan dosya, düzenleme + geri alma, geri dönüşüm kutusuyla silme, sistem izleme, hatırlatıcı/çalışma ortamı işlemleri, arayüz (sohbet, sistem, geçmiş, ayarlar, onay penceresi, tray, koyu/açık tema).

## Eksik / yarım
- Hatırlatıcıların zamanlayıcısı (due kontrolü + bildirim) henüz UI'ya bağlı değil (Faz 3).
- Çalışma ortamı ve hatırlatıcı yönetim sayfaları yok (Faz 3).

## Sıradaki adım
Faz 2: `ai/` (Ollama, Gemini), niyet çıkarımı (`ACTION:` JSON), bağlam, Ayarlar'da sağlayıcı/model/anahtar.

## Windows'ta test edilemeyenler
os.startfile ile gerçek açma, Başlat Menüsü taraması, nvidia-smi/GPU, tray, global kısayollar, keyring.
