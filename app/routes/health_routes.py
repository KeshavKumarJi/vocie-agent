"""
Health check and system status routes.
"""
import os
from flask import Blueprint, jsonify
from app.models.database import get_engine

health_bp = Blueprint("health", __name__)


@health_bp.route("/health", methods=["GET"])
def health_check():
    """
    System health check — verifies DB connectivity and config.
    ---
    tags:
      - Health
    responses:
      200:
        description: System is healthy
        schema:
          type: object
          properties:
            status:
              type: string
              example: ok
            database:
              type: string
              example: connected
            groq:
              type: string
              example: configured
            twilio:
              type: string
              example: configured
      503:
        description: System unhealthy
    """
    checks = {}
    overall = "ok"

    # DB check
    try:
        engine = get_engine()
        with engine.connect() as conn:
            conn.execute(__import__("sqlalchemy").text("SELECT 1"))
        checks["database"] = "connected"
    except Exception as e:
        checks["database"] = f"error: {str(e)}"
        overall = "degraded"

    # Config checks
    checks["groq"] = "configured" if os.getenv("GROQ_API_KEY") else "missing GROQ_API_KEY"
    checks["twilio"] = "configured" if os.getenv("TWILIO_ACCOUNT_SID") else "missing TWILIO_ACCOUNT_SID"
    checks["elevenlabs"] = "configured" if os.getenv("ELEVENLABS_API_KEY") else "missing ELEVENLABS_API_KEY"

    status_code = 200 if overall == "ok" else 503
    return jsonify({"status": overall, **checks}), status_code
