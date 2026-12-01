# NEXUS AI

Windows 10/11 için Türkçe, ücretsiz öncelikli, düşük kaynaklı kişisel masaüstü AI asistanı (Python + PySide6 + SQLite + Ollama, isteğe bağlı Gemini).

## Kurulum (Windows)
```powershell
git clone <repo-url> nexus-ai
cd nexus-ai
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python -m nexus
```
Python 3.10+ gerekir. Yönetici yetkisi gerekmez. İsteğe bağlı sesli özellikler: `pip install -r requirements-voice.txt`.

## Kullanım
AI kapalıyken de çalışan komut örnekleri: `Spotify'ı aç`, `indirilenler klasörünü aç`, `rapor dosyasını ara`, `sistem durumu`, `10 dakika sonra su içmeyi hatırlat`, `tekrarlanan dosyaları bul`, `indirilenleri düzenle`, `dur` (acil durdurma). `yardım` yazarak tam listeyi gör.

Veriler `%APPDATA%\NexusAI` altında tutulur (ayarlar, SQLite, günlükler). API anahtarları Windows Kimlik Bilgisi Yöneticisi'nde saklanır.

## Yapay zekâ (isteğe bağlı)
- **Ollama (yerel, ücretsiz):** [ollama.com](https://ollama.com) kur, `ollama pull qwen2.5:3b` (4 GB VRAM için uygun). Ayarlar > Yapay zekâ > Ollama > "Bağlantıyı test et".
- **Gemini (bulut, ücretsiz katman):** API anahtarını Ayarlar'a gir. Gemini seçiliyse sohbet metinlerin Google'a gönderilir; ekran/belge analizi her seferinde onay ister.
- Ekran analizi için görsel model: `ollama pull qwen2.5vl:3b`.
- Sesli komut/yanıt: `pip install -r requirements-voice.txt` (çevrimdışı Whisper; ilk kullanımda model iner).

## Özellikler
Sohbet + Türkçe komutlar · program/klasör/dosya açma · dosya arama · tekrarlanan dosya tespiti · akıllı klasör düzenleme (geri alınabilir) · sistem izleme (CPU/RAM/GPU/disk) · hatırlatıcılar · çalışma ortamları · çok adımlı zamanlanabilir otomasyonlar · tarayıcı kontrolü · ekran/belge analizi · sesli komut ve yanıt · fare/klavye kontrolü · tray + özelleştirilebilir kısayollar (varsayılan: Ctrl+Alt+N göster/gizle, Ctrl+Alt+Q acil durdur).

## Güvenlik
Serbest shell yok; yalnızca doğrulanmış işlemler. Riskli işlemler onay ister, silme geri dönüşüm kutusuna gider, acil durdurma düğmesi/kısayolu vardır.

## Test
```bash
pip install -r requirements-dev.txt
pytest
```
CI: GitHub Actions (Windows + Linux, offscreen Qt). Durum ve Windows'ta doğrulanmamış özellikler için bkz. PROJECT_STATUS.md.
