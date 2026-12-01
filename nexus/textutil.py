"""Türkçe metin yardımcıları. fold() uzunluğu korur; eşleşme konumları orijinal metne uygulanabilir."""
from __future__ import annotations

import re

_FOLD = str.maketrans({
    "İ": "i", "I": "i", "ı": "i", "Ö": "o", "ö": "o", "Ü": "u", "ü": "u",
    "Ş": "s", "ş": "s", "Ç": "c", "ç": "c", "Ğ": "g", "ğ": "g", "â": "a", "î": "i", "û": "u",
    "’": "'", "‘": "'",
})


def fold(s: str) -> str:
    """Küçük harf + aksan düşürme (1:1 karakter eşlemesi)."""
    return s.translate(_FOLD).lower()


def strip_suffix_apostrophe(s: str) -> str:
    """"spotify'ı" -> "spotify"."""
    return re.sub(r"['’]\w*", "", s)


def stem_candidates(word: str, max_cut: int = 5) -> list[str]:
    """Türkçe ek olasılıkları için sondan harf kırparak aday listesi üretir."""
    w = fold(strip_suffix_apostrophe(word)).strip()
    out = [w]
    for i in range(1, max_cut + 1):
        if len(w) - i >= 3:
            out.append(w[:-i])
    return out


def truncate(s: str, n: int = 300) -> str:
    return s if len(s) <= n else s[: n - 1] + "…"
