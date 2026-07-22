"""Unit tests for Whisper hallucination filter."""
import pytest
from app.services.groq_service import _looks_like_hallucination

def test_looks_like_hallucination():
    # Hallucination loops (should return True)
    assert _looks_like_hallucination("रॉयल प्रॉपर्टीज़ रॉयल प्रॉपर्टीज़") is True
    assert _looks_like_hallucination("रॉयल प्रॉपर्टीज़ रॉयल प्रॉपर्टीज़ रॉयल प्रॉपर्टीज़") is True
    assert _looks_like_hallucination("प्रिया प्रिया प्रिया प्रिया") is True
    assert _looks_like_hallucination("नमस्ते नमस्ते नमस्ते नमस्ते") is True
    assert _looks_like_hallucination("रॉयल प्रॉपर्टीज़") is True
    assert _looks_like_hallucination("प्रिया, रॉयल प्रॉपर्टीज़, प्लॉट, जयपुर, गज, square feet, sqft, गज, लाख, crore") is True

    # Real legitimate sentences (should return False)
    assert _looks_like_hallucination("मेरा नाम अमित कुमार है") is False
    assert _looks_like_hallucination("मुझे जयपुर में 200 गज का प्लॉट चाहिए") is False
    assert _looks_like_hallucination("मेरा बजट 50 लाख है") is False
    assert _looks_like_hallucination("द्वारका") is False
    assert _looks_like_hallucination("रोहिणी सेक्टर 24") is False
    assert _looks_like_hallucination("") is False
    assert _looks_like_hallucination(None) is False
