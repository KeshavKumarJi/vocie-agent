"""Lead creation and DB persistence service."""
import logging
from app.models import database
from app.models.lead import Lead

logger = logging.getLogger(__name__)

def save_lead(data: dict) -> Lead:
    """
    Persist lead data to PostgreSQL at end of call.
    data keys: customer_name, phone_number, preferred_location,
               plot_size_preference, budget_raw, budget_min, budget_max,
               call_sid, call_duration_sec, transcript
    """
    db = database.SessionLocal()
    try:
        lead = Lead(
            customer_name=data.get("customer_name"),
            phone_number=data.get("phone_number"),
            preferred_location=data.get("preferred_location"),
            plot_size_preference=data.get("plot_size_preference"),
            budget_raw=data.get("budget_raw"),
            budget_min=data.get("budget_min"),
            budget_max=data.get("budget_max"),
            call_sid=data.get("call_sid"),
            call_duration_sec=data.get("call_duration_sec"),
            conversation_transcript=data.get("transcript"),
            lead_status="new",
        )
        db.add(lead)
        db.commit()
        db.refresh(lead)
        logger.info("Lead saved: %s | %s", lead.id, lead.customer_name)
        return lead
    except Exception as e:
        db.rollback()
        logger.exception("Failed to save lead: %s", e)
        raise
    finally:
        db.close()

def get_leads(page: int = 1, per_page: int = 20, status: str = None) -> dict:
    """Retrieve paginated leads from DB."""
    db = database.SessionLocal()
    try:
        query = db.query(Lead)
        if status:
            query = query.filter(Lead.lead_status == status)
        total = query.count()
        leads = query.order_by(Lead.created_at.desc()) \
                     .offset((page - 1) * per_page).limit(per_page).all()
        return {"leads": [l.to_dict() for l in leads], "total": total, "page": page, "per_page": per_page}
    finally:
        db.close()

def get_lead_by_id(lead_id: str) -> Lead:
    db = database.SessionLocal()
    try:
        return db.query(Lead).filter(Lead.id == lead_id).first()
    finally:
        db.close()
