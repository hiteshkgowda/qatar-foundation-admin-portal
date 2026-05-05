"""
AppCompiler — Pipeline API Server

Routes:
  GET  /                    → serve generator UI
  POST /api/generate        → run pipeline (streaming SSE)
  GET  /api/generate/stream → same but explicit SSE endpoint
  GET  /api/stats           → aggregate metrics
  GET  /api/health          → health check
  POST /api/evaluate        → run eval dataset (async)
"""

import json
import os
import time
import uuid
import traceback
from pathlib import Path
from flask import Flask, request, jsonify, Response, send_from_directory, stream_with_context

import metrics_store
from pipeline.stage1_intent import extract_intent
from pipeline.stage2_design import generate_design
from pipeline.stage3_schema import generate_schemas
from pipeline.stage4_refine import refine_and_resolve
from pipeline.validator import validate, summarise
from runtime_sim import validate_executability

app = Flask(__name__, static_folder="generator")

# ─── SSE helpers ──────────────────────────────────────────────────────────────

def sse(event: str, data: dict) -> str:
    payload = json.dumps(data, default=str)
    return f"event: {event}\ndata: {payload}\n\n"


# ─── Core pipeline runner ──────────────────────────────────────────────────────

def run_pipeline_streaming(prompt: str, run_id: str, cost_mode: str = "balanced"):
    """
    Generator that yields SSE events as each pipeline stage completes.

    cost_mode:
      "fast"     — use Haiku for all stages (cheapest, less accurate)
      "balanced" — Haiku for stages 1&4, Sonnet for stages 2&3 (default)
      "quality"  — Sonnet for all stages (best quality, higher cost)
    """
    metrics_store.start_run(run_id, prompt)

    # Patch model choice based on cost_mode
    if cost_mode == "fast":
        os.environ["OVERRIDE_MODEL_COMPLEX"] = "claude-haiku-4-5-20251001"
    elif cost_mode == "quality":
        os.environ["OVERRIDE_MODEL_SIMPLE"] = "claude-sonnet-4-6"
    else:
        os.environ.pop("OVERRIDE_MODEL_COMPLEX", None)
        os.environ.pop("OVERRIDE_MODEL_SIMPLE", None)

    result = {"run_id": run_id, "prompt": prompt}
    t_total = time.time()

    try:
        # ── Stage 1: Intent Extraction ─────────────────────────────────────
        yield sse("stage_start", {"stage": "intent", "message": "Extracting intent from prompt..."})
        intent = extract_intent(prompt)
        result["intent"] = intent
        m = intent.get("_meta", {})
        metrics_store.record_stage(run_id, "intent", m.get("model", ""), m.get("latency_s", 0),
                                   m.get("input_tokens", 0), m.get("output_tokens", 0))
        yield sse("stage_complete", {
            "stage": "intent",
            "data": {k: v for k, v in intent.items() if k != "_meta"},
            "meta": m
        })

        # ── Stage 2: System Design ──────────────────────────────────────────
        yield sse("stage_start", {"stage": "design", "message": "Designing application architecture..."})
        design = generate_design(intent)
        result["design"] = design
        m = design.get("_meta", {})
        metrics_store.record_stage(run_id, "design", m.get("model", ""), m.get("latency_s", 0),
                                   m.get("input_tokens", 0), m.get("output_tokens", 0))
        yield sse("stage_complete", {
            "stage": "design",
            "data": {k: v for k, v in design.items() if k != "_meta"},
            "meta": m
        })

        # ── Stage 3: Schema Generation ──────────────────────────────────────
        yield sse("stage_start", {"stage": "schema", "message": "Generating UI, API, DB, and Auth schemas..."})
        schemas = generate_schemas(intent, design)
        result["schemas"] = schemas
        m = schemas.get("_meta", {})
        metrics_store.record_stage(run_id, "schema", m.get("model", ""), m.get("latency_s", 0),
                                   m.get("input_tokens", 0), m.get("output_tokens", 0))
        yield sse("stage_complete", {
            "stage": "schema",
            "data": {k: v for k, v in schemas.items() if k != "_meta"},
            "meta": m
        })

        # ── Validation ─────────────────────────────────────────────────────
        yield sse("stage_start", {"stage": "validate", "message": "Running cross-layer validation..."})
        issues = validate(schemas, design)
        val_summary = summarise(issues)
        result["validation_issues"] = issues
        result["validation_summary"] = val_summary
        yield sse("validation_result", {
            "summary": val_summary,
            "issues": issues
        })

        # ── Stage 4: Refinement (conditional) ──────────────────────────────
        if issues:
            yield sse("stage_start", {
                "stage": "refine",
                "message": f"Repairing {len(issues)} consistency issue(s) (targeted repair, not full retry)..."
            })
        else:
            yield sse("stage_start", {
                "stage": "refine",
                "message": "Validation passed — no repairs needed."
            })

        refined = refine_and_resolve(schemas, issues, intent, design)
        result["refined"] = refined
        m = refined.get("_meta", {})
        metrics_store.record_stage(run_id, "refine", m.get("model", ""), m.get("latency_s", 0),
                                   m.get("input_tokens", 0), m.get("output_tokens", 0))

        repairs = m.get("repairs_made", [])
        yield sse("stage_complete", {
            "stage": "refine",
            "repairs": repairs,
            "unresolvable": m.get("unresolvable", []),
            "meta": m
        })

        # ── Post-repair validation ──────────────────────────────────────────
        if issues:
            final_issues = validate(refined, design)
            final_summary = summarise(final_issues)
        else:
            final_issues = []
            final_summary = val_summary
        result["final_validation_summary"] = final_summary

        # ── Runtime/Execution check ─────────────────────────────────────────
        yield sse("stage_start", {"stage": "runtime", "message": "Validating executability..."})
        exec_report = validate_executability(refined)
        result["execution_report"] = exec_report
        yield sse("execution_result", {"report": exec_report})

        # ── Final output ────────────────────────────────────────────────────
        total_latency = time.time() - t_total
        final_config = {k: v for k, v in refined.items() if k != "_meta"}

        output = {
            "run_id": run_id,
            "config": final_config,
            "validation": final_summary,
            "execution": exec_report,
            "repairs_made": len(repairs),
            "total_latency_s": round(total_latency, 2),
            "assumptions": intent.get("assumptions", []),
            "ambiguities": intent.get("ambiguities", []),
        }

        metrics_store.finish_run(run_id, result, success=True)
        yield sse("done", output)

    except Exception as e:
        tb = traceback.format_exc()
        metrics_store.finish_run(run_id, result, success=False, failure_reason=str(e))
        yield sse("error", {"message": str(e), "traceback": tb})


