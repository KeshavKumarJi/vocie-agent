"""
Pipecat real-time audio pipeline for the Hindi Real Estate Voice Agent.

Pipeline stages:
  Twilio WebSocket -> VAD -> STT (Groq Whisper) -> LangGraph Agent -> TTS (ElevenLabs) -> Twilio
"""
import os
import time
import json
import base64
import asyncio
import logging
import websockets
from app.agent.graph import ConversationAgent
from app.services.groq_service import transcribe_audio
from app.services.lead_service import save_lead
logger = logging.getLogger(__name__)

# Minimum audio duration to bother running STT on (filters noise/cough blips)
MIN_UTTERANCE_BYTES = 2400  # ~300ms at 8kHz 8-bit mulaw
TTS_CONNECT_TIMEOUT_SEC = 5.0

# G.711 mu-law to 16-bit PCM absolute amplitude lookup table for VAD
_ULAW_ABS_AMP = []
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
    _ULAW_ABS_AMP.append(abs(data))


class RealEstateVoicePipeline:
    """
    Manages a single active call session with full audio pipeline.
    In production, this integrates with pipecat-ai processors.
    For a clean scaffold, the pipeline interface is defined here
    and Pipecat processor imports are done at runtime.
    """

    def __init__(self, call_sid: str, phone_number: str, websocket, stream_sid: str = None):
        self.call_sid = call_sid
        self.phone_number = phone_number
        self.websocket = websocket
        self.stream_sid = stream_sid or call_sid
        self.agent = ConversationAgent(call_sid, phone_number)
        self.audio_buffer = bytearray()
        self.call_start_time = None
        self._running = False

        # VAD state variables
        self.speech_detected = False
        self.silence_seconds = 0.0
        self.current_turn_task = None

        # VAD noise & debounce settings
        self.vad_threshold = int(os.getenv("VAD_THRESHOLD", "350"))
        self.min_speech_frames = int(os.getenv("VAD_MIN_SPEECH_FRAMES", "8"))
        self.active_frames = 0

        # FIX: guards end_call() against concurrent invocation
        # (e.g. agent.is_complete firing at the same time as an external hangup handler)
        self._end_call_lock = asyncio.Lock()

        # Thread/Task-safe serialization of websocket sends to Twilio
        self._websocket_send_lock = asyncio.Lock()

        logger.info(
            "Pipeline initialized for call: %s | Stream: %s | VAD Threshold: %d",
            call_sid, self.stream_sid, self.vad_threshold
        )

    async def _send_to_twilio(self, payload: dict):
        """Thread-safe / Task-safe serialization of websocket sends to Twilio."""
        if not self.websocket:
            return
        async with self._websocket_send_lock:
            try:
                await self.websocket.send(json.dumps(payload))
            except Exception as e:
                logger.error("Failed to send to Twilio websocket: %s", e)

    async def start(self):
        """Start pipeline — send opening greeting."""
        self.call_start_time = time.time()
        self._running = True

        opening = self.agent.get_opening_message()
        logger.info("Opening message: %s", opening[:80])
        await self._synthesize_and_send(opening)

    async def handle_audio_chunk(self, audio_bytes: bytes):
        """
        Called for each audio chunk from Twilio Media Stream.
        Accumulate audio, detect end-of-speech via VAD, then transcribe.
        """
        # Discard user audio and reset VAD state while the AI is speaking/processing.
        # This completely disables barge-in and prevents background noise/static
        # from interrupting the AI greeting or responses.
        if self.current_turn_task and not self.current_turn_task.done():
            self.audio_buffer = bytearray()
            self._reset_vad_state()
            return

        self.audio_buffer.extend(audio_bytes)

        # Energy-based VAD (Voice Activity Detection)
        if len(audio_bytes) > 0:
            total_amp = sum(_ULAW_ABS_AMP[b] for b in audio_bytes)
            mean_amp = total_amp / len(audio_bytes)
        else:
            mean_amp = 0

        chunk_duration = len(audio_bytes) / 8000.0  # seconds
        is_active_frame = mean_amp >= self.vad_threshold

        if is_active_frame:
            self.active_frames += 1
            self.silence_seconds = 0.0
        else:
            if self.active_frames > 0:
                self.active_frames -= 1
            if self.speech_detected:
                self.silence_seconds += chunk_duration

        # Transition to speech_detected = True after enough active frames (speech debounce)
        if not self.speech_detected and self.active_frames >= self.min_speech_frames:
            logger.info("VAD: User speech started (energy: %f, active frames: %d)", mean_amp, self.active_frames)
            self.speech_detected = True
            self.silence_seconds = 0.0

            # Interruption checking (Barge-in / Interruption Support)
            if self.current_turn_task and not self.current_turn_task.done():
                logger.info("VAD: Barge-in confirmed! Interrupting current AI speech...")
                self.current_turn_task.cancel()
                self.current_turn_task = None

                if self.websocket:
                    clear_msg = {"event": "clear", "streamSid": self.stream_sid}
                    asyncio.create_task(self._send_to_twilio(clear_msg))

                # Clear buffer so we only capture new speech starting from the interruption point
                self.audio_buffer = bytearray()
            else:
                # If there's no barge-in, trim the leading silence/static accumulated
                # while waiting for the user to speak. Keep only the speech onset
                # (last 16 frames of audio, approx 320ms) to preserve the start of the word.
                onset_bytes = max(16, self.min_speech_frames * 2) * 160
                if len(self.audio_buffer) > onset_bytes:
                    self.audio_buffer = self.audio_buffer[-onset_bytes:]

        # Trigger response if user finished speaking (1.5s of silence after speech)
        if self.speech_detected and self.silence_seconds >= 1.5:
            logger.info("VAD: Speech ended (1.5s silence detected). Triggering response.")
            self._reset_vad_state()
            audio_to_process = self._take_buffer()
            self._trigger_response(audio_to_process)

        # Hard limit: trigger if buffer exceeds 4.5 seconds of audio to prevent lag
        elif len(self.audio_buffer) >= 36000:
            if self.speech_detected:
                logger.info("VAD: Hard limit reached (4.5s buffer of speech). Triggering response.")
                self._reset_vad_state()
                audio_to_process = self._take_buffer()
                self._trigger_response(audio_to_process)
            else:
                # Discard silent buffer to prevent continuous triggers on static
                self._reset_vad_state()
                self.audio_buffer = bytearray()

    def _reset_vad_state(self):
        """Shared VAD-state reset (FIX: previously duplicated in 3 places)."""
        self.speech_detected = False
        self.silence_seconds = 0.0
        self.active_frames = 0

    def _take_buffer(self) -> bytes:
        """Atomically snapshot and clear the audio buffer."""
        audio = bytes(self.audio_buffer)
        self.audio_buffer = bytearray()
        return audio

    def _trigger_response(self, audio_to_process: bytes):
        """
        Cancel any in-flight turn and schedule a new one.
        FIX: this cancel-then-create sequence was duplicated verbatim
        across the silence-trigger and hard-limit branches; consolidating
        it here means future changes (e.g. min-duration guard) only need
        to happen in one place.
        """
        if len(audio_to_process) < MIN_UTTERANCE_BYTES:
            logger.info(
                "Discarding short utterance (%d bytes, below %d byte minimum) — likely noise.",
                len(audio_to_process), MIN_UTTERANCE_BYTES
            )
            return

        if self.current_turn_task and not self.current_turn_task.done():
            self.current_turn_task.cancel()
        self.current_turn_task = asyncio.create_task(self._process_speech(audio_to_process))

    async def _process_speech(self, audio: bytes):
        """Transcribe buffered audio and process through agent."""
        if not audio:
            return

        try:
            loop = asyncio.get_running_loop()

            # ASR: Groq Whisper in background thread
            transcript = await loop.run_in_executor(
                None,
                lambda: transcribe_audio(audio, language="hi")
            )
            if not transcript or len(transcript.strip()) < 2:
                return

            logger.info("User said: %s", transcript)

            sarvam_api_key = os.getenv("SARVAM_API_KEY")
            if sarvam_api_key:
                await self._stream_agent_turn_and_tts(transcript)
            else:
                response = await loop.run_in_executor(
                    None,
                    lambda: self.agent.process_turn(transcript)
                )
                logger.info("Agent says: %s", response[:80])
                await self._synthesize_and_send(response)

            if self.agent.is_complete:
                await self.end_call()

        except asyncio.CancelledError:
            logger.info("Speech processing turn cancelled (likely interrupted by barge-in).")
            raise
        except Exception as e:
            logger.exception("Pipeline error: %s", e)

    async def _stream_agent_turn_and_tts(self, transcript: str):
        """
        Stream agent response text chunks from Groq LLM and stream audio chunks from Sarvam TTS.
        """
        sarvam_api_key = os.getenv("SARVAM_API_KEY")
        tts_ws_url = "wss://api.sarvam.ai/text-to-speech/ws?model=bulbul:v3"
        headers = {"api-subscription-key": sarvam_api_key}

        logger.info("Opening Sarvam TTS WebSocket connection: %s", tts_ws_url)

        try:
            # FIX: connect had no timeout — a slow/unreachable Sarvam endpoint
            # could hang the turn well past acceptable latency.
            tts_ws = await asyncio.wait_for(
                websockets.connect(tts_ws_url, additional_headers=headers),
                timeout=TTS_CONNECT_TIMEOUT_SEC
            )
            async with tts_ws:
                config_msg = {
                    "type": "config",
                    "data": {
                        "target_language_code": "hi-IN",
                        "speaker": os.getenv("SARVAM_SPEAKER", "priya"),
                        "speech_sample_rate": 8000,
                        "output_audio_codec": "mulaw"
                    }
                }
                await tts_ws.send(json.dumps(config_msg))

                sender_done = False

                async def sender_task():
                    nonlocal sender_done
                    try:
                        text_buffer = ""
                        async for text_chunk in self.agent.process_turn_stream(transcript):
                            text_buffer += text_chunk
                            if " " in text_buffer or "\n" in text_buffer:
                                words = text_buffer.split()
                                if text_chunk.endswith((" ", ".", "?", "!", "\n", ",", ";")):
                                    to_send = " ".join(words)
                                    text_buffer = ""
                                else:
                                    if len(words) > 1:
                                        to_send = " ".join(words[:-1])
                                        text_buffer = words[-1]
                                    else:
                                        continue

                                to_send = to_send.strip()
                                if to_send:
                                    await tts_ws.send(json.dumps({
                                        "type": "text",
                                        "data": {"text": to_send}
                                    }))

                        if text_buffer.strip():
                            await tts_ws.send(json.dumps({
                                "type": "text",
                                "data": {"text": text_buffer.strip()}
                            }))

                        await tts_ws.send(json.dumps({"type": "flush"}))
                    except Exception as sender_err:
                        logger.error("TTS stream sender failed: %s", sender_err)
                        raise
                    finally:
                        sender_done = True

                async def receiver_task():
                    try:
                        while True:
                            try:
                                timeout_sec = 1.0 if sender_done else 15.0
                                msg = await asyncio.wait_for(tts_ws.recv(), timeout=timeout_sec)
                                data = json.loads(msg)
                                if data.get("type") == "audio":
                                    audio_b64 = data.get("data", {}).get("audio", "")
                                    if audio_b64 and self.websocket:
                                        payload = {
                                            "event": "media",
                                            "streamSid": self.stream_sid,
                                            "media": {"payload": audio_b64},
                                        }
                                        await self._send_to_twilio(payload)
                                elif data.get("type") == "flush":
                                    logger.info("Received flush event from Sarvam TTS.")
                                    break
                            except asyncio.TimeoutError:
                                if sender_done:
                                    logger.info("No audio chunks received for 1s after flush. Ending turn successfully.")
                                    break
                            except websockets.exceptions.ConnectionClosed:
                                logger.info("Sarvam TTS connection closed.")
                                break
                    except Exception as receiver_err:
                        logger.error("TTS stream receiver failed: %s", receiver_err)
                        raise

                await asyncio.gather(sender_task(), receiver_task())
                logger.info("Sarvam TTS streaming turn finished.")

        except Exception as ws_err:
            logger.exception("Failed to run streaming turn: %s", ws_err)
            # Safe sequential fallback if streaming connection fails
            response = await asyncio.get_running_loop().run_in_executor(
                None,
                lambda: self.agent.process_turn(transcript)
            )
            await self._synthesize_and_send(response)

    async def _synthesize_and_send(self, text: str):
        """
        Synthesize Hindi TTS and send audio back via WebSocket.
        Supports both Sarvam AI (preferred for Indian languages) and ElevenLabs.
        """
        try:
            sarvam_api_key = os.getenv("SARVAM_API_KEY")
            if sarvam_api_key:
                import httpx
                url = "https://api.sarvam.ai/text-to-speech"
                headers = {
                    "api-subscription-key": sarvam_api_key,
                    "Content-Type": "application/json"
                }
                payload = {
                    "text": text,
                    "target_language_code": "hi-IN",
                    "speaker": os.getenv("SARVAM_SPEAKER", "priya"),
                    "model": "bulbul:v3",
                    "speech_sample_rate": 8000,
                    "output_audio_codec": "mulaw"
                }

                logger.info("Calling Sarvam AI TTS: URL=%s | Speaker=%s | Text=%s", url, payload["speaker"], text)

                try:
                    loop = asyncio.get_running_loop()
                    resp = await loop.run_in_executor(
                        None,
                        lambda: httpx.post(url, headers=headers, json=payload, timeout=10.0)
                    )

                    if resp.status_code != 200:
                        logger.error(
                            "Sarvam AI API Error: Status Code = %d | Response Headers = %s | Response Body = %s",
                            resp.status_code, dict(resp.headers), resp.text
                        )
                    resp.raise_for_status()
                    data = resp.json()
                except Exception as api_err:
                    logger.exception("Sarvam AI TTS call failed: %s", api_err)
                    raise

                audio_base64 = data["audios"][0]

                logger.info(
                    "Sarvam AI TTS completed. Audio base64 length: %d chars. Sending to Twilio streamSid: %s",
                    len(audio_base64), self.stream_sid
                )

                if self.websocket:
                    payload = {
                        "event": "media",
                        "streamSid": self.stream_sid,
                        "media": {"payload": audio_base64},
                    }
                    await self._send_to_twilio(payload)
            else:
                from elevenlabs.client import ElevenLabs
                from elevenlabs import VoiceSettings

                client = ElevenLabs(api_key=os.getenv("ELEVENLABS_API_KEY"))
                voice_id = os.getenv("ELEVENLABS_VOICE_ID", "21m00Tcm4TlvDq8ikWAM")

                audio_generator = client.text_to_speech.convert(
                    text=text,
                    voice_id=voice_id,
                    model_id="eleven_multilingual_v2",  # Supports Hindi
                    voice_settings=VoiceSettings(stability=0.5, similarity_boost=0.8),
                )

                audio_bytes = b"".join(audio_generator)

                logger.info(
                    "ElevenLabs TTS completed. Audio length: %d bytes. Sending to Twilio streamSid: %s",
                    len(audio_bytes), self.stream_sid
                )

                if self.websocket:
                    payload = {
                        "event": "media",
                        "streamSid": self.stream_sid,
                        "media": {"payload": base64.b64encode(audio_bytes).decode()},
                    }
                    await self._send_to_twilio(payload)

        except Exception as e:
            logger.exception("TTS error: %s", e)

    async def end_call(self):
        """Flush final audio, save lead to DB, clean up."""
        # FIX: guard against concurrent invocation (agent.is_complete firing
        # at the same time as an external hangup handler) with a lock instead
        # of a bare _running check, which had a TOCTOU race.
        async with self._end_call_lock:
            if not self._running:
                return
            self._running = False

            if self.current_turn_task and not self.current_turn_task.done():
                logger.info("Cancelling active turn task on call end.")
                self.current_turn_task.cancel()
                self.current_turn_task = None

            duration = int(time.time() - self.call_start_time) if self.call_start_time else 0

            data = self.agent.collected_data
            data["call_duration_sec"] = duration
            try:
                loop = asyncio.get_running_loop()
                lead = await loop.run_in_executor(
                    None,
                    lambda: save_lead(data)
                )
                logger.info("Lead persisted: %s", lead.id)
            except Exception as e:
                logger.error("Failed to save lead: %s", e)

            logger.info("Call %s ended. Duration: %ds", self.call_sid, duration)

            pass