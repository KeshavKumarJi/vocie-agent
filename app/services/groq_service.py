"""Groq API client — LLM chat and Whisper ASR."""
import os, logging, struct, io, wave
from groq import Groq, AsyncGroq

logger = logging.getLogger(__name__)
_client = None

# G.711 mu-law decoding table (exported for TTS decoding)
ULAW_TABLE = []
for i in range(256):
    mulaw = ~i & 0xFF
    sign = mulaw & 0x80
    exponent = (mulaw & 0x70) >> 4
    data = mulaw & 0x0f
    data |= 0x10
    data <<= 1
    data += 1
    data <<= exponent + 2
    data -= 0x84
    val = data if sign == 0 else -data
    ULAW_TABLE.append(val)

def _build_ulaw_encoder_table():
    table = bytearray(65536)
    BIAS = 0x84
    CLIP = 32635
    for i in range(65536):
        sample = i - 65536 if i >= 32768 else i
        sign = (sample >> 8) & 0x80
        if sign != 0:
            sample = -sample
        if sample > CLIP:
            sample = CLIP
        sample += BIAS
        exponent = 7
        exp_mask = 0x4000
        while (sample & exp_mask) == 0 and exponent > 0:
            exponent -= 1
            exp_mask >>= 1
        mantissa = (sample >> (exponent + 3)) & 0x0F
        table[i] = ~(sign | (exponent << 4) | mantissa) & 0xFF
    return bytes(table)

PCM_TO_ULAW_TABLE = _build_ulaw_encoder_table()

def pcm_to_ulaw(pcm_bytes: bytes) -> bytes:
    """Convert 16-bit PCM mono bytes to 8-bit G.711 mu-law bytes."""
    num_samples = len(pcm_bytes) // 2
    if num_samples == 0:
        return b""
    samples = struct.unpack(f"<{num_samples}h", pcm_bytes[:num_samples * 2])
    return bytes(PCM_TO_ULAW_TABLE[s & 0xFFFF] for s in samples)

def ulaw_to_pcm(mulaw_bytes: bytes) -> bytes:
    """Convert 8-bit G.711 mu-law bytes to 16-bit PCM mono bytes."""
    if not mulaw_bytes:
        return b""
    return struct.pack(f"<{len(mulaw_bytes)}h", *[ULAW_TABLE[b] for b in mulaw_bytes])

def _pcm_to_wav(pcm_bytes: bytes) -> bytes:
    """Convert raw 16-bit PCM bytes to standard 16-bit PCM WAV bytes."""
    wav_io = io.BytesIO()
    with wave.open(wav_io, 'wb') as wav_file:
        wav_file.setnchannels(1)
        wav_file.setsampwidth(2) # 16-bit (2 bytes)
        wav_file.setframerate(8000)
        wav_file.writeframes(pcm_bytes)
    return wav_io.getvalue()

def get_client():
    global _client
    if _client is None:
        _client = Groq(api_key=os.getenv("GROQ_API_KEY"))
    return _client

def get_llm_response(system_prompt: str, messages: list) -> str:
    """Call Groq LLM and return text."""
    client = get_client()
    model = os.getenv("GROQ_LLM_MODEL", "llama-3.3-70b-versatile")
    all_messages = [{"role": "system", "content": system_prompt}] + messages
    response = client.chat.completions.create(
        model=model,
        messages=all_messages,
        temperature=0.4,
        max_tokens=512,
        response_format={"type": "json_object"}
    )
    return response.choices[0].message.content

def _looks_like_hallucination(text: str) -> bool:
    """Detect if transcription text contains common Whisper static/silence hallucinations."""
    if not text:
        return False

    clean = text.strip().lower()

    # Common Whisper hallucination loops (static or silence)
    hallucination_phrases = [
        "रॉयल प्रॉपर्टीज़",
        "रॉयल प्रॉपर्टीज",
        "नमस्ते",
        "प्रिया",
        "धन्यवाद"
    ]

    for phrase in hallucination_phrases:
        # If the phrase is repeated continuously (e.g. "रॉयल प्रॉपर्टीज़ रॉयल प्रॉपर्टीज़")
        double_phrase = f"{phrase} {phrase}"
        if double_phrase.lower() in clean or clean == phrase.lower():
            return True

    # Check for low unique word density indicating repetition loop
    words = clean.split()
    if len(words) >= 4:
        unique_ratio = len(set(words)) / len(words)
        if unique_ratio <= 0.35:  # high repetition of same words
            return True

    # Check for domain prompt spill hallucinations (list of keywords)
    prompt_keywords = ["रॉयल", "प्रॉपर्टीज़", "प्रॉपर्टीज", "प्लॉट", "जयपुर", "गज", "square", "feet", "sqft", "lakh", "लाख", "crore", "करोड़", "प्रिया"]
    matched_keywords = [w for w in prompt_keywords if w in clean]
    if len(matched_keywords) >= 4:
        words_only = clean.replace(",", " ").replace(".", " ").replace("।", " ").split()
        if words_only:
            # Calculate how many words in the transcription are just keyword fragments
            keyword_match_count = sum(1 for w in words_only if any(k in w for k in prompt_keywords))
            keyword_density = keyword_match_count / len(words_only)
            if keyword_density >= 0.7:  # 70% or more of the words are prompt vocabulary
                return True

    return False


def transcribe_audio(audio_bytes: bytes, language: str = "hi") -> str:
    """Transcribe audio using Groq Whisper."""
    wav_bytes = _pcm_to_wav(audio_bytes)
    client = get_client()
    model = os.getenv("GROQ_WHISPER_MODEL", "whisper-large-v3")
    domain_prompt = "रॉयल प्रॉपर्टीज़"

    transcription = client.audio.transcriptions.create(
        file=("audio.wav", wav_bytes, "audio/wav"),
        model=model,
        language=language,
        prompt=domain_prompt,
        response_format="text",
        temperature=0.0,
    )
    text = str(transcription).strip()

    if _looks_like_hallucination(text):
        logger.warning("Hallucination detected, discarding: %s", text)
        return ""

    return text

async def stream_llm_response_async(system_prompt: str, messages: list):
    """Call Groq LLM and yield raw text chunks asynchronously."""
    client = AsyncGroq(api_key=os.getenv("GROQ_API_KEY"))
    model = os.getenv("GROQ_LLM_MODEL", "llama-3.3-70b-versatile")
    all_messages = [{"role": "system", "content": system_prompt}] + messages

    try:
        stream = await client.chat.completions.create(
            model=model,
            messages=all_messages,
            temperature=0.4,
            max_tokens=512,
            stream=True,
            response_format={"type": "json_object"}
        )
        async for chunk in stream:
            if chunk.choices[0].delta.content is not None:
                yield chunk.choices[0].delta.content
    except Exception as e:
        logger.error("Async LLM streaming failed: %s", e)
        yield "Maafi chahti hoon, connection error hai."