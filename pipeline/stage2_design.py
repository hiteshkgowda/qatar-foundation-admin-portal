"""Stage 2 – System Design Layer  (complex reasoning → powerful model)"""

import json, sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from llm_client import tool_call

TOOL_SCHEMA = {
    "description": "Convert extracted intent into a concrete application architecture.",
    "input_schema": {
        "type": "object",
        "properties": {
            "architecture": {"type": "string", "enum": ["spa_monolith","spa_api","ssr_monolith","microservices"]},
            "pages": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "id":               {"type": "string"},
                        "name":             {"type": "string"},
                        "path":             {"type": "string"},
                        "auth_required":    {"type": "boolean"},
                        "roles":            {"type": "array", "items": {"type": "string"}},
                        "premium_required": {"type": "boolean"},
                        "components":       {"type": "array", "items": {"type": "string"}},
                    },
                    "required": ["id","name","path","auth_required","roles","premium_required","components"]
                }
            },
            "entities": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "name":      {"type": "string"},
                        "fields":    {"type": "array", "items": {"type": "object", "properties": {"name":{"type":"string"},"type":{"type":"string"},"required":{"type":"boolean"}}, "required":["name","type","required"]}},
                        "relations": {"type": "array", "items": {"type": "string"}},
                    },
                    "required": ["name","fields","relations"]
                }
            },
            "flows": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "name":  {"type": "string"},
                        "steps": {"type": "array", "items": {"type": "string"}},
                    },
                    "required": ["name","steps"]
                }
            },
            "role_definitions": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "name":             {"type": "string"},
                        "permissions":      {"type": "array", "items": {"type": "string"}},
                        "premium_required": {"type": "boolean"},
                        "inherits":         {"type": ["string","null"]},
                    },
                    "required": ["name","permissions","premium_required","inherits"]
                }
            },
        },
        "required": ["architecture","pages","entities","flows","role_definitions"]
    }
}

SYSTEM = """You are a senior software architect. Given structured application intent, design a concrete production-ready architecture.
Rules:
- Every role from intent must appear in role_definitions
- Every data_entity must appear in entities (add: id, created_at, updated_at)
- User entity always has: id, email, password_hash, role, created_at, updated_at
- Pages must cover all core_features
- Use snake_case for all ids and field names"""


def generate_design(intent: dict) -> dict:
    intent_clean = {k: v for k, v in intent.items() if k != "_meta"}
    result, meta = tool_call(
        complexity="complex",
        system=SYSTEM,
        user_message=f"Design the architecture for this intent:\n\n{json.dumps(intent_clean, indent=2)}",
        tool_name="generate_design",
        tool_schema=TOOL_SCHEMA,
        max_tokens=4096,
    )
    result["_meta"] = {"stage": "design", **meta}
    return result
