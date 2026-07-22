"""
Real Estate Hindi Voice Agent — Flask Application Factory
"""
from dotenv import load_dotenv
load_dotenv()

import logging
from flask import Flask
from flasgger import Swagger

from app.models.database import init_db
from app.routes.exotel_routes import exotel_bp
from app.routes.lead_routes import lead_bp
from app.routes.health_routes import health_bp

SWAGGER_CONFIG = {
    "headers": [],
    "specs": [
        {
            "endpoint": "apispec",
            "route": "/apispec.json",
            "rule_filter": lambda rule: True,
            "model_filter": lambda tag: True,
        }
    ],
    "static_url_path": "/flasgger_static",
    "swagger_ui": True,
    "specs_route": "/swagger/",
    "title": "Real Estate Hindi Voice Agent API",
    "uiversion": 3,
}

SWAGGER_TEMPLATE = {
    "swagger": "2.0",
    "info": {
        "title": "Real Estate Hindi Voice Agent",
        "description": (
            "🏠 **AI-powered Hindi voice agent** for real estate lead capture.\n\n"
            "Built with **Pipecat + LangGraph + Groq + Twilio**.\n\n"
            "The agent speaks Hindi, collects buyer details (name, location, "
            "plot size, budget) and logs them to PostgreSQL at call end."
        ),
        "version": "1.0.0",
        "contact": {"email": "dev@yourcompany.com"},
    },
    "basePath": "/",
    "schemes": ["https", "http"],
    "tags": [
        {"name": "Exotel", "description": "Exotel webhooks and media stream"},
        {"name": "Leads", "description": "Lead management and retrieval"},
        {"name": "Health", "description": "System health and status"},
    ],
}


def create_app() -> Flask:
    app = Flask(__name__)

    # Logging
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )

    # Swagger
    Swagger(app, config=SWAGGER_CONFIG, template=SWAGGER_TEMPLATE)

    # Database
    init_db()

    # Blueprints
    app.register_blueprint(exotel_bp, url_prefix="/exotel")
    app.register_blueprint(lead_bp, url_prefix="/leads")
    app.register_blueprint(health_bp)

    # Route aliases for Exotel so both /inbound and /exotel/inbound work seamlessly
    @app.route("/inbound", methods=["GET", "POST"])
    def inbound_alias():
        return exotel_bp.dispatch_request() if hasattr(exotel_bp, "dispatch_request") else app.view_functions["exotel.inbound_call"]()

    @app.route("/status", methods=["POST"])
    def status_alias():
        return app.view_functions["exotel.call_status"]()

    app.logger.info("✅ Real Estate Voice Agent started successfully")
    return app
