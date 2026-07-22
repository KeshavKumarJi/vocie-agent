"""
LangGraph node handlers — each node processes state and returns updated state.
"""
import json
import logging
from app.agent.state import ConversationState
from app.agent.prompts import PROMPTS
from app.utils.budget_parser import parse_budget
from app.services.groq_service import get_llm_response

logger = logging.getLogger(__name__)

MAX_NODE_TURNS = 3   # Max attempts before moving on
MAX_FALLBACKS = 2    # Max consecutive misunderstandings


def build_state_context(state: ConversationState) -> str:
    """
    Build a dynamic state context appended to the system prompt.
    Implements progressive confirmation, adaptive listening for repeating digits,
    and conversational, rephrased error recovery.
    """
    name = state.get("customer_name")
    loc = state.get("preferred_location")
    size = state.get("plot_size_preference")
    budget = state.get("budget_raw")
    
    context = "\n\n━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
    context += "CURRENT COLLECTED DATA (use this to confirm details, do NOT make up values):\n"
    context += f"- customer_name:        {name if name else 'अभी नहीं बताया'}\n"
    context += f"- preferred_location:   {loc if loc else 'अभी नहीं बताया'}\n"
    context += f"- plot_size_preference: {size if size else 'अभी नहीं बताया'}\n"
    context += f"- budget_raw:           {budget if budget else 'अभी नहीं बताया'}\n"
    context += "━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
    
    # 1. PROGRESSIVE CONFIRMATION RULES
    context += "PROGRESSIVE CONFIRMATION INSTRUCTIONS:\n"
    if state["current_node"] == "collect_location" and name:
        context += f"- Confirmed Name: {name}. Implicitly confirm the name in your greeting/acknowledgement before asking for the location. Example: '{name} जी, बहुत अच्छा नाम है! आप किस शहर या एरिया में प्लॉट देखना चाहते हैं?'\n"
    elif state["current_node"] == "collect_plot_size" and loc:
        context += f"- Confirmed Location: {loc}. Implicitly confirm the location before asking for the size. Example: '{loc} में प्लॉट? बहुत बढ़िया पसंद है! और आपको कितने गज या स्क्वायर फीट का प्लॉट चाहिए?'\n"
    elif state["current_node"] == "collect_budget" and size:
        context += f"- Confirmed Plot Size: {size}. Implicitly confirm the plot size before asking for the budget. Example: '{size} का प्लॉट? बिल्कुल सही! और आपका अनुमानित बजट क्या है?'\n"
    elif state["current_node"] == "confirm_details" and budget:
        context += f"- Confirmed Budget: {budget}. Implicitly confirm the budget as you transition to details confirmation summary.\n"

    # 2. ADAPTIVE DIGIT LISTENING RULES
    if state["node_turn_count"] >= 1 and state["current_node"] in ["collect_plot_size", "collect_budget"]:
        context += "\n⚠️ ADAPTIVE LISTENING MODE ACTIVE:\n"
        context += "- The user is repeating a numeric value (budget or size). Listen strictly for simple numbers or digits (e.g. '50', '200', 'सौ', 'लाख'). Do not expect long sentences.\n"
        context += "- Keep your question extremely simple, direct, and focused solely on the numbers. Example: 'कृपया मुझे सिर्फ संख्या में बजट बताएं, जैसे 50 लाख?'\n"

    # 3. GRACEFUL ERROR HANDLING (REPHRASING retry turns)
    if state["node_turn_count"] >= 1:
        context += "\n⚠️ GRACEFUL RECOVERY MODE:\n"
        context += "- This is a repeated attempt to get information. Do NOT repeat the exact previous question or sound like a test.\n"
        context += "- Rephrase the question in a simpler, warmer, and more conversational way to reduce user frustration.\n"

    return context


