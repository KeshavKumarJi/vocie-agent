from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    # Groq
    groq_api_key: str
    groq_llm_model: str = "llama-3.3-70b-versatile"
    groq_whisper_model: str = "whisper-large-v3"

    # Exotel
    exotel_account_sid: str
    exotel_api_key: str
    exotel_api_token: str
    exotel_subdomain: str = "api.exotel.com"
    exotel_caller_id: str
    outbound_to_number: str

    # ElevenLabs
    elevenlabs_api_key: str
    elevenlabs_voice_id: str = "21m00Tcm4TlvDq8ikWAM"
    elevenlabs_model_id: str = "eleven_multilingual_v2"

    # Database
    database_url: str

    # Flask
    flask_env: str = "development"
    flask_secret_key: str = "dev-secret-key"
    flask_port: int = 5000

    # App
    base_url: str = "http://localhost:5000"

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


@lru_cache()
def get_settings() -> Settings:
    return Settings()
