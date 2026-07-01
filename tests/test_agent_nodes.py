"""Basic smoke tests for agent node dispatch."""
import pytest
from unittest.mock import patch
from app.agent.state import initial_state

MOCK_GREETING = '{"agent_response": "नमस्ते! क्या आप प्लॉट खरीदना चाहते हैं?", "extracted_data": {}}'
MOCK_NAME = '{"agent_response": "बिल्कुल! पहले आपका शुभ नाम जानना चाहूंगी?", "extracted_data": {"customer_name": "Raj Kumar"}}'

@patch("app.agent.nodes.get_llm_response", return_value=MOCK_GREETING)
def test_greeting_node(mock_llm):
    from app.agent.nodes import node_greeting
    state = initial_state("SID123", "+919999999999")
    state, response = node_greeting(state, "")
    assert "नमस्ते" in response
    assert state["current_node"] == "collect_name"

@patch("app.agent.nodes.get_llm_response", return_value=MOCK_NAME)
def test_collect_name_extracts(mock_llm):
    from app.agent.nodes import node_collect_name
    state = initial_state("SID123", "+919999999999")
    state["current_node"] = "collect_name"
    state, response = node_collect_name(state, "Main Raj Kumar hoon")
    assert state["customer_name"] == "Raj Kumar"
    assert state["current_node"] == "collect_location"
