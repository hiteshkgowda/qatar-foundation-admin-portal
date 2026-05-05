"""Stage 4 – Refinement / Repair  (targeted fixes → simple model is fine)"""

import json, sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from llm_client import tool_call

TOOL_SCHEMA = {
    "description": "Apply targeted repairs to resolve cross-layer inconsistencies.",
    "input_schema": {
        "type": "object",
        "properties": {
            "repairs": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "issue_id":    {"type": "string"},
                        "layer":       {"type": "string"},
                        "path":        {"type": "string"},
                        "old_value":   {},
                        "new_value":   {},
                        "explanation": {"type": "string"},
                    },
                    "required": ["issue_id","layer","path","old_value","new_value","explanation"]
                }
            },
            "patched_schemas": {
                "type": "object",
                "properties": {
                    "ui_schema":       {"type": "object"},
                    "api_schema":      {"type": "object"},
                    "db_schema":       {"type": "object"},
                    "auth_schema":     {"type": "object"},
                    "business_logic":  {"type": "object"},
                },
                "required": ["ui_schema","api_schema","db_schema","auth_schema","business_logic"]
            },
            "unresolvable": {
                "type": "array",
                "items": {"type": "string"},
            }
        },
        "required": ["repairs","patched_schemas","unresolvable"]
    }
}

SYSTEM = """You are a schema repair engine. Fix cross-layer consistency issues with minimal changes.

Priority:
1. API endpoint references non-existent DB table → add missing table OR fix db_table field
2. Role referenced but not defined → add to auth_schema.roles
3. UI api_field not in endpoint response → add field to response OR fix the reference
4. Business logic references non-existent endpoint → fix the id

Return complete patched schemas, not just diffs."""


def refine_and_resolve(schemas: dict, issues: list, intent: dict, design: dict = None) -> dict:  # noqa: ARG001
    if not issues:
        schemas["_meta"] = {
            "stage": "refine", "model": "skipped", "provider": "none",
            "latency_s": 0, "input_tokens": 0, "output_tokens": 0,
            "repairs_made": [], "unresolvable": []
        }
        return schemas

    schemas_clean = {k: v for k, v in schemas.items() if k != "_meta"}
    intent_clean  = {k: v for k, v in intent.items()  if k != "_meta"}

    result, meta = tool_call(
        complexity="simple",
        system=SYSTEM,
        user_message=(
            f"Fix these cross-layer issues:\n\n{json.dumps(issues, indent=2)}\n\n"
            f"CURRENT SCHEMAS:\n{json.dumps(schemas_clean, indent=2)}\n\n"
            f"INTENT (context):\n{json.dumps(intent_clean, indent=2)}"
        ),
        tool_name="apply_repairs",
        tool_schema=TOOL_SCHEMA,
        max_tokens=8000,
    )

    patched = result["patched_schemas"]
    patched["_meta"] = {
        "stage": "refine", **meta,
        "repairs_made": result.get("repairs", []),
        "unresolvable": result.get("unresolvable", []),
    }
    return patched
