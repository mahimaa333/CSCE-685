"""
Handles all the LLM calls for code generation and fixing.
"""
import re
import time
from openai import OpenAI
import config


def _get_client():
    return OpenAI(
        api_key=config.OPENROUTER_API_KEY,
        base_url=config.OPENROUTER_BASE_URL,
    )


# Prompt
SYSTEM_PROMPT = """You are an expert Python programmer. You write clean, correct, and efficient Python code.

RULES:
1. Return ONLY the Python code inside a single ```python``` code block.
2. Do NOT include any explanations, comments about your approach, or test code.
3. Do NOT include the test cases — only the function implementation.
4. Make sure the function signature matches exactly what is requested.
5. Handle edge cases (empty inputs, None values, boundary conditions).
6. Use only standard library imports unless the problem explicitly requires external packages.
"""

GENERATION_PROMPT_TEMPLATE = """Write a Python function to solve the following problem.

**Problem Description:**
{description}

**Function Signature:**
```python
{entry_point}
```

**Example Test Cases (for understanding, do NOT include in your answer):**
{test_cases}

Return ONLY the function implementation inside a ```python``` code block.
"""

REFLECTION_PROMPT_TEMPLATE = """The following Python code has a bug. Fix it.

**Problem Description:**
{description}

**Current (Buggy) Code:**
```python
{code}
```

**Error Type:** {error_type}

**Error Details:**
```
{error_details}
```

{memory_context}

Fix the code. Return ONLY the corrected function implementation inside a ```python``` code block.
"""

# retry config for rate limits
MAX_API_RETRIES = 3
RETRY_BASE_DELAY = 5

# Get the python code out of a markdown response.

def _extract_code(response_text: str) -> str | None:
   
    pattern = r"```python\s*\n(.*?)```"
    match = re.search(pattern, response_text, re.DOTALL)
    if match:
        return match.group(1).strip()

    pattern = r"```\s*\n(.*?)```"
    match = re.search(pattern, response_text, re.DOTALL)
    if match:
        return match.group(1).strip()

    return response_text.strip() if response_text else None

# Call the LLM
def _call_llm(prompt: str) -> str:

    client = _get_client()

    for attempt in range(MAX_API_RETRIES):
        try:
            response = client.chat.completions.create(
                model=config.LLM_MODEL,
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": prompt},
                ],
                temperature=config.GEMINI_TEMPERATURE,
                max_tokens=config.GEMINI_MAX_OUTPUT_TOKENS,
            )
            return response.choices[0].message.content

        except Exception as e:
            error_str = str(e)
            if "429" in error_str or "rate" in error_str.lower() or "quota" in error_str.lower():
                delay = RETRY_BASE_DELAY * (attempt + 1)
                print(f"   Rate limited, waiting {delay}s (attempt {attempt + 1}/{MAX_API_RETRIES})...")
                time.sleep(delay)
                continue
            elif "402" in error_str:
                # ran out of credits, wait longer and hope they refresh
                delay = RETRY_BASE_DELAY * (attempt + 1) * 2
                print(f"   Out of credits, waiting {delay}s (attempt {attempt + 1}/{MAX_API_RETRIES})...")
                time.sleep(delay)
                continue
            else:
                raise

    raise Exception(f"LLM API failed after {MAX_API_RETRIES} retries (rate limited)")

# Generate initial code for a problem
def generate_code(description: str, entry_point: str, test_cases: str) -> dict:

    prompt = GENERATION_PROMPT_TEMPLATE.format(
        description=description,
        entry_point=entry_point,
        test_cases=test_cases,
    )

    try:
        raw = _call_llm(prompt)
        code = _extract_code(raw)

        return {
            "code": code,
            "raw_response": raw,
            "success": code is not None,
            "error": None,
        }

    except Exception as e:
        return {
            "code": None,
            "raw_response": "",
            "success": False,
            "error": f"{type(e).__name__}: {e}",
        }

# Call the model to fix the code
def generate_fix(
    description: str,
    buggy_code: str,
    error_type: str,
    error_details: str,
    memory_hints: list[dict] | None = None,
) -> dict:
    
    # build the memory context block if we have any hints
    memory_context = ""
    if memory_hints:
        memory_context = "**Similar past errors and their successful fixes:**\n"
        for i, hint in enumerate(memory_hints, 1):
            memory_context += f"\n--- Past Fix #{i} ---\n"
            memory_context += f"Error: {hint.get('error_trace', 'N/A')[:500]}\n"
            memory_context += f"Fix:\n```python\n{hint.get('fix_code', 'N/A')}\n```\n"
        memory_context += "\nUse these past fixes as inspiration, but adapt to the current problem.\n"

    prompt = REFLECTION_PROMPT_TEMPLATE.format(
        description=description,
        code=buggy_code,
        error_type=error_type,
        error_details=error_details,
        memory_context=memory_context,
    )

    try:
        raw = _call_llm(prompt)
        code = _extract_code(raw)

        return {
            "code": code,
            "raw_response": raw,
            "success": code is not None,
            "error": None,
        }

    except Exception as e:
        return {
            "code": None,
            "raw_response": "",
            "success": False,
            "error": f"{type(e).__name__}: {e}",
        }
