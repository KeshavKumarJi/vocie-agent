"""
Lead ORM model — stores all real estate buyer data captured during calls.
"""
import uuid
from datetime import datetime, timezone
from sqlalchemy import Column, String, BigInteger, Integer, Text, DateTime, Enum
from sqlalchemy.dialects.postgresql import UUID
from app.models.database import Base


class Lead(Base):
    __tablename__ = "leads"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    customer_name = Column(String(200), nullable=True)
    phone_number = Column(String(20), nullable=True)
    preferred_location = Column(String(300), nullable=True)
    plot_size_preference = Column(String(100), nullable=True)
    budget_min = Column(BigInteger, nullable=True)         # in INR
    budget_max = Column(BigInteger, nullable=True)         # in INR
    budget_raw = Column(String(200), nullable=True)        # as spoken: "40 se 60 lakh"
    call_sid = Column(String(100), nullable=True, index=True)
    call_duration_sec = Column(Integer, nullable=True)
    conversation_transcript = Column(Text, nullable=True)
    lead_status = Column(
        Enum("new", "contacted", "qualified", "closed", name="lead_status_enum"),
        default="new",
        nullable=False,
    )
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    def to_dict(self) -> dict:
        return {
            "id": str(self.id),
            "customer_name": self.customer_name,
            "phone_number": self.phone_number,
            "preferred_location": self.preferred_location,
            "plot_size_preference": self.plot_size_preference,
            "budget_min": self.budget_min,
            "budget_max": self.budget_max,
            "budget_raw": self.budget_raw,
            "call_sid": self.call_sid,
            "call_duration_sec": self.call_duration_sec,
            "lead_status": self.lead_status,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }
