# Proje Durumu

## Tamamlanan
- **Faz 1 (Linux'ta test edildi, 14 test geçti):** ayarlar, gizli anahtar saklama, SQLite, işlem kayıt sistemi (risk/onay/acil durdurma), TR komut ayrıştırıcı, zaman ayrıştırıcı, program/klasör/dosya açma, dosya arama, tekrarlanan dosya, düzenleme + geri alma, geri dönüşüm kutusuyla silme, sistem izleme, hatırlatıcı/çalışma ortamı işlemleri, arayüz (sohbet, sistem, geçmiş, ayarlar, onay penceresi, tray, koyu/açık tema).

- **Faz 2 (sahte sağlayıcıyla test edildi, 19 test):** Ollama + Gemini akış istemcileri, `ACTION:` tabanlı niyet çıkarımı (doğrulama/onay zorunlu), bağlam (son N mesaj), Ayarlar'da sağlayıcı/model/anahtar, durdur düğmesi, AI'sız komutlar korunuyor. **Gerçek Ollama/Gemini ile uçtan uca test edilmedi.**

- **Faz 3 (29 test geçti):** zamanlayıcı (hatırlatıcı + zamanlanmış otomasyon), otomasyon motoru (doğrulanmış adımlar, toplu onay, acil durdurma, `wait`), Otomasyon/Hatırlatıcı/Çalışma ortamı sayfaları ve editörleri, `read_page` (SSRF korumalı, güvenilmez içerik), `browser_control`, fare/klavye (`inputctl`, engelli kombinasyonlar). inputctl/pyautogui/pywinauto Windows'ta test edilmedi.

## Eksik / yarım
- Faz 4: ekran görüntüsü/analiz, belge analizi, sesli komut/yanıt, global kısayol ayarları UI.

## Sıradaki adım
Faz 4: `actions/screen.py`, `actions/docs.py`, `voice.py`, kısayol ayarları + global kısayollar. Sonra Faz 5.

## Windows'ta test edilemeyenler
os.startfile ile gerçek açma, Başlat Menüsü taraması, nvidia-smi/GPU, tray, global kısayollar, keyring.
