"""
Computes the required metrics for result comparison.
Main metrics:
  - Pass@1: solved on first try (no reflection needed)
  - Pass@Reflect: solved after any number of fix attempts
  - avg iterations to fix, error breakdown, memory usage stats, etc.
"""
import json
import os
from collections import Counter


def compute_metrics(results: list[dict], mode: str = "") -> dict:
    total = len(results)
    if total == 0:
        return {"mode": mode, "total": 0, "error": "No results"}

    pass_first = sum(1 for r in results if r["final_status"] == "pass_first_try")
    pass_reflect = sum(1 for r in results if r["final_status"] == "pass_after_reflection")
    pass_total = pass_first + pass_reflect
    failed = sum(1 for r in results if r["final_status"] == "failed")

    pass_at_1 = pass_first / total
    pass_at_reflect = pass_total / total
    improvement = pass_at_reflect - pass_at_1

    # how many iterations did the successful reflections take
    reflection_iterations = [
        r["total_iterations"] for r in results
        if r["final_status"] == "pass_after_reflection"
    ]
    avg_iterations_to_fix = (
        sum(reflection_iterations) / len(reflection_iterations)
        if reflection_iterations else 0
    )
    max_iterations = max(reflection_iterations) if reflection_iterations else 0

    # same for failures 
    failed_iterations = [
        r["total_iterations"] for r in results
        if r["final_status"] == "failed"
    ]
    avg_iterations_failed = (
        sum(failed_iterations) / len(failed_iterations)
        if failed_iterations else 0
    )

    # types of errors 
    error_types = Counter()
    for r in results:
        for err in r.get("error_history", []):
            error_types[err] += 1

    # reasons it stopped
    stop_reasons = Counter()
    for r in results:
        if r.get("stop_reason"):
            stop_reasons[r["stop_reason"]] += 1

    # memory module stats
    total_memory_hits = sum(r.get("memory_hits_used", 0) for r in results)
    problems_with_memory = sum(1 for r in results if r.get("memory_hits_used", 0) > 0)

    return {
        "mode": mode,
        "total_problems": total,
        "pass_first_try": pass_first,
        "pass_after_reflection": pass_reflect,
        "pass_total": pass_total,
        "failed": failed,
        "pass_at_1": round(pass_at_1, 4),
        "pass_at_reflect": round(pass_at_reflect, 4),
        "improvement_over_pass1": round(improvement, 4),
        "avg_iterations_to_fix": round(avg_iterations_to_fix, 2),
        "max_iterations_to_fix": max_iterations,
        "avg_iterations_when_failed": round(avg_iterations_failed, 2),
        "error_type_distribution": dict(error_types.most_common()),
        "stop_reason_distribution": dict(stop_reasons.most_common()),
        "total_memory_hits_used": total_memory_hits,
        "problems_using_memory": problems_with_memory,
    }

# side by side comparison of baseline vs memory mode
def compare_modes(baseline_metrics: dict, memory_metrics: dict) -> dict:
    return {
        "baseline_pass_at_1": baseline_metrics.get("pass_at_1", 0),
        "memory_pass_at_1": memory_metrics.get("pass_at_1", 0),
        "baseline_pass_at_reflect": baseline_metrics.get("pass_at_reflect", 0),
        "memory_pass_at_reflect": memory_metrics.get("pass_at_reflect", 0),
        "reflect_improvement_baseline": baseline_metrics.get("improvement_over_pass1", 0),
        "reflect_improvement_memory": memory_metrics.get("improvement_over_pass1", 0),
        "baseline_avg_iters": baseline_metrics.get("avg_iterations_to_fix", 0),
        "memory_avg_iters": memory_metrics.get("avg_iterations_to_fix", 0),
        "iteration_reduction": round(
            baseline_metrics.get("avg_iterations_to_fix", 0)
            - memory_metrics.get("avg_iterations_to_fix", 0), 2
        ),
        "memory_hits_used": memory_metrics.get("total_memory_hits_used", 0),
        "problems_benefiting_from_memory": memory_metrics.get("problems_using_memory", 0),
    }


def print_metrics(metrics: dict):
    print(f"\n{'='*60}")
    print(f"METRICS - Mode: {metrics.get('mode', 'unknown')}")
    print(f"{'='*60}")
    print(f"  Total problems:          {metrics['total_problems']}")
    print(f"  Pass@1:                  {metrics['pass_first_try']}/{metrics['total_problems']} ({metrics['pass_at_1']:.1%})")
    print(f"  Pass@Reflect:            {metrics['pass_total']}/{metrics['total_problems']} ({metrics['pass_at_reflect']:.1%})")
    print(f"  Failed:                  {metrics['failed']}/{metrics['total_problems']}")
    print(f"  Improvement (reflect):   +{metrics['improvement_over_pass1']:.1%}")
    print(f"\n  Avg iterations to fix:   {metrics['avg_iterations_to_fix']}")
    print(f"  Max iterations to fix:   {metrics['max_iterations_to_fix']}")
    print(f"  Avg iters when failed:   {metrics['avg_iterations_when_failed']}")

    if metrics.get("total_memory_hits_used", 0) > 0:
        print(f"\n  Memory hits used:        {metrics['total_memory_hits_used']}")
        print(f"  Problems using memory:   {metrics['problems_using_memory']}")

    if metrics.get("error_type_distribution"):
        print(f"\n  Error distribution:")
        for err, count in sorted(metrics["error_type_distribution"].items(), key=lambda x: -x[1]):
            print(f"    {err}: {count}")
    print(f"{'='*60}\n")


def save_metrics(metrics: dict, filepath: str):
    os.makedirs(os.path.dirname(filepath), exist_ok=True)
    with open(filepath, "w") as f:
        json.dump(metrics, f, indent=2)
    print(f"Metrics saved to {filepath}")
