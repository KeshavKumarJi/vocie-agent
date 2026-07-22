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
    # Resolve caller phone number (URL-quote to prevent spaces from breaking WebSocket URL syntax)
    from urllib.parse import quote
    caller_clean = quote(caller.strip())

    # Resolve websocket URL dynamically
    host = request.headers.get("X-Forwarded-Host") or request.host
    websocket_url = os.getenv("WEBSOCKET_URL")

    # If host is localhost/127.0.0.1 or missing, fallback to .env WEBSOCKET_URL for public Exotel connections
    is_local_host = not host or "localhost" in host or "127.0.0.1" in host

    if websocket_url and ("your-domain" not in websocket_url) and (is_local_host or "ngrok" in websocket_url):
        ws_url = f"{websocket_url.rstrip('/')}/ws/audio?from={caller_clean}"
    elif host:
        scheme = "wss" if not is_local_host else "ws"
        ws_url = f"{scheme}://{host}/ws/audio?from={caller_clean}"
    else:
        ws_url = f"{websocket_url.rstrip('/')}/ws/audio?from={caller_clean}"

    logger.info("Directing Exotel to WebSocket: %s", ws_url)

    accept = request.headers.get("Accept", "")
    fmt = request.args.get("format", "").lower()

    if fmt == "json":
        return jsonify({"select_url": ws_url, "url": ws_url, "stream_url": ws_url})
    elif fmt == "xml":
        xml_content = f'<?xml version="1.0" encoding="UTF-8"?><Response><Connect><Stream url="{ws_url}" /></Connect></Response>'
        return Response(xml_content, status=200, mimetype="text/xml")
    else:
        # Default to plain text URL for Exotel Passthru / Voice Applets
        return Response(ws_url, status=200, mimetype="text/plain")


@exotel_bp.route("/status", methods=["POST"])
def call_status():
    """
    Exotel calls this webhook on call status changes.
    """
    call_sid = request.values.get("CallSid") or request.values.get("call_sid") or "unknown"
    status = request.values.get("Status") or request.values.get("CallStatus") or "unknown"
    logger.info("Exotel Call %s status updated: %s", call_sid, status)

    return Response("OK", status=200)
