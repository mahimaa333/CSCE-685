"""
This file runs generated code inside an E2B sandbox and checks whether it passes the test cases.
"""
import os
from e2b_code_interpreter import Sandbox
import config


# possible outcomes from running code in the sandbox
RESULT_PASS = "PASS"
RESULT_RUNTIME_ERROR = "RUNTIME_ERROR"
RESULT_LOGIC_ERROR = "LOGIC_ERROR"
RESULT_TIMEOUT = "TIMEOUT"
RESULT_EMPTY_OUTPUT = "EMPTY_OUTPUT"

# Classify python exception name to one of the known categories defined
def _classify_error(error_name: str) -> str:
    
    if error_name in config.ERROR_CATEGORIES:
        return error_name
    # catch various timeout-related exception names
    if "timeout" in error_name.lower() or "Timed" in error_name or "timed" in error_name.lower():
        return "TimeoutError"
    return "UnknownError"


def _build_test_code(generated_code: str, test_cases: list[str]) -> str:
    test_assertions = "\n".join(test_cases)

    full_code = f"""{generated_code}

# -- run test cases --
try:
{_indent(test_assertions, 4)}
    print("ALL_TESTS_PASSED")
except AssertionError as e:
    print(f"ASSERTION_FAILED: {{e}}")
except Exception as e:
    print(f"TEST_EXCEPTION: {{type(e).__name__}}: {{e}}")
"""
    return full_code

# utility function
def _indent(text: str, spaces: int) -> str:
    prefix = " " * spaces
    return "\n".join(prefix + line for line in text.split("\n"))


class SandboxValidator:

    def __init__(self):
        self._sandbox = None

    def __enter__(self):
        self._sandbox = Sandbox.create()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        if self._sandbox:
            try:
                self._sandbox.kill()
            except Exception:
                pass
        return False

    # un the code against the test cases in the sandbox and figure out what happened
    def validate(self, generated_code: str, test_cases: list[str]) -> dict:
        if not self._sandbox:
            raise RuntimeError("Sandbox not initialized. Use 'with SandboxValidator() as v:'")

        full_code = _build_test_code(generated_code, test_cases)

        try:
            execution = self._sandbox.run_code(
                full_code,
                timeout=config.SANDBOX_EXECUTE_TIMEOUT_S,
            )
        except Exception as e:
            # something went wrong at the sandbox level (timeout, network, etc)
            error_name = type(e).__name__
            if "timeout" in error_name.lower() or "timeout" in str(e).lower() or "timed" in str(e).lower():
                return {
                    "result": RESULT_TIMEOUT,
                    "stdout": "",
                    "stderr": "",
                    "error_type": "TimeoutError",
                    "error_message": str(e),
                    "traceback": "",
                    "executed_code": full_code,
                }
            return {
                "result": RESULT_RUNTIME_ERROR,
                "stdout": "",
                "stderr": "",
                "error_type": error_name,
                "error_message": str(e),
                "traceback": "",
                "executed_code": full_code,
            }

        # pull out stdout/stderr
        stdout = ""
        if execution.logs and execution.logs.stdout:
            stdout = "".join(execution.logs.stdout).strip()
        stderr = ""
        if execution.logs and execution.logs.stderr:
            stderr = "".join(execution.logs.stderr).strip()

        # did the code itself throw an exception
        if execution.error:
            error_name = execution.error.name if execution.error.name else "UnknownError"
            error_value = execution.error.value if execution.error.value else ""
            tb = ""
            if hasattr(execution.error, "traceback") and execution.error.traceback:
                tb = execution.error.traceback

            return {
                "result": RESULT_RUNTIME_ERROR,
                "stdout": stdout,
                "stderr": stderr,
                "error_type": _classify_error(error_name),
                "error_message": f"{error_name}: {error_value}",
                "traceback": tb,
                "executed_code": full_code,
            }

        if "ALL_TESTS_PASSED" in stdout:
            return {
                "result": RESULT_PASS,
                "stdout": stdout,
                "stderr": stderr,
                "error_type": None,
                "error_message": None,
                "traceback": None,
                "executed_code": full_code,
            }

        if "ASSERTION_FAILED" in stdout:
            return {
                "result": RESULT_LOGIC_ERROR,
                "stdout": stdout,
                "stderr": stderr,
                "error_type": "AssertionError",
                "error_message": stdout,
                "traceback": "",
                "executed_code": full_code,
            }

        if "TEST_EXCEPTION" in stdout:
            return {
                "result": RESULT_RUNTIME_ERROR,
                "stdout": stdout,
                "stderr": stderr,
                "error_type": "UnknownError",
                "error_message": stdout,
                "traceback": "",
                "executed_code": full_code,
            }

        if not stdout:
            return {
                "result": RESULT_EMPTY_OUTPUT,
                "stdout": "",
                "stderr": stderr,
                "error_type": "EmptyOutput",
                "error_message": "Code produced no output",
                "traceback": "",
                "executed_code": full_code,
            }

        # if the output doesn't match any of the markers
        return {
            "result": RESULT_LOGIC_ERROR,
            "stdout": stdout,
            "stderr": stderr,
            "error_type": "LogicError",
            "error_message": f"Unexpected output: {stdout[:500]}",
            "traceback": "",
            "executed_code": full_code,
        }

    def run_raw(self, code: str) -> dict:
        """Run arbitrary code (used for pip installs etc)."""
        try:
            execution = self._sandbox.run_code(code, timeout=config.SANDBOX_EXECUTE_TIMEOUT_S)
            stdout = ""
            if execution.logs and execution.logs.stdout:
                stdout = "".join(execution.logs.stdout).strip()
            stderr = ""
            if execution.logs and execution.logs.stderr:
                stderr = "".join(execution.logs.stderr).strip()
            return {
                "success": execution.error is None,
                "stdout": stdout,
                "stderr": stderr,
                "error": str(execution.error) if execution.error else None,
            }
        except Exception as e:
            return {
                "success": False,
                "stdout": "",
                "stderr": "",
                "error": f"{type(e).__name__}: {e}",
            }
