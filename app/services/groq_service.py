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

def transcribe_audio(audio_bytes: bytes, language: str = "hi") -> str:
    """Transcribe audio using Groq Whisper.

    Users often code-switch (Hinglish) — mixing English words like "square feet",
    "lakh", "crore", city names, etc. into otherwise Hindi speech. Forcing a rigid
    language tag alone can cause Whisper to mis-transcribe or badly phoneticize
    those mixed-in words. We pass a domain `prompt` to bias vocabulary/spelling
    without hard-locking the output, so accented/code-mixed speech is captured
    more faithfully.
    """
    wav_bytes = _pcm_to_wav(audio_bytes)
    client = get_client()
    model = os.getenv("GROQ_WHISPER_MODEL", "whisper-large-v3")

    # Domain-vocabulary hint: real-estate + Hinglish terms Whisper should expect,
    # written in the mixed script users actually speak in. This nudges Whisper's
    # spelling/word choices toward these known terms instead of guessing blindly,
    # which helps with accented or code-switched speech.
    domain_prompt = (
        "नमस्ते, प्रिया, रॉयल प्रॉपर्टीज़, प्लॉट, जयपुर, गज, square feet, sqft, "
        "acre, bigha, lakh, लाख, crore, करोड़, budget, बजट, location, एरिया"
    )

    transcription = client.audio.transcriptions.create(
        file=("audio.wav", wav_bytes, "audio/wav"),
        model=model,
        language=language,
        prompt=domain_prompt,
        response_format="text",
    )
    return str(transcription).strip()

async def stream_llm_response_async(system_prompt: str, messages: list):
    """Call Groq LLM and yield raw text chunks asynchronously."""
    client = AsyncGroq(api_key=os.getenv("GROQ_API_KEY"))
    model = os.getenv("GROQ_LLM_MODEL", "llama-3.1-8b-instant")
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