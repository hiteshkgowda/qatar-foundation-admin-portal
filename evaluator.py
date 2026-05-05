"""
Evaluation Framework

Runs the full pipeline against the 20-prompt dataset (10 real + 10 edge)
and reports:
  - success rate
  - validation pass rate
  - average latency
  - repairs per request
  - failure types
  - cost per request

Usage:
  python evaluator.py                   # run all 20 prompts
  python evaluator.py --category real   # run only real prompts
  python evaluator.py --category edge   # run only edge cases
  python evaluator.py --id real_01      # run a single prompt
  python evaluator.py --report          # print aggregate stats only
"""

import argparse
import json
import time
import uuid
import sys
import os

from eval_dataset import ALL_PROMPTS, REAL_PROMPTS, EDGE_PROMPTS
import metrics_store


def run_pipeline(prompt: str, run_id: str) -> dict:
    """Run the full generation pipeline and return result dict."""
    from pipeline.stage1_intent import extract_intent
    from pipeline.stage2_design import generate_design
    from pipeline.stage3_schema import generate_schemas
    from pipeline.stage4_refine import refine_and_resolve
    from pipeline.validator import validate, summarise
    from runtime_sim import validate_executability

    result = {"run_id": run_id, "prompt": prompt}

    # Stage 1
    intent = extract_intent(prompt)
    result["intent"] = intent
    m = intent.get("_meta", {})
    metrics_store.record_stage(run_id, "intent", m.get("model", ""), m.get("latency_s", 0),
                               m.get("input_tokens", 0), m.get("output_tokens", 0))

    # Stage 2
    design = generate_design(intent)
    result["design"] = design
    m = design.get("_meta", {})
    metrics_store.record_stage(run_id, "design", m.get("model", ""), m.get("latency_s", 0),
                               m.get("input_tokens", 0), m.get("output_tokens", 0))

    # Stage 3
    schemas = generate_schemas(intent, design)
    result["schemas"] = schemas
    m = schemas.get("_meta", {})
    metrics_store.record_stage(run_id, "schema", m.get("model", ""), m.get("latency_s", 0),
                               m.get("input_tokens", 0), m.get("output_tokens", 0))

    # Validate
    issues = validate(schemas, design)
    val_summary = summarise(issues)
    result["validation_issues"] = issues
    result["validation_summary"] = val_summary

    # Stage 4 (only if issues found)
    refined = refine_and_resolve(schemas, issues, intent, design)
    result["refined"] = refined
    m = refined.get("_meta", {})
    metrics_store.record_stage(run_id, "refine", m.get("model", ""), m.get("latency_s", 0),
                               m.get("input_tokens", 0), m.get("output_tokens", 0))

    # Re-validate after repair
    if issues:
        final_issues = validate(refined, design)
        final_summary = summarise(final_issues)
        result["final_validation_issues"] = final_issues
        result["final_validation_summary"] = final_summary
    else:
        result["final_validation_summary"] = val_summary

    # Execution check
    exec_report = validate_executability(refined)
    result["execution_report"] = exec_report

    return result


def check_expected(result: dict, expected: dict) -> dict:
    """Check result against expected fields for a test case."""
    intent = result.get("intent", {})
    design = result.get("design", {})
    db = result.get("refined", {}).get("db_schema", {})

    feature_hits = 0
    for feat in expected.get("expected_features", []):
        features_text = " ".join(str(f).lower() for f in intent.get("core_features", []))
        if any(word in features_text for word in feat.lower().split()):
            feature_hits += 1
    feature_score = feature_hits / max(len(expected.get("expected_features", [])), 1)

    role_hits = 0
    intent_roles = [r.lower() for r in intent.get("roles", [])]
    for role in expected.get("expected_roles", []):
        if any(role.lower() in r for r in intent_roles):
            role_hits += 1
    role_score = role_hits / max(len(expected.get("expected_roles", [])), 1)

    table_names = {t["name"].lower() for t in db.get("tables", [])}
    entity_hits = 0
    for entity in expected.get("expected_entities", []):
        if entity.lower() in table_names or entity.lower() + "s" in table_names:
            entity_hits += 1
    entity_score = entity_hits / max(len(expected.get("expected_entities", [])), 1)

    return {
        "feature_coverage": round(feature_score, 2),
        "role_coverage": round(role_score, 2),
        "entity_coverage": round(entity_score, 2),
        "overall_coverage": round((feature_score + role_score + entity_score) / 3, 2)
    }


