"""Unit tests for STT text normalization regex layer."""
import pytest
from app.utils.text_normalization import normalize_stt_transcript

def test_gaj_200_normalization():
    test_cases = [
        # Hindi Devanagari script variations
        ("मुझे दो सौ गज का प्लॉट चाहिए", "मुझे 200 गज का प्लॉट चाहिए"),
        ("दो सो गज", "200 गज"),
        ("दोसौ गज", "200 गज"),
        ("दो सो गज़", "200 गज"),
        ("दो सौ गज़", "200 गज"),
        
        # Roman script and Hinglish transliterations
        ("do sau gaj", "200 गज"),
        ("do so gaj", "200 गज"),
        ("dosau gaz", "200 गज"),
        ("doso gazz", "200 गज"),
        ("200 gaj", "200 गज"),
        ("200 gazz", "200 गज"),
        ("200 yards", "200 गज"),
        
        # Mixed and boundaries
        ("मुझे 200 gaj का एरिया पसंद है", "मुझे 200 गज का एरिया पसंद है"),
    ]
    
    for input_text, expected_output in test_cases:
        assert normalize_stt_transcript(input_text) == expected_output