def _call_llm(node: str, state: ConversationState, user_input: str) -> dict:
    """Call Groq LLM with node-specific Hindi prompt and return parsed JSON."""
    base_prompt = PROMPTS.get(node, PROMPTS["fallback"])
    user_name = state.get("customer_name") or ""
    base_prompt = base_prompt.replace("{user_name}", user_name)
    
    system_prompt = base_prompt + build_state_context(state)
    messages = state["messages"] + [{"role": "user", "content": user_input}]

    try:
        raw = get_llm_response(system_prompt=system_prompt, messages=messages)
        if not raw:
            logger.warning("Groq LLM returned empty or None response.")
            raw = ""
    except Exception as api_err:
        logger.error("Groq LLM API call failed: %s", api_err)
        return {"agent_response": "Maafi chahti hoon, main sun nahi payi. Kya aap dobara bolenge?", "extracted_data": {}}

    # Safe parsing block
    try:
        start = raw.find('{')
        end = raw.rfind('}')
        if start != -1 and end != -1 and end > start:
            json_str = raw[start:end+1]
            json_str = json_str.replace("```json", "").replace("```", "").strip()
            parsed = json.loads(json_str)
            if isinstance(parsed, dict) and "agent_response" in parsed:
                if not isinstance(parsed.get("extracted_data"), dict):
                    parsed["extracted_data"] = {}
                return parsed
    except Exception as parse_err:
        logger.warning("Failed to extract/parse JSON block from raw response: %s", parse_err)

    # If parsing fails, cleanly extract or sanitize raw text
    try:
        clean_text = str(raw)
        clean_text = clean_text.replace("```json", "").replace("```", "")
        if "agent_response" in clean_text:
            import re
            match = re.search(r'"agent_response"\s*:\s*"([^"]+)"', clean_text)
            if match:
                clean_text = match.group(1)
            else:
                clean_text = re.sub(r'\{.*\}', '', clean_text, flags=re.DOTALL) # remove full json block
                clean_text = clean_text.replace("agent_response", "").replace("extracted_data", "").replace("customer_name", "").replace("preferred_location", "")
                clean_text = re.sub(r'[{}":,\[\]]', '', clean_text)
                clean_text = clean_text.strip()
        return {"agent_response": clean_text, "extracted_data": {}}
    except Exception as clean_err:
        logger.error("Failed to sanitize LLM response: %s", clean_err)
        return {"agent_response": "Main aapki baat poori tarah samajh nahi payi, kripaya dobara kahein.", "extracted_data": {}}


def _update_transcript(state: ConversationState, user_input: str, agent_response: str) -> str:
    return state["transcript"] + f"\nCALLER: {user_input}\nPRIYA: {agent_response}\n"


# ── NODE HANDLERS ──────────────────────────────────────────────────────────────

def node_greeting(state: ConversationState, user_input: str = "") -> ConversationState:
    result = _call_llm("greeting", state, user_input or "Hello")
    response = result.get("agent_response", "नमस्ते! क्या आप प्लॉट खरीदना चाहते हैं?")

    state["messages"].append({"role": "assistant", "content": response})
    state["transcript"] = _update_transcript(state, user_input, response)
    state["current_node"] = "collect_name"
    state["node_turn_count"] = 0
    state["turn_count"] += 1
    return state, response


def node_collect_name(state: ConversationState, user_input: str) -> ConversationState:
    result = _call_llm("collect_name", state, user_input)
    response = result.get("agent_response", "आपका नाम क्या है?")
    extracted = result.get("extracted_data", {})

    state["messages"].append({"role": "user", "content": user_input})
    state["messages"].append({"role": "assistant", "content": response})
    state["transcript"] = _update_transcript(state, user_input, response)
    state["turn_count"] += 1
    state["node_turn_count"] += 1

    if extracted.get("customer_name"):
        state["customer_name"] = extracted["customer_name"]
        state["current_node"] = "collect_location"
        state["node_turn_count"] = 0
    elif state["node_turn_count"] >= MAX_NODE_TURNS:
        # Move on even without name
        state["current_node"] = "collect_location"
        state["node_turn_count"] = 0

    return state, response


def node_collect_location(state: ConversationState, user_input: str) -> ConversationState:
    result = _call_llm("collect_location", state, user_input)
    response = result.get("agent_response", "आप कहाँ प्लॉट चाहते हैं?")
    extracted = result.get("extracted_data", {})

    state["messages"].append({"role": "user", "content": user_input})
    state["messages"].append({"role": "assistant", "content": response})
    state["transcript"] = _update_transcript(state, user_input, response)
    state["turn_count"] += 1
    state["node_turn_count"] += 1

    if extracted.get("preferred_location"):
        state["preferred_location"] = extracted["preferred_location"]
        state["current_node"] = "collect_plot_size"
        state["node_turn_count"] = 0
    elif state["node_turn_count"] >= MAX_NODE_TURNS:
        state["current_node"] = "collect_plot_size"
        state["node_turn_count"] = 0

    return state, response


