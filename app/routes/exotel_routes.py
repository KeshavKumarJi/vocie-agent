"""
Exotel webhook routes — inbound call routing and call status updates.
"""
import os
import logging
from flask import Blueprint, request, jsonify, Response

logger = logging.getLogger(__name__)
exotel_bp = Blueprint("exotel", __name__)

@exotel_bp.route("/inbound", methods=["GET", "POST"])
def inbound_call():
    """
    Exotel calls this webhook when an inbound call arrives.
    Returns a JSON mapping pointing Exotel to our WebSocket stream URL.
    """
    # Exotel sends parameters either via GET (query string) or POST (form data)
    call_sid = request.values.get("CallSid") or request.values.get("call_sid") or "unknown"
    caller = request.values.get("From") or request.values.get("from") or "unknown"
    logger.info("Incoming Exotel call: CallSid=%s | From=%s", call_sid, caller)

    # Resolve websocket URL
    websocket_url = os.getenv("WEBSOCKET_URL")
    if websocket_url:
        ws_url = f"{websocket_url.rstrip('/')}/ws/audio?from={caller}"
    else:
        base_url = os.getenv("BASE_URL", "https://your-domain.com")
        host = base_url.replace("https://", "").replace("http://", "")
        # Fallback scheme check
        scheme = "wss" if "localhost" not in host else "ws"
        ws_url = f"{scheme}://{host}/ws/audio?from={caller}"

    logger.info("Directing Exotel to dynamic WebSocket: %s", ws_url)
    return jsonify({"url": ws_url})


@exotel_bp.route("/status", methods=["POST"])
def call_status():
    """
    Exotel calls this webhook on call status changes.
    """
    call_sid = request.values.get("CallSid") or request.values.get("call_sid") or "unknown"
    status = request.values.get("Status") or request.values.get("CallStatus") or "unknown"
    logger.info("Exotel Call %s status updated: %s", call_sid, status)

    return Response("OK", status=200)
