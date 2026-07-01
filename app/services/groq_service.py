"""Groq API client — LLM chat and Whisper ASR."""
import os, logging, struct, io, wave
from groq import Groq, AsyncGroq

logger = logging.getLogger(__name__)
_client = None

# G.711 mu-law decoding table
_ULAW_TABLE = []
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
    _ULAW_TABLE.append(val)

def _mulaw_to_wav(mulaw_bytes: bytes) -> bytes:
    """Convert raw 8kHz mu-law bytes to standard 16-bit PCM WAV bytes."""
    pcm_bytes = struct.pack(f'<{len(mulaw_bytes)}h', *[_ULAW_TABLE[b] for b in mulaw_bytes])
    wav_io = io.BytesIO()
    with wave.open(wav_io, 'wb') as wav_file:
        wav_file.setnchannels(1)
        wav_file.setsampwidth(2) # 16-bit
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
    """Transcribe audio using Groq Whisper."""
    wav_bytes = _mulaw_to_wav(audio_bytes)
    client = get_client()
    model = os.getenv("GROQ_WHISPER_MODEL", "whisper-large-v3")
    transcription = client.audio.transcriptions.create(
        file=("audio.wav", wav_bytes, "audio/wav"),
        model=model, language=language, response_format="text"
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
