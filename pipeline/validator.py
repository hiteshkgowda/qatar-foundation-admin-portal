"""
Validation + Repair Engine (CORE)

Checks cross-layer consistency across all four schemas.
Returns a list of structured Issue objects that Stage 4 uses for targeted repair.

Checks performed:
  V01  API endpoint.db_table exists in db_schema.tables
  V02  API endpoint.roles[*] exist in auth_schema.roles
  V03  UI component.api_endpoint resolves to a valid endpoint id
  V04  UI field.api_field appears in the referenced endpoint's response.fields
  V05  business_logic.role_gate.required_role exists in auth_schema.roles
  V06  business_logic.premium_gate.api_endpoints[*] are valid endpoint ids
  V07  auth_schema.permissions[*].role exists in auth_schema.roles
  V08  db_schema.relations reference existing tables
  V09  auth_schema.middleware required_role (if set) exists in roles
  V10  Every design entity has a corresponding DB table
"""

from __future__ import annotations
from typing import Any


def _table_names(db_schema: dict) -> set[str]:
    return {t["name"] for t in db_schema.get("tables", [])}


def _role_names(auth_schema: dict) -> set[str]:
    return {r["name"] for r in auth_schema.get("roles", [])}


def _endpoint_index(api_schema: dict) -> dict[str, dict]:
    return {ep["id"]: ep for ep in api_schema.get("endpoints", [])}


def _issue(code: str, layer: str, path: str, message: str, context: Any = None) -> dict:
    return {
        "issue_id": code,
        "layer": layer,
        "path": path,
        "message": message,
        "context": context,
        "severity": "error" if code.startswith("V0") else "warning"
    }


