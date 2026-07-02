"""
Text normalization utilities to sanitize Speech-to-Text (STT) outputs.
Corrects common phonetic blunders, transliterations, and dialect variations.
"""
import re

# Matches variations of "200 gaj" (Devanagari, Romanized, phonetic errors)
# e.g., "दो सौ गज", "दो सो गज़", "do sau gaj", "dosau gaz", "200 gazz" -> "200 गज"
# Uses negative lookahead for letters to handle Devanagari boundaries and combining marks (like nukta) correctly.
GAJ_200_PATTERN = re.compile(
    r"\b(?:दो\s*सौ|दो\s*सो|do\s*sau|do\s*so|dosau|doso|200)\s*(?:गज़|गज़|गज|gaj|gaz|gazz|yard|yards)(?![a-zA-Z0-9\u0900-\u097f])",
    re.IGNORECASE
)

def normalize_stt_transcript(text: str) -> str:
    """
    Normalize STT transcript immediately after output to catch phonetic blunders
    and script inconsistencies.
    """
    if not text:
        return ""
    
    # 1. Normalize "200 gaj" phonetic variations to standard "200 गज"
    normalized = GAJ_200_PATTERN.sub("200 गज", text)
    
    return normalized