def node_collect_plot_size(state: ConversationState, user_input: str) -> ConversationState:
    result = _call_llm("collect_plot_size", state, user_input)
    response = result.get("agent_response", "कितने गज का प्लॉट चाहिए?")
    extracted = result.get("extracted_data", {})

    state["messages"].append({"role": "user", "content": user_input})
    state["messages"].append({"role": "assistant", "content": response})
    state["transcript"] = _update_transcript(state, user_input, response)
    state["turn_count"] += 1
    state["node_turn_count"] += 1

    if extracted.get("plot_size_preference"):
        state["plot_size_preference"] = extracted["plot_size_preference"]
        state["current_node"] = "collect_budget"
        state["node_turn_count"] = 0
    elif state["node_turn_count"] >= MAX_NODE_TURNS:
        state["current_node"] = "collect_budget"
        state["node_turn_count"] = 0

    return state, response


def node_collect_budget(state: ConversationState, user_input: str) -> ConversationState:
    result = _call_llm("collect_budget", state, user_input)
    response = result.get("agent_response", "आपका बजट क्या है?")
    extracted = result.get("extracted_data", {})

    state["messages"].append({"role": "user", "content": user_input})
    state["messages"].append({"role": "assistant", "content": response})
    state["transcript"] = _update_transcript(state, user_input, response)
    state["turn_count"] += 1
    state["node_turn_count"] += 1

    if extracted.get("budget_raw"):
        state["budget_raw"] = extracted["budget_raw"]
        budget_min, budget_max = parse_budget(extracted["budget_raw"])
        state["budget_min"] = budget_min
        state["budget_max"] = budget_max
        state["current_node"] = "confirm_details"
        state["node_turn_count"] = 0
    elif state["node_turn_count"] >= MAX_NODE_TURNS:
        state["current_node"] = "confirm_details"
        state["node_turn_count"] = 0

    return state, response


def is_affirmative_input(user_input: str) -> bool:
    """Helper to check if the user is confirming or negating details, supporting Devanagari and Roman script."""
    input_clean = user_input.lower().strip()
    
    # Check for explicit negations first
    negations = ["nahi", "nahin", "no", "not", "galat", "wrong", "change", "नहीं", "ना", "गलत", "बदलो"]
    if any(word in input_clean for word in negations):
        return False
        
    # Check for affirmatives
    affirmatives = [
        "haan", "yes", "theek", "sahi", "bilkul", "correct", "okay", "ok", "ha",
        "हाँ", "हा", "सही", "ठीक", "बिल्कुल", "जी"
    ]
    
    import re
    for word in affirmatives:
        pattern = r"\b" + re.escape(word) + r"\b"
        if re.search(pattern, input_clean) or word in input_clean.split():
            return True
            
    return False


def node_confirm_details(state: ConversationState, user_input: str) -> ConversationState:
    result = _call_llm("confirm_details", state, user_input)
    response = result.get("agent_response", "क्या आपकी सारी डिटेल्स सही हैं?")

    state["messages"].append({"role": "user", "content": user_input})
    state["messages"].append({"role": "assistant", "content": response})
    state["transcript"] = _update_transcript(state, user_input, response)
    state["turn_count"] += 1

    # Check if user confirmed using robust helper
    if is_affirmative_input(user_input):
        state["current_node"] = "farewell"
    else:
        # User wants to correct something — go back to name
        state["current_node"] = "collect_name"
        state["node_turn_count"] = 0

    return state, response


def node_farewell(state: ConversationState, user_input: str = "") -> ConversationState:
    result = _call_llm("farewell", state, user_input or "Dhanyavaad")
    response = result.get("agent_response", "शुक्रिया! हमारी टीम जल्द ही आपसे संपर्क करेगी। धन्यवाद!")

    state["messages"].append({"role": "assistant", "content": response})
    state["transcript"] = _update_transcript(state, user_input, response)
    state["turn_count"] += 1
    state["is_complete"] = True
    state["current_node"] = "done"

    return state, response


def node_fallback(state: ConversationState, user_input: str) -> ConversationState:
    result = _call_llm("fallback", state, user_input)
    response = result.get("agent_response", "माफ़ी चाहती हूँ, क्या आप दोबारा बता सकते हैं?")

    if user_input:
        state["messages"].append({"role": "user", "content": user_input})
    state["messages"].append({"role": "assistant", "content": response})
    
    state["fallback_count"] += 1
    state["turn_count"] += 1

    if state["fallback_count"] >= MAX_FALLBACKS:
        state["current_node"] = "collect_name"
        state["fallback_count"] = 0

    return state, response


# ── NODE DISPATCH MAP ──────────────────────────────────────────────────────────

NODE_HANDLERS = {
    "greeting": node_greeting,
    "collect_name": node_collect_name,
    "collect_location": node_collect_location,
    "collect_plot_size": node_collect_plot_size,
    "collect_budget": node_collect_budget,
    "confirm_details": node_confirm_details,
    "farewell": node_farewell,
    "fallback": node_fallback,
}
