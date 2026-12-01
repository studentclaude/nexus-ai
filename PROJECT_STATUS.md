# Proje Durumu

## Tamamlanan
- **Faz 1 (Linux'ta test edildi, 14 test geçti):** ayarlar, gizli anahtar saklama, SQLite, işlem kayıt sistemi (risk/onay/acil durdurma), TR komut ayrıştırıcı, zaman ayrıştırıcı, program/klasör/dosya açma, dosya arama, tekrarlanan dosya, düzenleme + geri alma, geri dönüşüm kutusuyla silme, sistem izleme, hatırlatıcı/çalışma ortamı işlemleri, arayüz (sohbet, sistem, geçmiş, ayarlar, onay penceresi, tray, koyu/açık tema).

- **Faz 2 (sahte sağlayıcıyla test edildi, 19 test):** Ollama + Gemini akış istemcileri, `ACTION:` tabanlı niyet çıkarımı (doğrulama/onay zorunlu), bağlam (son N mesaj), Ayarlar'da sağlayıcı/model/anahtar, durdur düğmesi, AI'sız komutlar korunuyor. **Gerçek Ollama/Gemini ile uçtan uca test edilmedi.**

- **Faz 3 (29 test geçti):** zamanlayıcı (hatırlatıcı + zamanlanmış otomasyon), otomasyon motoru (doğrulanmış adımlar, toplu onay, acil durdurma, `wait`), Otomasyon/Hatırlatıcı/Çalışma ortamı sayfaları ve editörleri, `read_page` (SSRF korumalı, güvenilmez içerik), `browser_control`, fare/klavye (`inputctl`, engelli kombinasyonlar). inputctl/pyautogui/pywinauto Windows'ta test edilmedi.

- **Faz 4 (34 test geçti):** ekran görüntüsü + analiz (bulut için onay), PDF/DOCX/metin analizi (güvenilmez içerik izolasyonu), sesli komut (faster-whisper, çevrimdışı) + sesli yanıt (pyttsx3), global/uygulama içi özelleştirilebilir kısayollar, tray. **Mikrofon/TTS/global kısayol/ekran yakalama Windows'ta test edilmedi** (yalnızca VAD, metin temizleme, belge okuma, onay mantığı test edildi).

- **Faz 5 (43 test geçti):** güvenlik testleri (enjeksiyon, onay atlatma, sızıntı, URL şemaları, bağlantı işleyici), gizliyken izleme durdurma, geçmiş budama, sohbet yükleme sınırı, GitHub Actions (windows + ubuntu).

## Eksik / yarım
- Faz 5: performans/kaynak, hata yönetimi, güvenlik testleri, UI cilası, GitHub Actions (Windows).

## Sıradaki adım
Faz 5: GitHub Actions (windows-latest, offscreen pytest), güvenlik testleri, kaynak optimizasyonu, README tamamlama.

## Windows'ta test edilemeyenler
os.startfile ile gerçek açma, Başlat Menüsü taraması, nvidia-smi/GPU, tray, global kısayollar, keyring.
