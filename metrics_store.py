"""
SQLite-backed metrics store for tracking pipeline runs.
"""

import sqlite3
import json
import time
from pathlib import Path

DB_PATH = "metrics.db"


def _conn():
    c = sqlite3.connect(DB_PATH)
    c.row_factory = sqlite3.Row
    return c


def init():
    with _conn() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS runs (
                id              INTEGER PRIMARY KEY AUTOINCREMENT,
                run_id          TEXT NOT NULL,
                prompt          TEXT NOT NULL,
                category        TEXT DEFAULT 'adhoc',
                started_at      REAL NOT NULL,
                finished_at     REAL,
                total_latency_s REAL,
                success         INTEGER DEFAULT 0,
                validation_passed INTEGER DEFAULT 0,
                validation_errors INTEGER DEFAULT 0,
                repairs_made    INTEGER DEFAULT 0,
                retry_count     INTEGER DEFAULT 0,
                failure_reason  TEXT,
                stage_latencies TEXT,
                token_usage     TEXT,
                cost_estimate   REAL
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS stage_results (
                id      INTEGER PRIMARY KEY AUTOINCREMENT,
                run_id  TEXT NOT NULL,
                stage   TEXT NOT NULL,
                model   TEXT,
                latency_s REAL,
                input_tokens INTEGER,
                output_tokens INTEGER,
                status  TEXT DEFAULT 'ok',
                error   TEXT
            )
        """)


def start_run(run_id: str, prompt: str, category: str = "adhoc") -> None:
    with _conn() as conn:
        conn.execute(
            "INSERT INTO runs (run_id, prompt, category, started_at) VALUES (?, ?, ?, ?)",
            (run_id, prompt, category, time.time())
        )


def finish_run(run_id: str, result: dict, success: bool, failure_reason: str = None) -> None:
    now = time.time()
    meta_list = [result.get(stage, {}).get("_meta", {}) for stage in
                 ["intent", "design", "schemas", "refined"]]
    stage_latencies = {m.get("stage", "?"): m.get("latency_s", 0) for m in meta_list if m}
    token_usage = {m.get("stage", "?"): {
        "in": m.get("input_tokens", 0), "out": m.get("output_tokens", 0)
    } for m in meta_list if m}

    # Cost estimate using Anthropic pricing (approximate)
    # Haiku: $0.80/M input, $4/M output
    # Sonnet: $3/M input, $15/M output
    total_cost = 0.0
    for m in meta_list:
        model = m.get("model", "")
        if "haiku" in model:
            total_cost += m.get("input_tokens", 0) * 0.80 / 1_000_000
            total_cost += m.get("output_tokens", 0) * 4.0 / 1_000_000
        elif "sonnet" in model:
            total_cost += m.get("input_tokens", 0) * 3.0 / 1_000_000
            total_cost += m.get("output_tokens", 0) * 15.0 / 1_000_000

    val_summary = result.get("validation_summary", {})
    repairs = result.get("refined", {}).get("_meta", {}).get("repairs_made", [])

    with _conn() as conn:
        conn.execute(
            """UPDATE runs SET
                finished_at = ?, total_latency_s = ?, success = ?,
                validation_passed = ?, validation_errors = ?,
                repairs_made = ?, failure_reason = ?,
                stage_latencies = ?, token_usage = ?, cost_estimate = ?
            WHERE run_id = ?""",
            (
                now,
                now - conn.execute("SELECT started_at FROM runs WHERE run_id=?", (run_id,)).fetchone()["started_at"],
                1 if success else 0,
                1 if val_summary.get("passed") else 0,
                val_summary.get("errors", 0),
                len(repairs),
                failure_reason,
                json.dumps(stage_latencies),
                json.dumps(token_usage),
                total_cost,
                run_id
            )
        )


def record_stage(run_id: str, stage: str, model: str, latency: float,
                 in_tokens: int, out_tokens: int, status: str = "ok", error: str = None):
    with _conn() as conn:
        conn.execute(
            """INSERT INTO stage_results
               (run_id, stage, model, latency_s, input_tokens, output_tokens, status, error)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (run_id, stage, model, latency, in_tokens, out_tokens, status, error)
        )


def get_summary_stats() -> dict:
    with _conn() as conn:
        total = conn.execute("SELECT COUNT(*) FROM runs WHERE finished_at IS NOT NULL").fetchone()[0]
        if total == 0:
            return {"total_runs": 0}

        rows = conn.execute("""
            SELECT success, validation_passed, total_latency_s, repairs_made,
                   validation_errors, cost_estimate, category
            FROM runs WHERE finished_at IS NOT NULL
        """).fetchall()

        success_count = sum(1 for r in rows if r["success"])
        val_pass = sum(1 for r in rows if r["validation_passed"])
        avg_latency = sum(r["total_latency_s"] or 0 for r in rows) / total
        avg_repairs = sum(r["repairs_made"] or 0 for r in rows) / total
        total_cost = sum(r["cost_estimate"] or 0 for r in rows)
        avg_errors = sum(r["validation_errors"] or 0 for r in rows) / total

        real_rows = [r for r in rows if r["category"] == "real"]
        edge_rows = [r for r in rows if r["category"] == "edge"]

        return {
            "total_runs": total,
            "success_rate": round(success_count / total * 100, 1),
            "validation_pass_rate": round(val_pass / total * 100, 1),
            "avg_latency_s": round(avg_latency, 2),
            "avg_repairs_per_run": round(avg_repairs, 2),
            "avg_validation_errors": round(avg_errors, 2),
            "total_cost_usd": round(total_cost, 4),
            "real_prompts": {
                "count": len(real_rows),
                "success_rate": round(sum(1 for r in real_rows if r["success"]) / max(len(real_rows), 1) * 100, 1)
            },
            "edge_prompts": {
                "count": len(edge_rows),
                "success_rate": round(sum(1 for r in edge_rows if r["success"]) / max(len(edge_rows), 1) * 100, 1)
            }
        }


init()
