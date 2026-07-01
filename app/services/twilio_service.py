"""Twilio helper functions."""
import os, logging
from twilio.rest import Client
from twilio.request_validator import RequestValidator

logger = logging.getLogger(__name__)

def get_client():
    return Client(os.getenv("TWILIO_ACCOUNT_SID"), os.getenv("TWILIO_AUTH_TOKEN"))

def validate_twilio_request(url: str, params: dict, signature: str) -> bool:
    """Validate incoming Twilio webhook signature."""
    validator = RequestValidator(os.getenv("TWILIO_AUTH_TOKEN"))
    return validator.validate(url, params, signature)

def generate_twiml_stream(websocket_url: str) -> str:
    """Return TwiML that connects call to Pipecat WebSocket stream."""
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<Response>
  <Connect>
    <Stream url="{websocket_url}"/>
  </Connect>
</Response>"""
