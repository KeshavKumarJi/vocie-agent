"""
LangGraph state machine definition for the Hindi Real Estate Voice Agent.

Graph flow:
  greeting → collect_name → collect_location → collect_plot_size
           → collect_budget → confirm_details → farewell → [DB write]
"""
import logging
from langgraph.graph import StateGraph, END
from app.agent.state import ConversationState
from app.agent.nodes import NODE_HANDLERS

logger = logging.getLogger(__name__)


def route_next_node(state: ConversationState) -> str:
    """Edge router — decides which node to go to next based on state."""
    if state.get("is_complete"):
        return END
    return state.get("current_node", "greeting")


def build_graph() -> StateGraph:
    """Build and compile the LangGraph conversation FSM."""
    graph = StateGraph(ConversationState)

    # Add all nodes
    for node_name in NODE_HANDLERS:
        graph.add_node(node_name, lambda s, n=node_name: s)  # Nodes are called manually

    # Entry point
    graph.set_entry_point("greeting")

    # Conditional edges from each node
    for node_name in NODE_HANDLERS:
        graph.add_conditional_edges(node_name, route_next_node)

    graph.add_edge("farewell", END)

    return graph.compile()


import json
import os

class JsonStreamParser:
    def __init__(self):
        self.buffer = ""
        self.in_agent_response = False
        self.yielded_index = 0
        self.escaped = False

    def feed(self, chunk: str) -> str:
        self.buffer += chunk
        
        if not self.in_agent_response:
            idx = self.buffer.find('"agent_response"')
            if idx != -1:
                colon_idx = self.buffer.find(':', idx)
                if colon_idx != -1:
                    quote_idx = self.buffer.find('"', colon_idx)
                    if quote_idx != -1:
                        self.in_agent_response = True
                        self.buffer = self.buffer[quote_idx + 1:]
                        self.yielded_index = 0
                        
        if self.in_agent_response:
            yield_str = ""
            for i in range(self.yielded_index, len(self.buffer)):
                char = self.buffer[i]
                if self.escaped:
                    yield_str += char
                    self.escaped = False
                elif char == '\\':
                    self.escaped = True
                elif char == '"':
                    self.in_agent_response = False
                    yield_str += self.buffer[self.yielded_index:i]
                    self.buffer = self.buffer[i+1:]
                    break
            else:
                yield_str = self.buffer[self.yielded_index:]
                self.yielded_index = len(self.buffer)
                
            return yield_str
            
        return ""


