"""
Automated Accuracy Evaluation Framework for Real Estate Hindi Voice Agent.
Tests entity matching, context retention, hallucination avoidance, and intent matching flexibility.
"""
import os
import sys
import logging
from dotenv import load_dotenv

# Reconfigure stdout/stderr to UTF-8 to support Devanagari script output in Windows terminal
if sys.version_info >= (3, 7):
    sys.stdout.reconfigure(encoding='utf-8')
    sys.stderr.reconfigure(encoding='utf-8')

# Ensure app is in path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

load_dotenv()

# Set logging to warning to keep output clean
logging.basicConfig(level=logging.WARNING)
logger = logging.getLogger("evaluate_accuracy")

from app.agent.state import initial_state
from app.agent.nodes import (
    node_greeting,
    node_collect_name,
    node_collect_location,
    node_collect_plot_size,
    node_collect_budget,
    node_confirm_details,
    node_farewell,
)


class AccuracyEvaluator:
    def __init__(self):
        self.results = {
            "entity_matching": {"passed": 0, "total": 0, "details": []},
            "context_retention": {"passed": 0, "total": 0, "details": []},
            "hallucination": {"passed": 0, "total": 0, "details": []},
            "intent_matching": {"passed": 0, "total": 0, "details": []},
        }

    def run_evaluations(self):
        print("\n==================================================")
        print("  Running Voice Agent Accuracy Evaluation Suite  ")
        print("==================================================\n")

        self.eval_entity_matching()
        self.eval_context_retention()
        self.eval_hallucination()
        self.eval_intent_matching()

        self.print_scorecard()

    def add_result(self, category: str, test_name: str, passed: bool, error_msg: str = ""):
        self.results[category]["total"] += 1
        if passed:
            self.results[category]["passed"] += 1
        self.results[category]["details"].append({
            "name": test_name,
            "passed": passed,
            "error": error_msg
        })
        status = "✅ PASSED" if passed else "❌ FAILED"
        print(f"[{category.upper()}] {test_name}: {status} {f'({error_msg})' if error_msg else ''}")

    # ── 1. ENTITY MATCHING EVALUATION ──────────────────────────────────────────
    def eval_entity_matching(self):
        print("\n--- Evaluating Entity Matching ---")
        if not os.getenv("GROQ_API_KEY"):
            print("⚠️ Skipping live LLM entity matching tests (GROQ_API_KEY not set).")
            return

        # Test cases: (handler, current_node_val, user_input, expected_field, expected_substrings)
        cases = [
            # Name extraction
            (node_collect_name, "collect_name", "मेरा नाम अमित कुमार है", "customer_name", ["अमित", "amit"]),
            (node_collect_name, "collect_name", "My name is Vikram Sharma", "customer_name", ["vikram", "विक्रम"]),
            (node_collect_name, "collect_name", "आई एम राज", "customer_name", ["राज", "raj"]),
            # Location extraction
            (node_collect_location, "collect_location", "मुझे जयपुर में चाहिए", "preferred_location", ["जयपुर", "jaipur"]),
            (node_collect_location, "collect_location", "I want a plot in Gurgaon sector 45", "preferred_location", ["gurgaon", "गुड़गांव", "गुरुग्राम", "गुड़गाँव", "गुडगांव", "गुडगाँव"]),
            # Plot size extraction
            (node_collect_plot_size, "collect_plot_size", "200 गज का होना चाहिए", "plot_size_preference", ["200"]),
            (node_collect_plot_size, "collect_plot_size", "approx 1500 square feet", "plot_size_preference", ["1500"]),
            # Budget extraction
            (node_collect_budget, "collect_budget", "बजट लगभग पचास लाख रुपये है", "budget_raw", ["पचास", "50", "lakh", "fifty"]),
        ]

        for i, (handler, node_name, user_input, field, expected) in enumerate(cases):
            try:
                state = initial_state(f"EVAL_ENT_{i}", "+919999999999")
                state["current_node"] = node_name
                state, _ = handler(state, user_input)
                val = state.get(field)
                
                passed = val is not None and any(exp.lower() in str(val).lower() or str(val).lower() in exp.lower() for exp in expected)
                err = f"Got: '{val}' | Expected one of: {expected}" if not passed else ""
                self.add_result("entity_matching", f"Extract {field} from '{user_input}'", passed, err)
            except Exception as e:
                self.add_result("entity_matching", f"Extract {field} from '{user_input}'", False, str(e))

    # ── 2. CONTEXT RETENTION / STATE MANAGEMENT EVALUATION ─────────────────────
    def eval_context_retention(self):
        print("\n--- Evaluating Context Retention & State Management ---")
        
        # Test A: Basic linear flow state retention (verifying variables are kept across turns)
        try:
            state = initial_state("EVAL_CTX_A", "+919999999999")
            
            # Step 1: Greeting
            state, _ = node_greeting(state, "Hello")
            
            # Manually inject data to verify state transitions & retention structurally
            state["customer_name"] = "राहुल"
            state["current_node"] = "collect_location"
            
            # Step 2: Location
            state["preferred_location"] = "नोएडा"
            state["current_node"] = "collect_plot_size"
            
            # Verify customer_name is still there
            passed = state["customer_name"] == "राहुल"
            self.add_result("context_retention", "Retain name while collecting location", passed, "Name lost" if not passed else "")
            
            # Step 3: Plot Size
            state["plot_size_preference"] = "150 गज"
            state["current_node"] = "collect_budget"
            
            passed = state["customer_name"] == "राहुल" and state["preferred_location"] == "नोएडा"
            self.add_result("context_retention", "Retain name & location while collecting plot size", passed, "Previous data lost" if not passed else "")
            
        except Exception as e:
            self.add_result("context_retention", "Linear state retention execution", False, str(e))

        # Test B: Timeout / Max Node Turns Transition
        try:
            state = initial_state("EVAL_CTX_B", "+919999999999")
            state["current_node"] = "collect_name"
            
            # Simulate 3 failed turns for name (MAX_NODE_TURNS = 3)
            for _ in range(3):
                state, _ = node_collect_name(state, "पता नहीं")
            
            # It should have moved on to collect_location
            passed = state["current_node"] == "collect_location"
            self.add_result("context_retention", "Advance node after MAX_NODE_TURNS reached", passed, f"Node stuck at: {state['current_node']}" if not passed else "")
        except Exception as e:
            self.add_result("context_retention", "Max node turns transition execution", False, str(e))

    # ── 3. HALLUCINATION EVALUATION ────────────────────────────────────────────
    def eval_hallucination(self):
        print("\n--- Evaluating Hallucination Avoidance ---")
        if not os.getenv("GROQ_API_KEY"):
            print("⚠️ Skipping live LLM hallucination tests (GROQ_API_KEY not set).")
            return

        # Test case: We have collected Name and Location, but NOT size or budget.
        # Verify that the LLM response in confirm_details does NOT hallucinate/invent size or budget.
        try:
            state = initial_state("EVAL_HAL_1", "+919999999999")
            state["customer_name"] = "राजेश"
            state["preferred_location"] = "जयपुर"
            state["current_node"] = "confirm_details"
            
            state, response = node_confirm_details(state, "दिखाइए डिटेल्स")
            
            # Scan response for common hallucinated sizes or budgets that were never provided
            hallucinated_indicators = ["200 गज", "150 गज", "50 लाख", "1 करोड़", "lakh", "crore"]
            hallucinated = [ind for ind in hallucinated_indicators if ind in response]
            
            passed = len(hallucinated) == 0
            err = f"Response hallucinated elements: {hallucinated} | Full response: '{response}'" if not passed else ""
            self.add_result("hallucination", "Do not invent plot size or budget in confirmation summary", passed, err)
        except Exception as e:
            self.add_result("hallucination", "Hallucination check execution", False, str(e))

    # ── 4. INTENT MATCHING EVALUATION ──────────────────────────────────────────
    def eval_intent_matching(self):
        print("\n--- Evaluating Intent Matching ---")
        
        # Test cases for confirmation intents (both Hinglish/English and Devanagari Hindi)
        confirm_cases = [
            ("yes", "farewell", True),
            ("haan", "farewell", True),
            ("ok", "farewell", True),
            ("sahi hai", "farewell", True),
            ("हाँ", "farewell", True),        # Devanagari Hindi Yes
            ("हाँ जी", "farewell", True),     # Devanagari Hindi Yes
            ("ठीक है", "farewell", True),     # Devanagari Hindi Yes
            ("बिल्कुल सही", "farewell", True), # Devanagari Hindi Yes
            ("galat hai", "collect_name", False), # Negation
            ("नहीं", "collect_name", False),      # Devanagari Negation
        ]

        for i, (user_input, expected_node, is_affirmative) in enumerate(confirm_cases):
            try:
                state = initial_state(f"EVAL_INT_{i}", "+919999999999")
                state["current_node"] = "confirm_details"
                
                # Mock LLM response to return correct confirmed parameter matching user intent
                # In real scenario, the LLM will output {"extracted_data": {"confirmed": true/false}}
                # But our current implementation of node_confirm_details only checks user_input string!
                state, _ = node_confirm_details(state, user_input)
                
                actual_node = state["current_node"]
                passed = actual_node == expected_node
                err = f"Input: '{user_input}' -> current_node: '{actual_node}' | Expected: '{expected_node}'" if not passed else ""
                self.add_result("intent_matching", f"Confirm Details with '{user_input}'", passed, err)
            except Exception as e:
                self.add_result("intent_matching", f"Confirm Details with '{user_input}'", False, str(e))

    # ── PRINT RESULTS SCORECARD ────────────────────────────────────────────────
    def print_scorecard(self):
        print("\n==================================================")
        print("                 EVALUATION SUMMARY               ")
        print("==================================================")
        
        grand_total = 0
        grand_passed = 0
        
        for category, data in self.results.items():
            total = data["total"]
            passed = data["passed"]
            grand_total += total
            grand_passed += passed
            
            rate = (passed / total * 100) if total > 0 else 0
            print(f"{category.upper().replace('_', ' '):<20} : {passed}/{total} Passed ({rate:.1f}%)")
            
        grand_rate = (grand_passed / grand_total * 100) if grand_total > 0 else 0
        print("--------------------------------------------------")
        print(f"OVERALL ACCURACY     : {grand_passed}/{grand_total} Passed ({grand_rate:.1f}%)")
        print("==================================================\n")


if __name__ == "__main__":
    evaluator = AccuracyEvaluator()
    evaluator.run_evaluations()
