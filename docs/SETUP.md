# Real Estate Hindi Voice Agent — Setup Guide

## Prerequisites
- Python 3.11+
- PostgreSQL 15+
- ngrok (for local Twilio webhook testing)

## 1. Clone & Install

```bash
git clone <repo-url>
cd realestate-voice-agent
python -m venv venv
source venv/bin/activate   # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

## 2. Environment Configuration

```bash
cp .env.example .env
# Edit .env and fill in all API keys
```

**Required keys:**
| Key | Where to get |
|-----|-------------|
| `GROQ_API_KEY` | https://console.groq.com |
| `TWILIO_ACCOUNT_SID` + `TWILIO_AUTH_TOKEN` | https://console.twilio.com |
| `ELEVENLABS_API_KEY` + `ELEVENLABS_VOICE_ID` | https://elevenlabs.io |
| `DATABASE_URL` | Your PostgreSQL connection string |

## 3. Database Setup

```bash
# Create the database
createdb realestate_leads

# Tables are created automatically on first run via SQLAlchemy
python run.py
```

## 4. Run the Servers

**Terminal 1 — Flask API:**
```bash
python run.py
# Open: http://localhost:5000/swagger/
```

**Terminal 2 — WebSocket Server:**
```bash
python websocket_server.py
```

**Terminal 3 — ngrok (for Twilio webhooks):**
```bash
ngrok http 5000
# Copy the HTTPS URL → set as BASE_URL in .env
```

## 5. Configure Twilio

1. Go to Twilio Console → Phone Numbers → Your number
2. Set **Voice webhook** to: `https://<ngrok-url>/twilio/incoming`
3. Method: `HTTP POST`

## 6. Test the Agent

Call your Twilio number and speak in Hindi!

## API Documentation

Visit: `http://localhost:5000/swagger/`

Key endpoints:
- `POST /twilio/incoming` — Twilio webhook
- `GET /leads/` — View all captured leads
- `GET /leads/<id>` — View specific lead
- `GET /health` — System health check
