"""
Utility script to trigger an outbound call using Twilio.
Usage: python make_outbound_call.py [phone_number]
"""
import os
import sys
from dotenv import load_dotenv
from twilio.rest import Client

load_dotenv()

def trigger_outbound_call(to_number: str = None):
    # Load configuration
    account_sid = os.getenv("TWILIO_ACCOUNT_SID")
    auth_token = os.getenv("TWILIO_AUTH_TOKEN")
    from_number = os.getenv("TWILIO_FROM_NUMBER") or os.getenv("TWILIO_PHONE_NUMBER")
    base_url = os.getenv("BASE_URL")
    
    # Validation
    if not all([account_sid, auth_token, from_number, base_url]):
        print("Error: Missing Twilio configuration or BASE_URL in .env file.")
        print(f"TWILIO_ACCOUNT_SID: {'Set' if account_sid else 'Missing'}")
        print(f"TWILIO_AUTH_TOKEN: {'Set' if auth_token else 'Missing'}")
        print(f"TWILIO_FROM_NUMBER/TWILIO_PHONE_NUMBER: {'Set' if from_number else 'Missing'}")
        print(f"BASE_URL: {'Set' if base_url else 'Missing'}")
        sys.exit(1)
        
    to_number = to_number or os.getenv("PARTICIPANT_PHONE")
    if not to_number:
        print("Error: Please provide a phone number to call as an argument or set PARTICIPANT_PHONE in .env.")
        print("Usage: python make_outbound_call.py +1234567890")
        sys.exit(1)

    print(f"Initializing Twilio client...")
    client = Client(account_sid, auth_token)

    # The TwiML URL that Twilio calls when the call is answered
    twiml_url = f"{base_url.rstrip('/')}/twilio/incoming"
    print(f"Triggering outbound call from {from_number} to {to_number}...")
    print(f"TwiML Callback URL: {twiml_url}")

    try:
        call = client.calls.create(
            to=to_number,
            from_=from_number,
            url=twiml_url
        )
        print("--------------------------------------------------")
        print(f"Call successfully triggered!")
        print(f"Call SID: {call.sid}")
        print(f"Status: {call.status}")
        print("--------------------------------------------------")
        print("Verify the logs on your running Flask server and WebSocket server.")
    except Exception as e:
        print(f"Failed to place outbound call: {e}")

if __name__ == "__main__":
    target = sys.argv[1] if len(sys.argv) > 1 else None
    trigger_outbound_call(target)
