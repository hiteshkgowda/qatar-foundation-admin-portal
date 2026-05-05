"""Stage 1 – Intent Extraction  (simple task → cheap/fast model)"""

import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from llm_client import tool_call

TOOL_SCHEMA = {
    "description": "Extract structured intent from a natural-language app description.",
    "input_schema": {
        "type": "object",
        "properties": {
            "app_name":      {"type": "string"},
            "app_type":      {"type": "string", "enum": ["crm","erp","marketplace","social","content","ecommerce","saas","analytics","productivity","other"]},
            "core_features": {"type": "array", "items": {"type": "string"}},
            "roles":         {"type": "array", "items": {"type": "string"}},
            "auth_required": {"type": "boolean"},
            "data_entities": {"type": "array", "items": {"type": "string"}},
            "integrations":  {"type": "array", "items": {"type": "string"}},
            "monetization":  {"type": "string", "enum": ["none","subscription","one_time","freemium","ads","unknown"]},
            "ambiguities":   {"type": "array", "items": {"type": "string"}},
            "assumptions":   {"type": "array", "items": {"type": "string"}},
        },
        "required": ["app_name","app_type","core_features","roles","auth_required",
                     "data_entities","integrations","monetization","ambiguities","assumptions"]
    }
}

SYSTEM = """You are a senior product analyst. Parse app descriptions into precise structured intent.
Be thorough: identify every feature, role, and entity — even those strongly implied.
Flag every ambiguity. Document every assumption explicitly.
Always include 'User' in data_entities. Always include 'user' in roles."""


def extract_intent(prompt: str) -> dict:
    result, meta = tool_call(
        complexity="simple",
        system=SYSTEM,
        user_message=f"Extract intent from this app description:\n\n{prompt}",
        tool_name="extract_intent",
        tool_schema=TOOL_SCHEMA,
        max_tokens=1024,
    )
    result["_meta"] = {"stage": "intent", **meta}
    return result
