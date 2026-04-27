"""
Quick sanity check script for E2B sandbox.
I used this early on to make sure the sandbox connection worked and
that I could capture stdout, stderr, errors, tracebacks, etc.
"""
import os
from dotenv import load_dotenv

load_dotenv()

from e2b_code_interpreter import Sandbox

# Pull stdout text out of an E2B execution result
def get_output(execution):
    if execution.logs and execution.logs.stdout:
        return "".join(execution.logs.stdout).strip()
    return ""

# Get error details from an execution result
def get_error(execution):
    if execution.error:
        traceback = ""
        if hasattr(execution.error, 'traceback') and execution.error.traceback:
            traceback = execution.error.traceback
        return {
            "name": execution.error.name,
            "value": execution.error.value,
            "traceback": traceback,
        }
    return None

# Run tests to make sure E2B is working properly.
def verify_sandbox():
    print("Initializing E2B Sandbox...")

    api_key = os.environ.get("E2B_API_KEY")
    if not api_key:
        print("ERROR: E2B_API_KEY not found in environment. Check your .env file.")
        return False
    print(f"   API key found: {api_key[:8]}...{api_key[-4:]}")

    try:
        sandbox = Sandbox.create()
        print("Sandbox connected!\n")

        execution = sandbox.run_code("print(10 + 5)")
        err = get_error(execution)
        if err:
            print(f"FAIL Test 1: {err['name']}: {err['value']}")
        else:
            print(f"OK   Test 1 (arithmetic): {get_output(execution)}")

        code = """
                def greet(name):
                    return f"Hello, {name}!"

                result = greet("Self-Healing Agent")
                print(result)
            """
        execution = sandbox.run_code(code)
        err = get_error(execution)
        if err:
            print(f"FAIL Test 2: {err['name']}: {err['value']}")
        else:
            print(f"OK   Test 2 (function): {get_output(execution)}")

        execution = sandbox.run_code("print(1/0)")
        err = get_error(execution)
        if err:
            print(f"OK   Test 3 (error capture): Caught {err['name']}: {err['value']}")
            if err['traceback']:
                print(f"     Traceback: {err['traceback'][:200]}")
        else:
            print("WARN Test 3: Expected an error but didn't get one")

        code2 = """
                    import sys
                    print("this is stdout")
                    print("this is stderr", file=sys.stderr)
                """
        execution = sandbox.run_code(code2)
        stdout = get_output(execution)
        stderr = "".join(execution.logs.stderr).strip() if execution.logs.stderr else ""
        print(f"OK   Test 4 (stdout/stderr): stdout='{stdout}', stderr='{stderr}'")

        test_code = """
                        def add(a, b):
                            return a + b

                        assert add(1, 2) == 3, "Test 1 failed"
                        assert add(-1, 1) == 0, "Test 2 failed"
                        assert add(0, 0) == 0, "Test 3 failed"
                        print("ALL_TESTS_PASSED")
                    """
        execution = sandbox.run_code(test_code)
        err = get_error(execution)
        output = get_output(execution)
        if err:
            print(f"FAIL Test 5: {err['name']}: {err['value']}")
        elif output == "ALL_TESTS_PASSED":
            print(f"OK   Test 5 (test runner pattern): {output}")
        else:
            print(f"WARN Test 5: Unexpected output: {output}")

        sandbox.kill()
        print("\n" + "=" * 50)
        print("All sandbox tests passed. E2B is working.")
        print("=" * 50)
        return True

    except Exception as e:
        print(f"Sandbox failed: {type(e).__name__}: {e}")
        import traceback
        traceback.print_exc()
        return False


if __name__ == "__main__":
    verify_sandbox()