import os
import requests
from dotenv import load_dotenv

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


if __name__ == "__main__":
    test_sarvam()
    test_elevenlabs()
