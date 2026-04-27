import json
import os
import sys
import time
import argparse
import warnings
warnings.filterwarnings("ignore")

from dotenv import load_dotenv
load_dotenv()

from tqdm import tqdm

from data.loader import load_dataset_for_experiment
from orchestrator.graph import solve_problem
from agents.validator import SandboxValidator
from agents.memory import MemoryStore
from evaluation.metrics import compute_metrics, print_metrics, save_metrics, compare_modes
import config

# Run the self-healing loop on a batch of problems
def run_experiment(
    problems: list[dict],
    mode: str = config.MODE_BASELINE,
    memory_store: MemoryStore | None = None,
    verbose: bool = False,
) -> list[dict]:

    results = []

    print(f"\n{'='*70}")
    print(f"EXPERIMENT: mode={mode} | problems={len(problems)}")
    print(f"{'='*70}\n")

    start_time = time.time()

    with SandboxValidator() as sandbox:
        for i, problem in enumerate(tqdm(problems, desc=f"[{mode}]", ncols=80)):
            if verbose:
                print(f"\n[{i+1}/{len(problems)}] {problem['id']}")

            try:
                state = solve_problem(
                    problem=problem,
                    mode=mode,
                    memory_store=memory_store,
                    sandbox=sandbox,
                    verbose=verbose,
                )
                results.append(state.to_dict())
            except Exception as e:
                print(f"   ERROR on {problem['id']}: {type(e).__name__}: {e}")
                results.append({
                    "problem_id": problem["id"],
                    "final_status": "failed",
                    "total_iterations": 0,
                    "stop_reason": f"Fatal: {type(e).__name__}: {e}",
                    "error_history": [],
                    "memory_hits_used": 0,
                    "final_code": None,
                    "iteration_details": [],
                    "mode": mode,
                    "description": problem.get("description", "")[:200],
                    "entry_point": problem.get("entry_point", ""),
                })

            # throttle a bit to avoid getting rate-limited
            time.sleep(2)

    elapsed = time.time() - start_time
    print(f"\nExperiment completed in {elapsed:.1f}s ({elapsed/len(problems):.1f}s per problem)")

    return results


def save_results(results: list[dict], filepath: str):
    os.makedirs(os.path.dirname(filepath), exist_ok=True)
    with open(filepath, "w") as f:
        json.dump(results, f, indent=2)
    print(f"Results saved to {filepath}")


def main():
    parser = argparse.ArgumentParser(description="Self-Healing Framework - Experiment Runner")
    parser.add_argument("--mode", choices=["baseline", "memory", "both"], default="both",
                        help="which mode(s) to run (default: both)")
    parser.add_argument("--dataset", choices=["mbpp", "custom", "all"], default="all",
                        help="dataset to use (default: all)")
    parser.add_argument("--limit", type=int, default=None,
                        help="limit number of problems (for quick tests)")
    parser.add_argument("--verbose", action="store_true",
                        help="print per-problem details")
    parser.add_argument("--output-dir", default=config.RESULTS_DIR,
                        help=f"output directory (default: {config.RESULTS_DIR})")
    args = parser.parse_args()

    problems = load_dataset_for_experiment(
        use_sanitized=(args.dataset in ["mbpp", "all"]),
        use_custom=(args.dataset in ["custom", "all"]),
        limit=args.limit,
    )

    if not problems:
        print("No problems loaded. Check your dataset configuration.")
        sys.exit(1)

    timestamp = time.strftime("%Y%m%d_%H%M%S")

    # run baseline
    baseline_results = None
    baseline_metrics = None
    if args.mode in ["baseline", "both"]:
        baseline_results = run_experiment(problems, mode="baseline", verbose=args.verbose)

        baseline_dir = os.path.join(args.output_dir, "baseline")
        save_results(baseline_results, os.path.join(baseline_dir, f"results_{timestamp}.json"))

        baseline_metrics = compute_metrics(baseline_results, mode="baseline")
        save_metrics(baseline_metrics, os.path.join(baseline_dir, f"metrics_{timestamp}.json"))
        print_metrics(baseline_metrics)

    # run memory mode
    memory_results = None
    memory_metrics = None
    if args.mode in ["memory", "both"]:
        memory_store = MemoryStore()
        memory_store.clear()

        memory_results = run_experiment(
            problems, mode="memory", memory_store=memory_store, verbose=args.verbose
        )

        memory_store.save()

        memory_dir = os.path.join(args.output_dir, "memory")
        save_results(memory_results, os.path.join(memory_dir, f"results_{timestamp}.json"))

        memory_metrics = compute_metrics(memory_results, mode="memory")
        save_metrics(memory_metrics, os.path.join(memory_dir, f"metrics_{timestamp}.json"))
        print_metrics(memory_metrics)

    # compare 
    if args.mode == "both" and baseline_metrics and memory_metrics:
        comparison = compare_modes(baseline_metrics, memory_metrics)

        print(f"\n{'='*70}")
        print(f"COMPARISON: Baseline vs Memory")
        print(f"{'='*70}")
        print(f"  Pass@1:         baseline={comparison['baseline_pass_at_1']:.1%}  |  memory={comparison['memory_pass_at_1']:.1%}")
        print(f"  Pass@Reflect:   baseline={comparison['baseline_pass_at_reflect']:.1%}  |  memory={comparison['memory_pass_at_reflect']:.1%}")
        print(f"  Avg iters/fix:  baseline={comparison['baseline_avg_iters']}  |  memory={comparison['memory_avg_iters']}")
        print(f"  Iteration reduction with memory: {comparison['iteration_reduction']}")
        print(f"  Memory hits used: {comparison['memory_hits_used']}")
        print(f"{'='*70}\n")

        comp_path = os.path.join(args.output_dir, f"comparison_{timestamp}.json")
        os.makedirs(os.path.dirname(comp_path), exist_ok=True)
        with open(comp_path, "w") as f:
            json.dump(comparison, f, indent=2)
        print(f"Comparison saved to {comp_path}")


if __name__ == "__main__":
    main()
