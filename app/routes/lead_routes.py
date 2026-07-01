"""
Lead management REST API routes.
"""
import logging
from flask import Blueprint, jsonify, request
from app.services.lead_service import get_leads, get_lead_by_id

logger = logging.getLogger(__name__)
lead_bp = Blueprint("leads", __name__)


@lead_bp.route("/", methods=["GET"])
def list_leads():
    """
    Retrieve all captured leads with pagination.
    ---
    tags:
      - Leads
    parameters:
      - in: query
        name: page
        type: integer
        default: 1
        description: Page number
      - in: query
        name: per_page
        type: integer
        default: 20
        description: Results per page
      - in: query
        name: status
        type: string
        enum: [new, contacted, qualified, closed]
        description: Filter by lead status
    responses:
      200:
        description: Paginated list of leads
        schema:
          type: object
          properties:
            leads:
              type: array
              items:
                type: object
            total:
              type: integer
            page:
              type: integer
            per_page:
              type: integer
    """
    page = request.args.get("page", 1, type=int)
    per_page = request.args.get("per_page", 20, type=int)
    status = request.args.get("status", None)
    result = get_leads(page=page, per_page=per_page, status=status)
    return jsonify(result), 200


@lead_bp.route("/<lead_id>", methods=["GET"])
def get_lead(lead_id: str):
    """
    Retrieve a specific lead by ID.
    ---
    tags:
      - Leads
    parameters:
      - in: path
        name: lead_id
        type: string
        required: true
        description: UUID of the lead
    responses:
      200:
        description: Lead record
      404:
        description: Lead not found
    """
    lead = get_lead_by_id(lead_id)
    if not lead:
        return jsonify({"error": "Lead not found"}), 404
    return jsonify(lead.to_dict()), 200