# ─── Routes ───────────────────────────────────────────────────────────────────

@app.route("/")
def index():
    return send_from_directory("generator", "index.html")


@app.route("/<path:filename>")
def static_files(filename):
    return send_from_directory("generator", filename)


@app.route("/api/generate", methods=["POST"])
def generate():
    data = request.get_json() or {}
    prompt = data.get("prompt", "").strip()
    cost_mode = data.get("cost_mode", "balanced")

    if not prompt:
        return jsonify({"error": "prompt is required"}), 400
    if len(prompt) > 4000:
        return jsonify({"error": "prompt must be under 4000 characters"}), 400

    run_id = uuid.uuid4().hex

    return Response(
        stream_with_context(run_pipeline_streaming(prompt, run_id, cost_mode)),
        mimetype="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
            "Access-Control-Allow-Origin": "*",
        }
    )


@app.route("/api/stats", methods=["GET"])
def stats():
    return jsonify(metrics_store.get_summary_stats())


@app.route("/api/health", methods=["GET"])
def health():
    from llm_client import provider_info
    info = provider_info()
    ready = bool(os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("GROQ_API_KEY"))
    return jsonify({
        "status": "ok" if ready else "degraded",
        "api_key_configured": ready,
        "version": "1.0.0",
        **info,
    })


@app.route("/api/evaluate", methods=["POST"])
def evaluate():
    """Run the evaluation dataset. Returns immediately with a job ID."""
    import threading
    from eval_dataset import ALL_PROMPTS, REAL_PROMPTS, EDGE_PROMPTS

    data = request.get_json() or {}
    category = data.get("category", "all")
    if category == "real":
        prompts = REAL_PROMPTS
    elif category == "edge":
        prompts = EDGE_PROMPTS
    else:
        prompts = ALL_PROMPTS

    job_id = uuid.uuid4().hex

    def run():
        import evaluator
        evaluator.run_eval(prompts, verbose=False)

    t = threading.Thread(target=run, daemon=True)
    t.start()

    return jsonify({
        "job_id": job_id,
        "message": f"Evaluation started for {len(prompts)} prompts. Check /api/stats for results.",
        "prompt_count": len(prompts)
    })


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5001))
    print(f"AppCompiler starting on http://localhost:{port}")
    app.run(debug=False, port=port, threaded=True)
