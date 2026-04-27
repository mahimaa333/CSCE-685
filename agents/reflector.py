"""
classify the error and check if we should give up (same error repeating, code unchanged, etc)
"""
import re
from agents import generator
from agents import memory as memory_module
import config

# classify the error
def classify_error(error_type: str, error_message: str, stdout: str) -> str:
    if error_type and error_type in config.ERROR_CATEGORIES:
        return error_type

    if stdout and "ASSERTION_FAILED" in stdout:
        return "AssertionError"

    if stdout and "TEST_EXCEPTION" in stdout:
        return "UnknownError"

    if error_type:
        return error_type

    return "UnknownError"


def _is_module_error(error_type: str, error_message: str) -> str | None:
    if error_type != "ModuleNotFoundError":
        return None

    match = re.search(r"No module named ['\"](\w+)['\"]", error_message or "")
    if match:
        return match.group(1)
    return None

# build a summary of the error
def _build_error_summary(validation_result: dict) -> str:
    parts = []
    if validation_result.get("error_type"):
        parts.append(f"Error: {validation_result['error_type']}")
    if validation_result.get("error_message"):
        parts.append(f"Message: {validation_result['error_message'][:300]}")
    if validation_result.get("traceback"):
        parts.append(f"Traceback: {validation_result['traceback'][:500]}")
    if validation_result.get("stdout") and "ASSERTION_FAILED" in validation_result.get("stdout", ""):
        parts.append(f"Assertion: {validation_result['stdout'][:300]}")
    return "\n".join(parts)


def reflect_and_fix(
    problem_description: str,
    current_code: str,
    validation_result: dict,
    iteration: int,
    error_history: list[str],
    mode: str = config.MODE_BASELINE,
    memory_store=None,
) -> dict:

    error_type = classify_error(
        validation_result.get("error_type", ""),
        validation_result.get("error_message", ""),
        validation_result.get("stdout", ""),
    )
    error_summary = _build_error_summary(validation_result)

    # stopping condition checks

    # 1. reached the retry limit
    if iteration > config.MAX_RETRIES:
        return {
            "action": "stop",
            "code": None,
            "pip_module": None,
            "stop_reason": f"Max retries ({config.MAX_RETRIES}) exceeded",
            "error_type": error_type,
            "error_summary": error_summary,
            "memory_hits": [],
            "raw_response": "",
        }

    # 2. same error keeps happening 
    error_history.append(error_type)
    recent = error_history[-config.SAME_ERROR_REPEAT_LIMIT:]
    if len(recent) == config.SAME_ERROR_REPEAT_LIMIT and len(set(recent)) == 1:
        return {
            "action": "stop",
            "code": None,
            "pip_module": None,
            "stop_reason": f"Same error '{error_type}' repeated {config.SAME_ERROR_REPEAT_LIMIT} times",
            "error_type": error_type,
            "error_summary": error_summary,
            "memory_hits": [],
            "raw_response": "",
        }

    # if missing a module and to install something
    missing_module = _is_module_error(error_type, validation_result.get("error_message", ""))
    if missing_module:
        return {
            "action": "pip_install",
            "code": current_code,
            "pip_module": missing_module,
            "stop_reason": None,
            "error_type": error_type,
            "error_summary": error_summary,
            "memory_hits": [],
            "raw_response": "",
        }

    # check memory for similar past errors 
    memory_hits = []
    if mode == config.MODE_MEMORY and memory_store is not None:
        memory_hits = memory_store.query(
            error_summary,
            top_k=config.FAISS_TOP_K,
            threshold=config.FAISS_SIMILARITY_THRESHOLD,
        )

    # fix the error
    error_details = validation_result.get("traceback", "") or validation_result.get("error_message", "")
    if validation_result.get("stdout") and "ASSERTION_FAILED" in validation_result.get("stdout", ""):
        error_details += f"\n\nStdout (showing failed assertion): {validation_result['stdout']}"

    fix_result = generator.generate_fix(
        description=problem_description,
        buggy_code=current_code,
        error_type=error_type,
        error_details=error_details,
        memory_hints=memory_hits if memory_hits else None,
    )

    if not fix_result["success"]:
        return {
            "action": "stop",
            "code": None,
            "pip_module": None,
            "stop_reason": f"Gemini fix generation failed: {fix_result['error']}",
            "error_type": error_type,
            "error_summary": error_summary,
            "memory_hits": memory_hits,
            "raw_response": fix_result.get("raw_response", ""),
        }

    # 3. check if the model just returned the same code
    new_code = fix_result["code"]
    if config.CODE_UNCHANGED_STOP and new_code and new_code.strip() == current_code.strip():
        return {
            "action": "stop",
            "code": None,
            "pip_module": None,
            "stop_reason": "Gemini returned identical code — no progress",
            "error_type": error_type,
            "error_summary": error_summary,
            "memory_hits": memory_hits,
            "raw_response": fix_result["raw_response"],
        }

    return {
        "action": "fix",
        "code": new_code,
        "pip_module": None,
        "stop_reason": None,
        "error_type": error_type,
        "error_summary": error_summary,
        "memory_hits": memory_hits,
        "raw_response": fix_result["raw_response"],
    }
