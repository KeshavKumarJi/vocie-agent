"""Unit tests for RealEstateVoicePipeline in app/pipeline/pipecat_pipeline.py"""
import asyncio
import json
import pytest
import struct
from unittest.mock import AsyncMock, MagicMock, patch
from app.pipeline.pipecat_pipeline import RealEstateVoicePipeline, FRAME_SIZE, MIN_UTTERANCE_BYTES


@pytest.fixture
def mock_websocket():
    ws = AsyncMock()
    ws.send = AsyncMock()
    return ws


@pytest.mark.anyio
async def test_send_to_exotel_encodes_utf8_string(mock_websocket):
    pipeline = RealEstateVoicePipeline("SID123", "+919999999999", mock_websocket, "STREAM123")
    payload = {"event": "media", "stream_sid": "STREAM123", "media": {"payload": "test"}}
    
    await pipeline._send_to_exotel(payload)
    
    mock_websocket.send.assert_called_once()
    sent_arg = mock_websocket.send.call_args[0][0]
    assert isinstance(sent_arg, str)  # Must be text string for WS OPCODE_TEXT
    parsed = json.loads(sent_arg)
    assert parsed["event"] == "media"


@pytest.mark.anyio
async def test_send_pcm_chunked(mock_websocket):
    pipeline = RealEstateVoicePipeline("SID123", "+919999999999", mock_websocket, "STREAM123")
    pipeline._running = True
    # 2560 bytes PCM = 4 frames of 640 bytes
    sample_pcm = b"\x00\x00" * 1280
    
    await pipeline._send_pcm_chunked(sample_pcm)
    
    assert mock_websocket.send.call_count == 4
    for call in mock_websocket.send.call_args_list:
        sent_str = call[0][0]
        assert isinstance(sent_str, str)
        parsed = json.loads(sent_str)
        assert parsed["event"] == "media"
        assert parsed["stream_sid"] == "STREAM123"


@pytest.mark.anyio
async def test_vad_audio_chunk_processing(mock_websocket):
    pipeline = RealEstateVoicePipeline("SID123", "+919999999999", mock_websocket, "STREAM123")
    pipeline.vad_threshold = 100
    pipeline.min_speech_frames = 2
    pipeline.vad_silence_timeout = 0.05

    # Loud speech frame (>100 amplitude)
    samples = [500] * 160  # 160 samples = 320 bytes (20ms at 8kHz)
    loud_frame = struct.pack("<160h", *samples)

    # Frame 1
    await pipeline.handle_audio_chunk(loud_frame)
    assert pipeline.active_frames == 1
    assert not pipeline.speech_detected

    # Frame 2 -> should cross min_speech_frames threshold
    await pipeline.handle_audio_chunk(loud_frame)
    assert pipeline.speech_detected

    # Silent frames -> should trigger silence timeout
    silent_samples = [0] * 160
    silent_frame = struct.pack("<160h", *silent_samples)

    with patch.object(pipeline, "_trigger_response") as mock_trigger:
        for _ in range(10):
            await pipeline.handle_audio_chunk(silent_frame)
        assert mock_trigger.called


@pytest.mark.anyio
async def test_end_call_locks_concurrent_invocations(mock_websocket):
    pipeline = RealEstateVoicePipeline("SID123", "+919999999999", mock_websocket, "STREAM123")
    pipeline._running = True
    
    with patch("app.pipeline.pipecat_pipeline.save_lead") as mock_save:
        mock_save.return_value = MagicMock(id="LEAD123")
        # Run concurrent end_call tasks
        await asyncio.gather(pipeline.end_call(), pipeline.end_call())
        # Save lead should only be invoked once due to _end_call_lock
        assert mock_save.call_count == 1
