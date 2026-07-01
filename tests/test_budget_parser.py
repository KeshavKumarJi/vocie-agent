"""Tests for Hindi budget parser."""
import pytest
from app.utils.budget_parser import parse_budget

def test_simple_lakh():
    assert parse_budget("50 lakh") == (5_000_000, 5_000_000)

def test_range_lakh():
    mn, mx = parse_budget("40 se 60 lakh")
    assert mn == 4_000_000
    assert mx == 6_000_000

def test_crore():
    assert parse_budget("1 crore") == (10_000_000, 10_000_000)

def test_hindi_number():
    mn, mx = parse_budget("pachas lakh")
    assert mn == 5_000_000

def test_empty():
    assert parse_budget("") == (None, None)
    assert parse_budget(None) == (None, None)
