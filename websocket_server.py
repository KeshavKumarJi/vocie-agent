"""
WebSocket server for Exotel Media Stream audio.
Run alongside Flask: python websocket_server.py

Handles real-time audio from Exotel → Pipecat pipeline.
"""
import os
from dotenv import load_dotenv
load_dotenv()

import asyncio
import json
import logging
import base64
from urllib.parse import urlparse, parse_qs
from websockets.server import serve
from app.pipeline.pipecat_pipeline import RealEstateVoicePipeline
from app.models.database import init_db

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger(__name__)

# Active sessions
_sessions: dict = {}


async def handle_connection(websocket, path: str = None):
    """
    Handle an Exotel Media Stream WebSocket connection.
    Path format can be: /ws/audio/{call_sid}?from={phone_number} or /ws/audio?from={phone_number}
    """
    if not path:
        path = getattr(websocket, "path", "") or (websocket.request.path if hasattr(websocket, "request") and websocket.request else "") or ""
    
    parsed_url = urlparse(path)
    path_part = parsed_url.path
    
    call_sid = path_part.split("/")[-1] if "/" in path_part else "unknown"
    if call_sid == "audio":  # If the path was exactly /ws/audio
        call_sid = "unknown"

    # Extract phone number from query parameters
    query_params = parse_qs(parsed_url.query)
    phone_number = query_params.get("from", [None])[0] or "unknown"
    pipeline = None

    logger.info("WebSocket connected: call_sid=%s | phone_number=%s", call_sid, phone_number)

    try:
        async for message in websocket:
            data = json.loads(message)
            event = data.get("event", "")

            if event == "start":
                stream_data = data.get("start", {})
                call_sid = stream_data.get("call_sid") or stream_data.get("callSid") or call_sid
                stream_sid = data.get("stream_sid") or data.get("streamSid") or stream_data.get("stream_sid") or stream_data.get("streamSid") or call_sid
                
                # Check for custom params
                custom = stream_data.get("customParameters", {})
                phone_number = custom.get("from") or custom.get("From") or phone_number
                
                logger.info(
                    "Received Exotel 'start' event: stream_sid=%s | call_sid=%s | phone=%s | full_data=%s",
                    stream_sid, call_sid, phone_number, json.dumps(data)
                )

                pipeline = RealEstateVoicePipeline(call_sid, phone_number, websocket, stream_sid)
                _sessions[call_sid] = pipeline
                asyncio.create_task(pipeline.start())

            elif event == "media" and pipeline:
                # Audio chunk from caller (Exotel sends raw 16-bit PCM)
                payload = data.get("media", {}).get("payload", "")
                if payload:
                    pcm_bytes = base64.b64decode(payload)
                    await pipeline.handle_audio_chunk(pcm_bytes)

            elif event == "stop":
                logger.info("Received Exotel 'stop' event for call_sid=%s | data=%s", call_sid, json.dumps(data))
                if pipeline:
                    await pipeline.end_call()
                break

    except Exception as e:
        logger.exception("WebSocket error for %s: %s", call_sid, e)
    finally:
        _sessions.pop(call_sid, None)
        logger.info("WebSocket closed: %s", call_sid)


async def main():
    init_db()
    port = int(os.getenv("WS_PORT", 8765))
    logger.info("WebSocket server starting on port %d", port)
    async with serve(handle_connection, "0.0.0.0", port):
        await asyncio.Future()  # run forever


if __name__ == "__main__":
    asyncio.run(main())
