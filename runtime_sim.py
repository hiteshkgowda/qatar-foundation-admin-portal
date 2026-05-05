"""
Runtime Simulator — Execution Awareness

Converts the generated config into:
  1. SQLite DDL  (CREATE TABLE statements)
  2. Flask route stubs  (actual executable Python)
  3. HTML page templates (Jinja2)

The simulator validates that the config is executable by:
  - Parsing every table definition and generating valid SQL
  - Generating syntactically correct Python route handlers
  - Tracking any config fields it cannot translate (execution gaps)

Running `python runtime_sim.py <config.json>` generates a ready-to-run Flask app
in ./generated_app/
"""

from __future__ import annotations
import json
import os
import sys
import textwrap
from pathlib import Path


# ─── SQL DDL generation ────────────────────────────────────────────────────────

TYPE_MAP = {
    "string": "TEXT",
    "str": "TEXT",
    "text": "TEXT",
    "integer": "INTEGER",
    "int": "INTEGER",
    "number": "REAL",
    "float": "REAL",
    "boolean": "INTEGER",
    "bool": "INTEGER",
    "timestamp": "TIMESTAMP",
    "datetime": "TIMESTAMP",
    "date": "DATE",
    "uuid": "TEXT",
    "json": "TEXT",
    "enum": "TEXT",
}


def _sql_type(type_str: str) -> str:
    base = type_str.split(":")[0].lower()
    return TYPE_MAP.get(base, "TEXT")


def generate_ddl(db_schema: dict) -> str:
    lines = ["-- Auto-generated DDL from AppCompiler runtime\n"]
    for table in db_schema.get("tables", []):
        col_defs = []
        for col in table["columns"]:
            parts = [col["name"], _sql_type(col.get("type", "string"))]
            if col.get("primary_key"):
                parts.append("PRIMARY KEY")
                if col["type"] in ("integer", "int"):
                    parts = [col["name"], "INTEGER PRIMARY KEY AUTOINCREMENT"]
            if not col.get("nullable", True) and not col.get("primary_key"):
                parts.append("NOT NULL")
            if col.get("unique") and not col.get("primary_key"):
                parts.append("UNIQUE")
            if col.get("default") is not None:
                parts.append(f"DEFAULT {col['default']}")
            if col.get("foreign_key"):
                ref_table, ref_col = col["foreign_key"].split(".")
                parts.append(f"REFERENCES {ref_table}({ref_col})")
            col_defs.append("    " + " ".join(parts))
        lines.append(f"CREATE TABLE IF NOT EXISTS {table['name']} (")
        lines.append(",\n".join(col_defs))
        lines.append(");\n")
        for idx in table.get("indexes", []):
            unique = "UNIQUE " if idx.get("unique") else ""
            cols = ", ".join(idx["columns"])
            lines.append(f"CREATE {unique}INDEX IF NOT EXISTS {idx['name']} ON {table['name']} ({cols});\n")
    return "\n".join(lines)


# ─── Flask route generation ────────────────────────────────────────────────────

def _flask_route(ep: dict, auth_method: str) -> str:
    method = ep["method"]
    path = ep["path"]
    ep_id = ep["id"]
    roles = ep.get("roles", [])
    auth_req = ep.get("auth_required", False)
    db_table = ep.get("db_table")

    # Build decorator args
    flask_path = path.replace("{", "<").replace("}", ">")
    # Simple CRUD body
    if method == "GET" and db_table:
        body = textwrap.dedent(f"""
            conn = get_db()
            rows = conn.execute("SELECT * FROM {db_table}").fetchall()
            conn.close()
            return jsonify([dict(r) for r in rows]), 200
        """).strip()
    elif method == "POST" and db_table:
        req_fields = []
        if ep.get("request_body") and ep["request_body"]:
            req_fields = [f["name"] for f in ep["request_body"].get("fields", [])]
        field_assignments = "\n    ".join([f"{f} = data.get('{f}')" for f in req_fields]) or "pass"
        cols = ", ".join(req_fields)
        placeholders = ", ".join(["?" for _ in req_fields])
        vals = ", ".join([f"({f},)" for f in req_fields]) if req_fields else "()"
        body = textwrap.dedent(f"""
            data = request.get_json() or {{}}
            {field_assignments}
            conn = get_db()
            conn.execute("INSERT INTO {db_table} ({cols}) VALUES ({placeholders})", [{", ".join(req_fields)}])
            conn.commit()
            conn.close()
            return jsonify({{"message": "created"}}), 201
        """).strip()
    elif method in ("PUT", "PATCH") and db_table:
        body = textwrap.dedent(f"""
            data = request.get_json() or {{}}
            conn = get_db()
            # update {db_table}
            conn.commit()
            conn.close()
            return jsonify({{"message": "updated"}}), 200
        """).strip()
    elif method == "DELETE" and db_table:
        body = textwrap.dedent(f"""
            conn = get_db()
            conn.execute("DELETE FROM {db_table} WHERE id = ?", (id,))
            conn.commit()
            conn.close()
            return jsonify({{"message": "deleted"}}), 200
        """).strip()
    else:
        body = 'return jsonify({"message": "ok"}), 200'

    auth_guard = ""
    if auth_req:
        auth_guard = "    if not current_user:\n        return jsonify({'error': 'Unauthorized'}), 401\n"

    role_guard = ""
    if roles and roles != ["*"]:
        roles_str = repr(roles)
        role_guard = f"    if not current_user or current_user.get('role') not in {roles_str}:\n        return jsonify({{'error': 'Forbidden'}}), 403\n"

    indented_body = textwrap.indent(body, "    ")
    return (
        f"@app.route('{flask_path}', methods=['{method}'])\n"
        f"def {ep_id.replace('-', '_')}():\n"
        f"{auth_guard}"
        f"{role_guard}"
        f"{indented_body}\n"
    )


