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

## Güvenlik
Serbest shell yok; yalnızca doğrulanmış işlemler. Riskli işlemler onay ister, silme geri dönüşüm kutusuna gider, acil durdurma düğmesi/kısayolu vardır.

## Test
```bash
pip install -r requirements-dev.txt
pytest
```
Durum için bkz. PROJECT_STATUS.md.
