"""
Exotel helper functions.
"""
import os
import logging
import requests
from app.config import get_settings

logger = logging.getLogger(__name__)

def trigger_exotel_call(to_number: str, stream_url: str) -> dict:
    """
    Triggers an outbound call using Exotel's Connect API.
    StreamUrl is the websocket URL that Exotel will connect to.
    """
    settings = get_settings()
    account_sid = settings.exotel_account_sid
    api_key = settings.exotel_api_key
    api_token = settings.exotel_api_token
    subdomain = settings.exotel_subdomain
    caller_id = settings.exotel_caller_id

    url = f"https://{subdomain}/v1/Accounts/{account_sid}/Calls/connect.json"
    
    payload = {
        "From": to_number,
        "CallerId": caller_id,
        "StreamUrl": stream_url,
        "StreamType": "bidirectional"
    }

    logger.info("Triggering Exotel call to %s with StreamUrl: %s", to_number, stream_url)

    try:
        response = requests.post(
            url,
            auth=(api_key, api_token),
            data=payload,
            timeout=15.0
        )
        if response.status_code == 200:
            res_data = response.json()
            call_details = res_data.get("Call", {})
            logger.info("Exotel Call triggered successfully: Sid=%s, Status=%s", 
                        call_details.get('Sid'), call_details.get('Status'))
            return call_details
        else:
            logger.error("Failed to trigger Exotel call. Status: %d, Response: %s", 
                         response.status_code, response.text)
            raise RuntimeError(f"Exotel call failed: {response.text}")
            
    except Exception as e:
        logger.exception("Failed to connect to Exotel API: %s", e)
        raise