def validate(schemas: dict, design: dict | None = None) -> list[dict]:
    issues: list[dict] = []

    ui = schemas.get("ui_schema", {})
    api = schemas.get("api_schema", {})
    db = schemas.get("db_schema", {})
    auth = schemas.get("auth_schema", {})
    biz = schemas.get("business_logic", {})

    tables = _table_names(db)
    roles = _role_names(auth)
    endpoints = _endpoint_index(api)

    # V01 – API endpoint.db_table exists in DB
    for ep in api.get("endpoints", []):
        dt = ep.get("db_table")
        if dt and dt not in tables:
            issues.append(_issue(
                "V01", "api_schema",
                f"endpoints[id={ep['id']}].db_table",
                f"Endpoint '{ep['id']}' references db_table '{dt}' which does not exist in db_schema.",
                {"endpoint_id": ep["id"], "missing_table": dt, "available_tables": sorted(tables)}
            ))

    # V02 – API endpoint roles exist in auth
    for ep in api.get("endpoints", []):
        for role in ep.get("roles", []):
            if role not in roles and role != "*":
                issues.append(_issue(
                    "V02", "api_schema",
                    f"endpoints[id={ep['id']}].roles",
                    f"Endpoint '{ep['id']}' references role '{role}' not defined in auth_schema.",
                    {"endpoint_id": ep["id"], "missing_role": role, "defined_roles": sorted(roles)}
                ))

    # V03 – UI component api_endpoint resolves
    for page in ui.get("pages", []):
        for comp in page.get("components", []):
            ae = comp.get("api_endpoint")
            if ae and ae not in endpoints:
                issues.append(_issue(
                    "V03", "ui_schema",
                    f"pages[id={page['id']}].components[id={comp['id']}].api_endpoint",
                    f"Component '{comp['id']}' on page '{page['id']}' references api_endpoint '{ae}' which doesn't exist.",
                    {"page_id": page["id"], "component_id": comp["id"], "missing_endpoint": ae}
                ))

    # V04 – UI field.api_field appears in endpoint response
    for page in ui.get("pages", []):
        for comp in page.get("components", []):
            ae = comp.get("api_endpoint")
            if ae and ae in endpoints:
                ep_response_fields = {f["name"] for f in endpoints[ae].get("response", {}).get("fields", [])}
                for field in comp.get("fields", []):
                    af = field.get("api_field")
                    if af and af not in ep_response_fields and ep_response_fields:
                        issues.append(_issue(
                            "V04", "ui_schema",
                            f"pages[id={page['id']}].components[id={comp['id']}].fields[name={field['name']}].api_field",
                            f"UI field '{field['name']}' maps api_field '{af}' but endpoint '{ae}' response has no such field.",
                            {"component_id": comp["id"], "api_field": af, "available": sorted(ep_response_fields)}
                        ))

    # V05 – Business logic role gates reference valid roles
    for gate in biz.get("role_gates", []):
        rr = gate.get("required_role")
        if rr and rr not in roles:
            issues.append(_issue(
                "V05", "business_logic",
                f"role_gates[feature={gate['feature']}].required_role",
                f"Role gate for '{gate['feature']}' requires role '{rr}' which is not defined.",
                {"feature": gate["feature"], "missing_role": rr}
            ))

    # V06 – Business logic premium gates reference valid endpoint ids
    for gate in biz.get("premium_gates", []):
        for ep_id in gate.get("api_endpoints", []):
            if ep_id and ep_id not in endpoints:
                issues.append(_issue(
                    "V06", "business_logic",
                    f"premium_gates[feature={gate['feature']}].api_endpoints",
                    f"Premium gate for '{gate['feature']}' references non-existent endpoint '{ep_id}'.",
                    {"feature": gate["feature"], "missing_endpoint": ep_id}
                ))

    # V07 – Auth permissions reference valid roles
    for perm in auth.get("permissions", []):
        if perm["role"] not in roles and perm["role"] != "*":
            issues.append(_issue(
                "V07", "auth_schema",
                f"permissions[role={perm['role']},resource={perm['resource']}].role",
                f"Permission entry references role '{perm['role']}' which is not defined.",
                {"missing_role": perm["role"]}
            ))

    # V08 – DB relations reference existing tables
    for rel in db.get("relations", []):
        for side in ("from_table", "to_table"):
            if rel.get(side) and rel[side] not in tables:
                issues.append(_issue(
                    "V08", "db_schema",
                    f"relations[{rel.get('from_table')}→{rel.get('to_table')}].{side}",
                    f"Relation references table '{rel[side]}' which does not exist.",
                    {"relation": rel, "missing_table": rel[side]}
                ))

    # V09 – Auth middleware required_role (if set) is a valid role
    for mw in auth.get("middleware", []):
        rr = mw.get("required_role")
        if rr and rr not in roles:
            issues.append(_issue(
                "V09", "auth_schema",
                f"middleware[path={mw['path_pattern']}].required_role",
                f"Middleware for '{mw['path_pattern']}' requires role '{rr}' which is not defined.",
                {"path_pattern": mw["path_pattern"], "missing_role": rr}
            ))

    # V10 – Every design entity has a DB table
    if design:
        for entity in design.get("entities", []):
            table_name = entity["name"].lower() + "s"  # simple pluralisation
            # accept exact match or plural match
            if entity["name"].lower() not in tables and table_name not in tables:
                issues.append(_issue(
                    "V10", "db_schema",
                    f"tables",
                    f"Design entity '{entity['name']}' has no corresponding table in db_schema.",
                    {"entity": entity["name"], "expected_table": table_name}
                ))

    return issues


def summarise(issues: list[dict]) -> dict:
    errors = [i for i in issues if i["severity"] == "error"]
    warnings = [i for i in issues if i["severity"] == "warning"]
    by_code: dict[str, int] = {}
    for i in issues:
        by_code[i["issue_id"]] = by_code.get(i["issue_id"], 0) + 1
    return {
        "total": len(issues),
        "errors": len(errors),
        "warnings": len(warnings),
        "by_code": by_code,
        "passed": len(errors) == 0
    }