def run_eval(prompts: list[dict], verbose: bool = True) -> list[dict]:
    results = []
    for i, entry in enumerate(prompts):
        run_id = f"{entry['id']}_{uuid.uuid4().hex[:8]}"
        print(f"\n[{i+1}/{len(prompts)}] {entry['id']} ({entry['category']}) — {entry['prompt'][:60]}...")

        metrics_store.start_run(run_id, entry["prompt"], entry["category"])
        t0 = time.time()
        success = True
        failure_reason = None
        result = {}

        try:
            result = run_pipeline(entry["prompt"], run_id)
            coverage = check_expected(result, entry)
            result["coverage"] = coverage
        except Exception as e:
            success = False
            failure_reason = str(e)
            result = {"error": str(e), "run_id": run_id}
            print(f"  ERROR: {e}")

        elapsed = time.time() - t0
        metrics_store.finish_run(run_id, result, success, failure_reason)

        val_summary = result.get("final_validation_summary", {})
        exec_ok = result.get("execution_report", {}).get("executable", False)
        repairs = len(result.get("refined", {}).get("_meta", {}).get("repairs_made", []) or [])
        coverage = result.get("coverage", {})

        status = "PASS" if success and exec_ok else "FAIL"
        print(f"  Status: {status} | Latency: {elapsed:.1f}s | Repairs: {repairs} | "
              f"Val errors: {val_summary.get('errors', 0)} | "
              f"Coverage: {coverage.get('overall_coverage', 0):.0%} | "
              f"Executable: {exec_ok}")

        results.append({
            "id": entry["id"],
            "category": entry["category"],
            "edge_type": entry.get("edge_type"),
            "status": status,
            "latency_s": round(elapsed, 2),
            "repairs": repairs,
            "validation_errors": val_summary.get("errors", 0),
            "executable": exec_ok,
            "coverage": coverage,
            "failure_reason": failure_reason,
        })

    return results


def print_report(results: list[dict], stats: dict):
    print("\n" + "="*70)
    print("EVALUATION REPORT")
    print("="*70)

    total = len(results)
    passed = sum(1 for r in results if r["status"] == "PASS")
    print(f"\nTotal runs:        {total}")
    print(f"Success rate:      {passed}/{total} ({passed/total*100:.0f}%)")
    print(f"Avg latency:       {stats.get('avg_latency_s', 0):.1f}s")
    print(f"Avg repairs/run:   {stats.get('avg_repairs_per_run', 0):.1f}")
    print(f"Avg val errors:    {stats.get('avg_validation_errors', 0):.1f}")
    print(f"Total cost:        ${stats.get('total_cost_usd', 0):.4f}")

    real_stats = stats.get("real_prompts", {})
    edge_stats = stats.get("edge_prompts", {})
    print(f"\nReal prompts:      {real_stats.get('count', 0)} runs, {real_stats.get('success_rate', 0):.0f}% pass")
    print(f"Edge cases:        {edge_stats.get('count', 0)} runs, {edge_stats.get('success_rate', 0):.0f}% pass")

    print("\nPer-run results:")
    print(f"{'ID':<12} {'Cat':<8} {'Status':<6} {'Lat':>6} {'Rep':>4} {'Cov':>5} {'Exec':>5}")
    print("-" * 55)
    for r in results:
        cov = r["coverage"].get("overall_coverage", 0) if r["coverage"] else 0
        print(f"{r['id']:<12} {r['category']:<8} {r['status']:<6} "
              f"{r['latency_s']:>5.1f}s {r['repairs']:>4} {cov:>4.0%} "
              f"{'Y' if r['executable'] else 'N':>5}")

    failures = [r for r in results if r["status"] == "FAIL"]
    if failures:
        print("\nFailures:")
        for r in failures:
            print(f"  {r['id']}: {r.get('failure_reason', 'unknown')[:80]}")

    print("="*70)


def main():
    parser = argparse.ArgumentParser(description="AppCompiler Evaluation Framework")
    parser.add_argument("--category", choices=["real", "edge", "all"], default="all")
    parser.add_argument("--id", help="Run a single prompt by ID")
    parser.add_argument("--report", action="store_true", help="Print aggregate stats only")
    parser.add_argument("--output", help="Save full results to JSON file")
    args = parser.parse_args()

    if args.report:
        stats = metrics_store.get_summary_stats()
        print(json.dumps(stats, indent=2))
        return

    if args.id:
        prompts = [p for p in ALL_PROMPTS if p["id"] == args.id]
        if not prompts:
            print(f"No prompt found with id '{args.id}'")
            sys.exit(1)
    elif args.category == "real":
        prompts = REAL_PROMPTS
    elif args.category == "edge":
        prompts = EDGE_PROMPTS
    else:
        prompts = ALL_PROMPTS

    results = run_eval(prompts)
    stats = metrics_store.get_summary_stats()
    print_report(results, stats)

    if args.output:
        with open(args.output, "w") as f:
            json.dump({"results": results, "stats": stats}, f, indent=2)
        print(f"\nResults saved to {args.output}")


if __name__ == "__main__":
    main()
