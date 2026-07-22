"""
Utility script to trigger an outbound call using Exotel.
Usage: python make_outbound_call.py [phone_number]
"""
import os
import sys
import requests
from dotenv import load_dotenv

load_dotenv()

def trigger_outbound_call(to_number: str = None):
    # Load configuration
    account_sid = os.getenv("EXOTEL_ACCOUNT_SID")
    api_key = os.getenv("EXOTEL_API_KEY")
    api_token = os.getenv("EXOTEL_API_TOKEN")
    subdomain = os.getenv("EXOTEL_SUBDOMAIN", "api.exotel.com")
    caller_id = os.getenv("EXOTEL_CALLER_ID")
    
    # Validation
    if not all([account_sid, api_key, api_token, caller_id]):
        print("Error: Missing Exotel credentials in .env file.")
        print(f"EXOTEL_ACCOUNT_SID: {'Set' if account_sid else 'Missing'}")
        print(f"EXOTEL_API_KEY: {'Set' if api_key else 'Missing'}")
        print(f"EXOTEL_API_TOKEN: {'Set' if api_token else 'Missing'}")
        print(f"EXOTEL_CALLER_ID: {'Set' if caller_id else 'Missing'}")
        sys.exit(1)
        
    to_number = to_number or os.getenv("OUTBOUND_TO_NUMBER")
    if not to_number:
        print("Error: Please provide a phone number to call as an argument or set OUTBOUND_TO_NUMBER in .env.")
        print("Usage: python make_outbound_call.py +91XXXXXXXXXX")
        sys.exit(1)

    print("Exotel Outbound Call Setup")
    print("-" * 50)
    
    # Resolve Default Stream URL from Env
    websocket_url = os.getenv("WEBSOCKET_URL")
    default_stream_url = None
    if websocket_url:
        default_stream_url = f"{websocket_url.rstrip('/')}/ws/audio?from={to_number}"
        
    stream_url = os.getenv("STREAM_URL")
    if not stream_url:
        if default_stream_url:
            print(f"Detected default Stream URL: {default_stream_url}")
            if not sys.stdin.isatty():
                stream_url = default_stream_url
            else:
                try:
                    choice = input("Press [Enter] to use default, or type a custom stream URL: ").strip()
                    stream_url = choice if choice else default_stream_url
                except EOFError:
                    stream_url = default_stream_url
        else:
            stream_url = input("Enter secure WebSocket Stream URL (e.g. wss://xxxx.ngrok-free.app/ws/audio?from=+91xxx): ").strip()
            if not stream_url:
                print("Error: Stream URL is required to route call audio.")
                sys.exit(1)

    # Clean stream URL and ensure it has correct scheme
    if stream_url.startswith("http://"):
        stream_url = stream_url.replace("http://", "ws://")
    elif stream_url.startswith("https://"):
        stream_url = stream_url.replace("https://", "wss://")
        
    if not (stream_url.startswith("ws://") or stream_url.startswith("wss://")):
        print("[Warning] The stream URL should start with wss:// (or ws:// for local testing).")

    print(f"Initiating call...")
    print(f" - Destination (From): {to_number}")
    print(f" - Exophone (CallerId): {caller_id}")
    print(f" - Stream URL:          {stream_url}")
    print(f" - Region Subdomain:   {subdomain}")
    
    # Connect API Endpoint URL
    url = f"https://{subdomain}/v1/Accounts/{account_sid}/Calls/connect.json"
    
    payload = {
        "From": to_number,
        "CallerId": caller_id,
        "StreamUrl": stream_url,
        "StreamType": "bidirectional"
    }

    try:
        response = requests.post(
            url,
            auth=(api_key, api_token),
            data=payload,
            timeout=15.0
        )
        
        print("-" * 50)
        print(f"Exotel API Status Code: {response.status_code}")
        
        if response.status_code == 200:
            print("Call successfully triggered!")
            try:
                res_data = response.json()
                call_details = res_data.get("Call", {})
                print(f"Call SID: {call_details.get('Sid')}")
                print(f"Status:   {call_details.get('Status')}")
                print(f"Created:  {call_details.get('DateCreated')}")
            except Exception:
                print("Raw Response:", response.text)
        else:
            print("Failed to trigger call. Response:")
            print(response.text)
            
    except Exception as e:
        print(f"Failed to place outbound call: {e}")

if __name__ == "__main__":
    target = sys.argv[1] if len(sys.argv) > 1 else None
    trigger_outbound_call(target)
