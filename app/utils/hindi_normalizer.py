"""
Normalize Hindi ASR output — fix common Whisper transcription quirks.
"""
import re

REPLACEMENTS = {
    "haan": "haan", "han": "haan", "ha ": "haan ",
    "theek hai": "theek hai", "thik": "theek",
    "namste": "namaste", "shukriya": "shukriya",
    "lakh": "lakh", "lac": "lakh",
}

def normalize(text: str) -> str:
    """Apply basic normalization to Hindi ASR output."""
    if not text:
        return ""
    text = text.strip()
    text_lower = text.lower()
    for wrong, right in REPLACEMENTS.items():
        text_lower = text_lower.replace(wrong, right)
    return text_lower
