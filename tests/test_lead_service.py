"""Tests for lead service."""
import pytest
from unittest.mock import MagicMock, patch
from app.services.lead_service import save_lead

def test_save_lead_calls_session():
    # Mock database session
    mock_db = MagicMock()
    
    # We mock database.SessionLocal to return mock_db
    with patch("app.services.lead_service.database.SessionLocal", return_value=mock_db):
        data = {
            "customer_name": "John Doe",
            "phone_number": "123456",
            "preferred_location": "Delhi",
            "plot_size_preference": "100 sqyd",
            "budget_raw": "50 lakh",
            "budget_min": 5000000,
            "budget_max": 5000000,
            "call_sid": "test_sid",
            "call_duration_sec": 30,
            "transcript": "hello"
        }
        lead = save_lead(data)
        
        # Verify db.add, db.commit, and db.refresh were called
        mock_db.add.assert_called_once()
        mock_db.commit.assert_called_once()
        mock_db.refresh.assert_called_once()
