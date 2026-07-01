"""
Twilio webhook routes — inbound call handling and WebSocket media stream.
"""
import os
import asyncio
import logging
from flask import Blueprint, request, Response
from app.services.twilio_service import validate_twilio_request, generate_twiml_stream
from app.pipeline.pipecat_pipeline import RealEstateVoicePipeline

logger = logging.getLogger(__name__)
twilio_bp = Blueprint("twilio", __name__)

# Active pipeline sessions keyed by call_sid
_sessions: dict = {}


@twilio_bp.route("/incoming", methods=["POST"])
def incoming_call():
    """
    Twilio calls this webhook when an inbound call arrives.
    Returns TwiML to connect call audio to Pipecat WebSocket stream.
    ---
    tags:
      - Twilio
    consumes:
      - application/x-www-form-urlencoded
    parameters:
      - in: formData
        name: CallSid
        type: string
        description: Unique Twilio call identifier
      - in: formData
        name: From
        type: string
        description: Caller phone number
      - in: formData
        name: To
        type: string
        description: Your Twilio phone number
    responses:
      200:
        description: TwiML response connecting call to WebSocket audio stream
        schema:
          type: string
          example: "<Response><Connect><Stream url=\"wss://domain.com/ws/audio\"/></Connect></Response>"
      403:
        description: Invalid Twilio signature
    """
    # Validate Twilio signature
    validate_sig = os.getenv("TWILIO_VALIDATE_SIGNATURE", "true").lower() == "true"
    if validate_sig:
        signature = request.headers.get("X-Twilio-Signature", "")
        if not validate_twilio_request(request.url, request.form.to_dict(), signature):
            logger.warning("Invalid Twilio signature from %s", request.remote_addr)
            # In dev mode, skip validation
            if os.getenv("FLASK_ENV") != "development":
                return Response("Forbidden", status=403)

    call_sid = request.form.get("CallSid", "unknown")
    caller = request.form.get("From", "unknown")
    logger.info("Incoming call: %s from %s", call_sid, caller)

    websocket_url = os.getenv("WEBSOCKET_URL")
    if websocket_url:
        ws_url = f"{websocket_url.rstrip('/')}/ws/audio/{call_sid}"
    else:
        base_url = os.getenv("BASE_URL", "https://your-domain.com")
        ws_url = f"wss://{base_url.replace('https://', '').replace('http://', '')}/ws/audio/{call_sid}"

    twiml = generate_twiml_stream(ws_url)
    return Response(twiml, mimetype="text/xml")


@twilio_bp.route("/status", methods=["POST"])
def call_status():
    """
    Twilio calls this webhook on call status changes (completed, failed, etc.).
    ---
    tags:
      - Twilio
    responses:
      200:
        description: Status acknowledged
    """
    call_sid = request.form.get("CallSid", "")
    status = request.form.get("CallStatus", "")
    logger.info("Call %s status: %s", call_sid, status)

    if status in ("completed", "failed", "busy", "no-answer"):
        session = _sessions.pop(call_sid, None)
        if session:
            asyncio.run(session.end_call())

    return Response("OK", status=200)
