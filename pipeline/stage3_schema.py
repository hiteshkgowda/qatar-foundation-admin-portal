"""Stage 3 – Schema Generation  (most complex → powerful model)"""

import json, sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from llm_client import tool_call

TOOL_SCHEMA = {
    "description": "Generate complete UI, API, DB, Auth, and business-logic schemas.",
    "input_schema": {
        "type": "object",
        "properties": {
            "ui_schema": {
                "type": "object",
                "properties": {
                    "pages": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "id":           {"type": "string"},
                                "name":         {"type": "string"},
                                "route":        {"type": "string"},
                                "auth_required":{"type": "boolean"},
                                "roles":        {"type": "array", "items": {"type": "string"}},
                                "layout":       {"type": "string", "enum": ["full","sidebar","centered","split"]},
                                "components": {
                                    "type": "array",
                                    "items": {
                                        "type": "object",
                                        "properties": {
                                            "id":           {"type": "string"},
                                            "type":         {"type": "string"},
                                            "props":        {"type": "object"},
                                            "api_endpoint": {"type": ["string","null"]},
                                            "fields": {
                                                "type": "array",
                                                "items": {
                                                    "type": "object",
                                                    "properties": {
                                                        "name":       {"type": "string"},
                                                        "label":      {"type": "string"},
                                                        "input_type": {"type": "string"},
                                                        "api_field":  {"type": "string"},
                                                        "required":   {"type": "boolean"},
                                                        "validation": {"type": ["string","null"]},
                                                    },
                                                    "required": ["name","label","input_type","api_field","required"]
                                                }
                                            }
                                        },
                                        "required": ["id","type","props","api_endpoint","fields"]
                                    }
                                }
                            },
                            "required": ["id","name","route","auth_required","roles","layout","components"]
                        }
                    }
                },
                "required": ["pages"]
            },
            "api_schema": {
                "type": "object",
                "properties": {
                    "base_url":    {"type": "string"},
                    "auth_header": {"type": "string"},
                    "endpoints": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "id":               {"type": "string"},
                                "path":             {"type": "string"},
                                "method":           {"type": "string", "enum": ["GET","POST","PUT","PATCH","DELETE"]},
                                "summary":          {"type": "string"},
                                "auth_required":    {"type": "boolean"},
                                "roles":            {"type": "array", "items": {"type": "string"}},
                                "premium_required": {"type": "boolean"},
                                "db_table":         {"type": ["string","null"]},
                                "request_body":     {"type": ["object","null"]},
                                "response": {
                                    "type": "object",
                                    "properties": {
                                        "success_code": {"type": "integer"},
                                        "fields": {"type": "array", "items": {"type": "object", "properties": {"name":{"type":"string"},"type":{"type":"string"}}, "required":["name","type"]}}
                                    },
                                    "required": ["success_code","fields"]
                                }
                            },
                            "required": ["id","path","method","summary","auth_required","roles","premium_required","db_table","request_body","response"]
                        }
                    }
                },
                "required": ["base_url","auth_header","endpoints"]
            },
            "db_schema": {
                "type": "object",
                "properties": {
                    "dialect": {"type": "string", "enum": ["sqlite","postgresql","mysql"]},
                    "tables": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "name": {"type": "string"},
                                "columns": {
                                    "type": "array",
                                    "items": {
                                        "type": "object",
                                        "properties": {
                                            "name":        {"type": "string"},
                                            "type":        {"type": "string"},
                                            "nullable":    {"type": "boolean"},
                                            "primary_key": {"type": "boolean"},
                                            "unique":      {"type": "boolean"},
                                            "default":     {"type": ["string","null"]},
                                            "foreign_key": {"type": ["string","null"]},
                                        },
                                        "required": ["name","type","nullable","primary_key","unique"]
                                    }
                                },
                                "indexes": {
                                    "type": "array",
                                    "items": {
                                        "type": "object",
                                        "properties": {
                                            "name":    {"type": "string"},
                                            "columns": {"type": "array", "items": {"type": "string"}},
                                            "unique":  {"type": "boolean"},
                                        },
                                        "required": ["name","columns","unique"]
                                    }
                                }
                            },
                            "required": ["name","columns","indexes"]
                        }
                    },
                    "relations": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "from_table":    {"type": "string"},
                                "from_column":   {"type": "string"},
                                "to_table":      {"type": "string"},
                                "to_column":     {"type": "string"},
                                "relation_type": {"type": "string", "enum": ["one_to_one","one_to_many","many_to_many"]},
                            },
                            "required": ["from_table","from_column","to_table","to_column","relation_type"]
                        }
                    }
                },
                "required": ["dialect","tables","relations"]
            },
            "auth_schema": {
                "type": "object",
                "properties": {
                    "method":              {"type": "string", "enum": ["jwt","session","oauth2","api_key"]},
                    "token_expiry_hours":  {"type": "integer"},
                    "roles": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "name":             {"type": "string"},
                                "premium_required": {"type": "boolean"},
                                "inherits":         {"type": ["string","null"]},
                            },
                            "required": ["name","premium_required","inherits"]
                        }
                    },
                    "permissions": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "role":     {"type": "string"},
                                "resource": {"type": "string"},
                                "actions":  {"type": "array", "items": {"type": "string"}},
                            },
                            "required": ["role","resource","actions"]
                        }
                    },
                    "middleware": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "path_pattern":     {"type": "string"},
                                "auth_required":    {"type": "boolean"},
                                "required_role":    {"type": ["string","null"]},
                                "premium_required": {"type": "boolean"},
                            },
                            "required": ["path_pattern","auth_required","required_role","premium_required"]
                        }
                    }
                },
                "required": ["method","token_expiry_hours","roles","permissions","middleware"]
            },
            "business_logic": {
                "type": "object",
                "properties": {
                    "premium_gates": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "feature":       {"type": "string"},
                                "required_plan": {"type": "string"},
                                "api_endpoints": {"type": "array", "items": {"type": "string"}},
                                "ui_components": {"type": "array", "items": {"type": "string"}},
                            },
                            "required": ["feature","required_plan","api_endpoints","ui_components"]
                        }
                    },
                    "role_gates": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "feature":       {"type": "string"},
                                "required_role": {"type": "string"},
                                "api_endpoints": {"type": "array", "items": {"type": "string"}},
                            },
                            "required": ["feature","required_role","api_endpoints"]
                        }
                    },
                    "computed_fields": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "entity":  {"type": "string"},
                                "field":   {"type": "string"},
                                "formula": {"type": "string"},
                            },
                            "required": ["entity","field","formula"]
                        }
                    },
                    "triggers": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "event":     {"type": "string"},
                                "action":    {"type": "string"},
                                "condition": {"type": ["string","null"]},
                            },
                            "required": ["event","action","condition"]
                        }
                    }
                },
                "required": ["premium_gates","role_gates","computed_fields","triggers"]
            }
        },
        "required": ["ui_schema","api_schema","db_schema","auth_schema","business_logic"]
    }
}