class ConversationAgent:
    """
    Manages a single call conversation session.
    Wraps the LangGraph graph with direct node dispatch for real-time use.
    """

    def __init__(self, call_sid: str, phone_number: str):
        from app.agent.state import initial_state
        self.state: ConversationState = initial_state(call_sid, phone_number)
        logger.info("ConversationAgent initialized for call %s", call_sid)

    def process_turn(self, user_input: str) -> str:
        """
        Process one turn of conversation.
        Returns the agent's Hindi response string.
        """
        current_node = self.state["current_node"]
        handler = NODE_HANDLERS.get(current_node)

        if not handler:
            logger.error("No handler for node: %s", current_node)
            return "Ek minute, technical problem aa gayi. Please hold karein."

        try:
            self.state, response = handler(self.state, user_input)
            logger.info(
                "Turn %d | Node: %s → %s | User: %s",
                self.state["turn_count"],
                current_node,
                self.state["current_node"],
                user_input[:50],
            )
            return response
        except Exception as e:
            logger.exception("Error in node %s: %s", current_node, e)
            return "Maafi chahti hoon, kuch technical problem hai. Ek second ruko."

    async def process_turn_stream(self, user_input: str):
        """
        Process one turn of conversation, streaming the response text chunks.
        After the stream completes, updates the agent state machine.
        """
        current_node = self.state["current_node"]
        from app.agent.prompts import PROMPTS
        from app.agent.nodes import build_state_context
        base_prompt = PROMPTS.get(current_node, PROMPTS["fallback"])
        user_name = self.state.get("customer_name") or ""
        base_prompt = base_prompt.replace("{user_name}", user_name)
        system_prompt = base_prompt + build_state_context(self.state)
        
        # Append user message
        if user_input:
            self.state["messages"].append({"role": "user", "content": user_input})
            
        messages = self.state["messages"]
        
        # Stream raw text from Groq
        from app.services.groq_service import stream_llm_response_async
        raw_chunks = []
        parser = JsonStreamParser()
        
        async for chunk in stream_llm_response_async(system_prompt, messages):
            raw_chunks.append(chunk)
            # Feed to parser to extract only the agent_response text
            text_chunk = parser.feed(chunk)
            if text_chunk:
                yield text_chunk
                
        # Now stream has completed, reconstruct the full raw string
        raw_full = "".join(raw_chunks)
        
        # Process and parse the complete response exactly like _call_llm
        parsed = {}
        try:
            start = raw_full.find('{')
            end = raw_full.rfind('}')
            if start != -1 and end != -1 and end > start:
                json_str = raw_full[start:end+1]
                json_str = json_str.replace("```json", "").replace("```", "").strip()
                parsed = json.loads(json_str)
        except Exception as e:
            logger.warning("Stream parse error: %s", e)
            
        # Clean response text
        clean_text = raw_full
        clean_text = clean_text.replace("```json", "").replace("```", "")
        if "agent_response" in clean_text:
            import re
            match = re.search(r'"agent_response"\s*:\s*"([^"]+)"', clean_text)
            if match:
                clean_text = match.group(1)
            else:
                clean_text = re.sub(r'\{.*\}', '', clean_text, flags=re.DOTALL)
                clean_text = clean_text.replace("agent_response", "").replace("extracted_data", "").replace("customer_name", "").replace("preferred_location", "")
                clean_text = re.sub(r'[{}":,\[\]]', '', clean_text)
                clean_text = clean_text.strip()
                
        response_text = parsed.get("agent_response") or clean_text or "Maafi chahti hoon."
        extracted = parsed.get("extracted_data", {})
        if not isinstance(extracted, dict):
            extracted = {}
            
        # Update state based on the current node (exact logic from nodes.py)
        self.state["messages"].append({"role": "assistant", "content": response_text})
        from app.agent.nodes import _update_transcript, MAX_NODE_TURNS, MAX_FALLBACKS, is_affirmative_input
        self.state["transcript"] = _update_transcript(self.state, user_input, response_text)
        self.state["turn_count"] += 1
        self.state["node_turn_count"] += 1
        
        # Node-specific transition logic (replicated from nodes.py)
        if current_node == "greeting":
            self.state["current_node"] = "collect_name"
            self.state["node_turn_count"] = 0
            
        elif current_node == "collect_name":
            if extracted.get("customer_name"):
                self.state["customer_name"] = extracted["customer_name"]
                self.state["current_node"] = "collect_location"
                self.state["node_turn_count"] = 0
            elif self.state["node_turn_count"] >= MAX_NODE_TURNS:
                self.state["current_node"] = "collect_location"
                self.state["node_turn_count"] = 0
                
        elif current_node == "collect_location":
            if extracted.get("preferred_location"):
                self.state["preferred_location"] = extracted["preferred_location"]
                self.state["current_node"] = "collect_plot_size"
                self.state["node_turn_count"] = 0
            elif self.state["node_turn_count"] >= MAX_NODE_TURNS:
                self.state["current_node"] = "collect_plot_size"
                self.state["node_turn_count"] = 0
                
        elif current_node == "collect_plot_size":
            if extracted.get("plot_size_preference"):
                self.state["plot_size_preference"] = extracted["plot_size_preference"]
                self.state["current_node"] = "collect_budget"
                self.state["node_turn_count"] = 0
            elif self.state["node_turn_count"] >= MAX_NODE_TURNS:
                self.state["current_node"] = "collect_budget"
                self.state["node_turn_count"] = 0
                
        elif current_node == "collect_budget":
            if extracted.get("budget_raw"):
                self.state["budget_raw"] = extracted["budget_raw"]
                from app.utils.budget_parser import parse_budget
                budget_min, budget_max = parse_budget(extracted["budget_raw"])
                self.state["budget_min"] = budget_min
                self.state["budget_max"] = budget_max
                self.state["current_node"] = "confirm_details"
                self.state["node_turn_count"] = 0
            elif self.state["node_turn_count"] >= MAX_NODE_TURNS:
                self.state["current_node"] = "confirm_details"
                self.state["node_turn_count"] = 0
                
        elif current_node == "confirm_details":
            if is_affirmative_input(user_input):
                self.state["current_node"] = "farewell"
            else:
                self.state["current_node"] = "collect_name"
                self.state["node_turn_count"] = 0
                
        elif current_node == "farewell":
            self.state["is_complete"] = True
            self.state["current_node"] = "done"
            
        elif current_node == "fallback":
            self.state["fallback_count"] += 1
            if self.state["fallback_count"] >= MAX_FALLBACKS:
                self.state["current_node"] = "collect_name"
                self.state["fallback_count"] = 0
                
        logger.info(
            "Turn %d (Streamed) | Node: %s → %s | User: %s | Response: %s",
            self.state["turn_count"],
            current_node,
            self.state["current_node"],
            user_input[:50],
            response_text[:50]
        )

    def get_opening_message(self) -> str:
        """Generate the very first greeting (no user input yet)."""
        from app.agent.nodes import node_greeting
        self.state, response = node_greeting(self.state, "")
        return response

    @property
    def is_complete(self) -> bool:
        return self.state.get("is_complete", False)

    @property
    def collected_data(self) -> dict:
        return {
            "customer_name": self.state.get("customer_name"),
            "preferred_location": self.state.get("preferred_location"),
            "plot_size_preference": self.state.get("plot_size_preference"),
            "budget_raw": self.state.get("budget_raw"),
            "budget_min": self.state.get("budget_min"),
            "budget_max": self.state.get("budget_max"),
            "phone_number": self.state.get("phone_number"),
            "call_sid": self.state.get("call_sid"),
            "transcript": self.state.get("transcript", ""),
            "turn_count": self.state.get("turn_count", 0),
        }