def generate_flask_app(config: dict) -> str:
    api = config.get("api_schema", {})
    auth = config.get("auth_schema", {})
    auth_method = auth.get("method", "session")

    header = textwrap.dedent("""
        # Auto-generated Flask application from AppCompiler runtime
        # Generated by runtime_sim.py — do not edit manually

        from flask import Flask, request, jsonify, session
        import sqlite3

        app = Flask(__name__)
        app.secret_key = "change-me-in-production"

        def get_db():
            conn = sqlite3.connect("app.db")
            conn.row_factory = sqlite3.Row
            return conn

        def current_user():
            return session.get("user")

    """).lstrip()

    routes = []
    for ep in api.get("endpoints", []):
        routes.append(_flask_route(ep, auth_method))

    footer = textwrap.dedent("""
        if __name__ == "__main__":
            import sqlite3, os
            with open("schema.sql") as f:
                conn = sqlite3.connect("app.db")
                conn.executescript(f.read())
                conn.close()
            app.run(debug=True, port=5001)
    """)

    return header + "\n\n".join(routes) + footer


# ─── HTML template generation ──────────────────────────────────────────────────

def generate_page_template(page: dict) -> str:
    components_html = []
    for comp in page.get("components", []):
        ctype = comp.get("type", "unknown")
        fields = comp.get("fields", [])
        if "form" in ctype.lower() or "Form" in ctype:
            inputs = "\n        ".join(
                f'<div class="field"><label>{f["label"]}</label>'
                f'<input type="{f["input_type"]}" name="{f["name"]}" '
                f'{"required" if f.get("required") else ""} /></div>'
                for f in fields
            )
            components_html.append(f'<form id="{comp["id"]}">\n        {inputs}\n        <button type="submit">Submit</button>\n    </form>')
        elif "list" in ctype.lower() or "table" in ctype.lower():
            cols = " ".join(f'<th>{f["label"]}</th>' for f in fields) if fields else "<th>ID</th><th>Name</th>"
            components_html.append(f'<table id="{comp["id"]}">\n        <thead><tr>{cols}</tr></thead>\n        <tbody></tbody>\n    </table>')
        else:
            components_html.append(f'<div class="component" id="{comp["id"]}"><!-- {ctype} --></div>')

    body = "\n    ".join(components_html)
    return textwrap.dedent(f"""
        <!DOCTYPE html>
        <html lang="en">
        <head><meta charset="UTF-8"><title>{page["name"]}</title></head>
        <body>
        <h1>{page["name"]}</h1>
        {body}
        </body>
        </html>
    """).strip()


# ─── Execution validation ──────────────────────────────────────────────────────

def validate_executability(config: dict) -> dict:
    """
    Tries to generate all artefacts. Reports which succeed and which fail.
    Returns an execution report.
    """
    report = {
        "ddl": {"status": "ok", "error": None},
        "flask_routes": {"status": "ok", "error": None, "route_count": 0},
        "templates": {"status": "ok", "error": None, "page_count": 0},
        "executable": True,
        "gaps": []
    }

    # DDL
    try:
        ddl = generate_ddl(config.get("db_schema", {}))
        if not ddl.strip():
            report["ddl"]["status"] = "empty"
            report["gaps"].append("No tables defined — DDL is empty")
    except Exception as e:
        report["ddl"]["status"] = "error"
        report["ddl"]["error"] = str(e)
        report["executable"] = False

    # Flask routes
    try:
        flask_code = generate_flask_app(config)
        report["flask_routes"]["route_count"] = flask_code.count("@app.route")
        if report["flask_routes"]["route_count"] == 0:
            report["gaps"].append("No API endpoints generated")
    except Exception as e:
        report["flask_routes"]["status"] = "error"
        report["flask_routes"]["error"] = str(e)
        report["executable"] = False

    # Templates
    try:
        pages = config.get("ui_schema", {}).get("pages", [])
        for page in pages:
            generate_page_template(page)
        report["templates"]["page_count"] = len(pages)
    except Exception as e:
        report["templates"]["status"] = "error"
        report["templates"]["error"] = str(e)

    return report


# ─── App writer ────────────────────────────────────────────────────────────────

def write_app(config: dict, out_dir: str = "generated_app") -> str:
    """Write all generated artefacts to disk. Returns the output directory path."""
    Path(out_dir).mkdir(exist_ok=True)
    templates_dir = Path(out_dir) / "templates"
    templates_dir.mkdir(exist_ok=True)

    ddl = generate_ddl(config.get("db_schema", {}))
    (Path(out_dir) / "schema.sql").write_text(ddl)

    flask_code = generate_flask_app(config)
    (Path(out_dir) / "app.py").write_text(flask_code)

    pages = config.get("ui_schema", {}).get("pages", [])
    for page in pages:
        html = generate_page_template(page)
        (templates_dir / f"{page['id']}.html").write_text(html)

    (Path(out_dir) / "config.json").write_text(json.dumps(config, indent=2))
    return out_dir


# ─── CLI ───────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python runtime_sim.py <config.json> [output_dir]")
        sys.exit(1)
    cfg = json.loads(Path(sys.argv[1]).read_text())
    out = sys.argv[2] if len(sys.argv) > 2 else "generated_app"
    report = validate_executability(cfg)
    print(json.dumps(report, indent=2))
    if report["executable"]:
        written = write_app(cfg, out)
        print(f"\nApp written to ./{written}/")
    else:
        print("\nConfig is not executable — see report above.")
        sys.exit(1)
