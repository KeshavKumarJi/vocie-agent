"""
WebSocket server for Twilio Media Stream audio.
Run alongside Flask: python websocket_server.py

Handles real-time audio from Twilio → Pipecat pipeline.
"""
import os
from dotenv import load_dotenv
load_dotenv()

import asyncio
import json
import logging
import base64
from websockets.server import serve
from app.pipeline.pipecat_pipeline import RealEstateVoicePipeline
from app.models.database import init_db

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger(__name__)

# Active sessions
_sessions: dict = {}


async def handle_connection(websocket, path: str):
    """
    Handle a Twilio Media Stream WebSocket connection.
    Path format: /ws/audio/{call_sid}
    """
    call_sid = path.split("/")[-1] if "/" in path else "unknown"
    phone_number = "unknown"
    pipeline = None

    logger.info("WebSocket connected: %s", call_sid)

    try:
        async for message in websocket:
            data = json.loads(message)
            event = data.get("event", "")

            if event == "start":
                stream_data = data.get("start", {})
                call_sid = stream_data.get("callSid", call_sid)
                stream_sid = data.get("streamSid") or stream_data.get("streamSid")
                custom = stream_data.get("customParameters", {})
                phone_number = custom.get("from", phone_number)
                
                logger.info(
                    "Received Twilio 'start' event: streamSid=%s | callSid=%s | phone=%s | full_data=%s",
                    stream_sid, call_sid, phone_number, json.dumps(data)
                )

                pipeline = RealEstateVoicePipeline(call_sid, phone_number, websocket, stream_sid)
                _sessions[call_sid] = pipeline
                await pipeline.start()

            elif event == "media" and pipeline:
                # Audio chunk from caller
                payload = data.get("media", {}).get("payload", "")
                if payload:
                    audio_bytes = base64.b64decode(payload)
                    # logger.info("Received audio chunk: %d bytes", len(audio_bytes))
                    await pipeline.handle_audio_chunk(audio_bytes)

            elif event == "stop":
                logger.info("Received Twilio 'stop' event for callSid=%s | data=%s", call_sid, json.dumps(data))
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
