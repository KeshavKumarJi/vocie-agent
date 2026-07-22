import os
import sys
import requests
from dotenv import load_dotenv

# Reconfigure stdout/stderr to UTF-8 to support Devanagari/Unicode output in Windows terminal
if sys.version_info >= (3, 7):
    sys.stdout.reconfigure(encoding='utf-8')
    sys.stderr.reconfigure(encoding='utf-8')

# Load credentials from .env
load_dotenv()

def test_sarvam():
    print("\n--- Testing Sarvam AI Key ---")
    sarvam_key = os.getenv("SARVAM_API_KEY")
    if not sarvam_key:
        print("[Skipped] SARVAM_API_KEY is not defined in .env.")
        return
        
    print(f"Key loaded: {sarvam_key[:12]}...")
    url = "https://api.sarvam.ai/text-to-speech"
    headers = {
        "api-subscription-key": sarvam_key,
        "Content-Type": "application/json"
    }
    payload = {
        "text": "नमस्ते! मैं आपका सहायक हूँ।",
        "target_language_code": "hi-IN",
        "speaker": os.getenv("SARVAM_SPEAKER", "meera"),
        "model": "bulbul:v3",
        "speech_sample_rate": 8000,
        "output_audio_codec": "wav"
    }
    
    try:
        resp = requests.post(url, headers=headers, json=payload, timeout=10.0)
        if resp.status_code == 200:
            print("✅ Sarvam AI: SUCCESS! (Key works and has available quota)")
        elif resp.status_code == 402:
            print("❌ Sarvam AI: FAILED (Status 402 - Insufficient Quota / No Credits left)")
        elif resp.status_code in (401, 403):
            print("❌ Sarvam AI: FAILED (Status 401/403 - Invalid or Unauthorized API Key)")
        else:
            print(f"❌ Sarvam AI: FAILED (Status {resp.status_code})")
            print("Response details:", resp.text)
    except Exception as e:
        print(f"❌ Sarvam AI: Connection Error: {e}")


def test_elevenlabs():
    print("\n--- Testing ElevenLabs Key ---")
    eleven_key = os.getenv("ELEVENLABS_API_KEY")
    voice_id = os.getenv("ELEVENLABS_VOICE_ID", "21m00Tcm4TlvDq8ikWAM")
    
    if not eleven_key:
        print("[Skipped] ELEVENLABS_API_KEY is not defined in .env.")
        return
        
    print(f"Key loaded: {eleven_key[:12]}...")
    
    # Try ElevenLabs Text-to-Speech API
    url = f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}"
    headers = {
        "xi-api-key": eleven_key,
        "Content-Type": "application/json"
    }
    payload = {
        "text": "नमस्ते! मैं आपका सहायक हूँ।",
        "model_id": "eleven_multilingual_v2"
    }
    
    try:
        resp = requests.post(url, headers=headers, json=payload, timeout=10.0)
        if resp.status_code == 200:
            print("✅ ElevenLabs: SUCCESS! (Key works and has permissions)")
        elif resp.status_code == 401:
            res_json = resp.json()
            detail = res_json.get("detail", {})
            message = detail.get("message", "Invalid API Key")
            print(f"❌ ElevenLabs: FAILED (Status 401 - {message})")
        elif resp.status_code == 429:
            print("❌ ElevenLabs: FAILED (Status 429 - Quota / Rate limit exceeded)")
        else:
            print(f"❌ ElevenLabs: FAILED (Status {resp.status_code})")
            print("Response details:", resp.text)
    except Exception as e:
        print(f"❌ ElevenLabs: Connection Error: {e}")


def test_exotel():
    print("\n--- Testing Exotel Credentials ---")
    account_sid = os.getenv("EXOTEL_ACCOUNT_SID")
    api_key = os.getenv("EXOTEL_API_KEY")
    api_token = os.getenv("EXOTEL_API_TOKEN")
    subdomain = os.getenv("EXOTEL_SUBDOMAIN", "api.exotel.com")
    caller_id = os.getenv("EXOTEL_CALLER_ID")
    
    if not all([account_sid, api_key, api_token, caller_id]):
        print("❌ Exotel: Missing credentials in .env file.")
        print(f"  EXOTEL_ACCOUNT_SID: {'Set (' + account_sid + ')' if account_sid else 'Missing'}")
        print(f"  EXOTEL_API_KEY: {'Set' if api_key else 'Missing'}")
        print(f"  EXOTEL_API_TOKEN: {'Set' if api_token else 'Missing'}")
        print(f"  EXOTEL_CALLER_ID: {'Set (' + str(caller_id) + ')' if caller_id else 'Missing'}")
        return

    print(f"Account SID: {account_sid}")
    print(f"Subdomain:   {subdomain}")
    print(f"Caller ID:   {caller_id}")

    url = f"https://{subdomain}/v1/Accounts/{account_sid}.json"
    try:
        resp = requests.get(url, auth=(api_key, api_token), timeout=10.0)
        if resp.status_code == 200:
            print("✅ Exotel API: SUCCESS! (Account SID, API Key, and API Token are valid)")
        elif resp.status_code == 401:
            print("❌ Exotel API: FAILED (Status 401 - Unauthorized, Error Code 34010)")
            print("   Cause: Invalid API Key or API Token for this Account SID.")
            print("   Fix: Generate/Copy the new API Key and API Token from Exotel Dashboard -> API Credentials.")
        else:
            print(f"❌ Exotel API: FAILED (Status {resp.status_code})")
            print("   Response:", resp.text)
    except Exception as e:
        print(f"❌ Exotel API: Connection Error: {e}")


if __name__ == "__main__":
    test_sarvam()
    test_elevenlabs()
    test_exotel()

