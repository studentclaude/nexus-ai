"""Türkçe sesli komut (çevrimdışı faster-whisper) ve sesli yanıt (Windows SAPI / pyttsx3).
İsteğe bağlı bağımlılıklar: requirements-voice.txt. Ses verisi cihazdan çıkmaz.
Gerçek mikrofon/hoparlör Windows'ta test edilmedi."""
from __future__ import annotations

import importlib.util
import re
import threading
from typing import Optional

SAMPLE_RATE = 16000


def stt_available() -> bool:
    return all(importlib.util.find_spec(m) for m in ("faster_whisper", "sounddevice", "numpy"))


def tts_available() -> bool:
    return importlib.util.find_spec("pyttsx3") is not None


def vad_should_stop(levels: list[float], thr: float = 0.012, silence_blocks: int = 8, max_blocks: int = 150) -> bool:
    """Blok enerji düzeylerine göre kaydı bitirme kararı: konuşma başladıktan sonra sessizlik veya azami süre."""
    if len(levels) >= max_blocks:
        return True
    started = next((i for i, v in enumerate(levels) if v > thr), None)
    if started is None:
        return len(levels) >= 100            # ~10 sn boyunca konuşma yok -> vazgeç
    tail = levels[started:]
    return len(tail) >= silence_blocks and all(v <= thr for v in tail[-silence_blocks:])


def record(cancel: Optional[threading.Event] = None):
    import numpy as np
    import sounddevice as sd
    blocks, levels = [], []
    block = SAMPLE_RATE // 10
    with sd.InputStream(samplerate=SAMPLE_RATE, channels=1, dtype="float32", blocksize=block) as st:
        while not vad_should_stop(levels):
            if cancel is not None and cancel.is_set():
                break
            data, _ = st.read(block)
            blocks.append(data[:, 0].copy())
            levels.append(float(np.sqrt(np.mean(data ** 2))))
    return np.concatenate(blocks) if blocks else np.zeros(0, dtype="float32"), levels


_model = {}


def transcribe(audio, size: str = "small") -> str:
    from faster_whisper import WhisperModel
    m = _model.get(size) or _model.setdefault(size, WhisperModel(size, device="cpu", compute_type="int8"))
    segs, _ = m.transcribe(audio, language="tr", vad_filter=True, beam_size=1)
    return " ".join(s.text.strip() for s in segs).strip()


def listen(size: str, cancel: Optional[threading.Event] = None) -> str:
    audio, levels = record(cancel)
    if audio.size < SAMPLE_RATE // 2 or not any(v > 0.012 for v in levels):
        return ""
    return transcribe(audio, size)


def clean_for_speech(text: str, limit: int = 600) -> str:
    t = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", text)
    t = re.sub(r"[*_`#>|]", "", t)
    t = re.sub(r"\s+", " ", t).strip()
    return t[:limit]


_engine_lock = threading.Lock()
_engine = None


def speak(text: str) -> None:
    """Engelleyici; ayrı iş parçacığından çağır."""
    global _engine
    t = clean_for_speech(text)
    if not t or not tts_available():
        return
    with _engine_lock:
        try:
            import pyttsx3
            _engine = pyttsx3.init()
            for v in _engine.getProperty("voices"):
                blob = f"{v.name} {getattr(v, 'languages', '')} {v.id}".lower()
                if "tr" in blob.split() or "turk" in blob or "tolga" in blob or "tr-tr" in blob or "tr_tr" in blob:
                    _engine.setProperty("voice", v.id)
                    break
            _engine.say(t)
            _engine.runAndWait()
        except Exception:
            pass
        finally:
            _engine = None


def stop_speaking() -> None:
    e = _engine
    if e is not None:
        try:
            e.stop()
        except Exception:
            pass
