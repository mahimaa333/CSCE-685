"""
Main self-healing loop.
"""
import time

from agents import generator, reflector
from agents.validator import SandboxValidator, RESULT_PASS
from agents.memory import MemoryStore
from orchestrator.state import ProblemState
import config

# Run the full self-healing loop on a single problem
def solve_problem(
    problem: dict,
    mode: str = config.MODE_BASELINE,
    memory_store: MemoryStore | None = None,
    sandbox: SandboxValidator | None = None,
    verbose: bool = True,
) -> ProblemState:

    state = ProblemState(
        problem_id=problem["id"],
        description=problem["description"],
        entry_point=problem["entry_point"],
        test_cases=problem["test_cases"],
        mode=mode,
    )

    start_time = time.time()
    owns_sandbox = sandbox is None

    if verbose:
        print(f"\n{'='*60}")
        print(f"Problem: {state.problem_id}")
        print(f"   Mode: {mode} | Entry point: {state.entry_point}")
        print(f"   Description: {state.description[:100]}...")
        print(f"{'='*60}")

    try:
        if owns_sandbox:
            sandbox = SandboxValidator()
            sandbox.__enter__()

        # generate initial code
        if verbose:
            print(f"\n[Iter 0] Generating initial code...")

        gen_result = generator.generate_code(
            description=state.description,
            entry_point=state.entry_point,
            test_cases="\n".join(state.test_cases),
        )

        if not gen_result["success"]:
            state.final_status = "failed"
            state.stop_reason = f"Initial generation failed: {gen_result['error']}"
            state.total_iterations = 0
            if verbose:
                print(f"   FAILED: {state.stop_reason}")
            return state

        state.current_code = gen_result["code"]
        state.code_history.append(state.current_code)

        if verbose:
            print(f"   Code generated ({len(state.current_code)} chars)")

        # validate and reflect loop
        for iteration in range(config.MAX_RETRIES + 1):
            state.iteration = iteration
            elapsed = time.time() - start_time

            if elapsed > config.MAX_WALL_CLOCK_SECONDS:
                state.final_status = "failed"
                state.stop_reason = f"Wall-clock timeout ({config.MAX_WALL_CLOCK_SECONDS}s)"
                state.total_iterations = iteration
                if verbose:
                    print(f"   TIMEOUT: {state.stop_reason}")
                break

            # run in sandbox
            if verbose:
                print(f"\n[Iter {iteration}] Validating...")

            val_result = sandbox.validate(state.current_code, state.test_cases)

            state.result = val_result["result"]
            state.stdout = val_result["stdout"]
            state.stderr = val_result["stderr"]
            state.error_type = val_result.get("error_type")
            state.error_message = val_result.get("error_message")
            state.traceback = val_result.get("traceback")

            state.iteration_details.append({
                "iteration": iteration,
                "result": val_result["result"],
                "error_type": val_result.get("error_type"),
                "error_message": (val_result.get("error_message") or "")[:300],
                "elapsed_seconds": round(elapsed, 2),
            })

            if verbose:
                print(f"   Result: {val_result['result']}", end="")
                if val_result.get("error_type"):
                    print(f" ({val_result['error_type']})", end="")
                print()

            # check if passed
            if val_result["result"] == RESULT_PASS:
                if iteration == 0:
                    state.final_status = "pass_first_try"
                else:
                    state.final_status = "pass_after_reflection"
                    # save the successful fix to memory for future use
                    if memory_store is not None and len(state.iteration_details) >= 2:
                        prev_error = state.iteration_details[-2]
                        error_summary = f"{prev_error.get('error_type', '')}: {prev_error.get('error_message', '')}"
                        memory_store.store(
                            error_trace=error_summary,
                            fix_code=state.current_code,
                            problem_id=state.problem_id,
                            error_type=prev_error.get("error_type", ""),
                        )
                        if verbose:
                            print(f"   Fix saved to memory")

                state.total_iterations = iteration
                state.stop_reason = "All tests passed"
                if verbose:
                    label = "PASS (first try)" if iteration == 0 else "FIXED via reflection"
                    print(f"   {label} (iteration {iteration})")
                break

            # if not, need to reflect and try to fix it
            if verbose:
                print(f"\n[Iter {iteration}] Reflecting on error...")

            reflect_result = reflector.reflect_and_fix(
                problem_description=state.description,
                current_code=state.current_code,
                validation_result=val_result,
                iteration=iteration + 1,
                error_history=state.error_history,
                mode=mode,
                memory_store=memory_store,
            )

            if reflect_result.get("memory_hits"):
                state.memory_hits_used += len(reflect_result["memory_hits"])
                state.memory_hits_total.extend(reflect_result["memory_hits"])
                if verbose:
                    print(f"   Used {len(reflect_result['memory_hits'])} memory hints")

            if reflect_result["action"] == "stop":
                state.final_status = "failed"
                state.stop_reason = reflect_result["stop_reason"]
                state.total_iterations = iteration + 1
                if verbose:
                    print(f"   STOPPING: {state.stop_reason}")
                break

            elif reflect_result["action"] == "pip_install":
                module = reflect_result["pip_module"]
                if verbose:
                    print(f"   Installing missing module: {module}")
                pip_result = sandbox.run_raw(f"import subprocess; subprocess.check_call(['pip', 'install', '{module}'])")
                if verbose:
                    status = "ok" if pip_result['success'] else "failed"
                    print(f"   pip install {module}: {status}")
                continue 

            elif reflect_result["action"] == "fix":
                state.current_code = reflect_result["code"]
                state.code_history.append(state.current_code)
                if verbose:
                    print(f"   Fix generated ({len(state.current_code)} chars)")

        else:
            state.final_status = "failed"
            state.stop_reason = f"Max retries ({config.MAX_RETRIES}) exhausted"
            state.total_iterations = config.MAX_RETRIES

    finally:
        if owns_sandbox and sandbox is not None:
            sandbox.__exit__(None, None, None)

    if verbose:
        elapsed = round(time.time() - start_time, 2)
        print(f"\n{'─'*60}")
        print(f"Result: {state.final_status} | Iterations: {state.total_iterations} | Time: {elapsed}s")
        if state.memory_hits_used > 0:
            print(f"   Memory hits used: {state.memory_hits_used}")
        print(f"{'─'*60}")

    return state