SYSTEM = """You are a senior full-stack architect generating production-ready schemas.

Critical consistency rules (enforced strictly):
1. Every api_schema.endpoint.db_table must match a name in db_schema.tables
2. Every api_schema.endpoint.roles[*] must match a name in auth_schema.roles
3. Every ui component.api_endpoint must match an api_schema.endpoint.id
4. Every ui field.api_field must appear in the referenced endpoint's response.fields
5. Every business_logic gate role/endpoint references must exist
6. DB tables use snake_case; auth-only endpoints have db_table = null
7. Every entity from the design must have a DB table"""


def generate_schemas(intent: dict, design: dict) -> dict:
    intent_clean = {k: v for k, v in intent.items() if k != "_meta"}
    design_clean = {k: v for k, v in design.items() if k != "_meta"}
    result, meta = tool_call(
        complexity="complex",
        system=SYSTEM,
        user_message=(
            f"Generate complete schemas.\n\n"
            f"INTENT:\n{json.dumps(intent_clean, indent=2)}\n\n"
            f"DESIGN:\n{json.dumps(design_clean, indent=2)}"
        ),
        tool_name="generate_schemas",
        tool_schema=TOOL_SCHEMA,
        max_tokens=8000,
    )
    result["_meta"] = {"stage": "schema", **meta}
    return result
