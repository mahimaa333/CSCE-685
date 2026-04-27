"""
loads problems from MBPP (huggingface) and the custom JSON file,
"""
import json
import os
import re
from datasets import load_dataset
import config


def _extract_entry_point(test_case: str) -> str:
    match = re.search(r"assert\s+(\w+)\s*\(", test_case)
    if match:
        return match.group(1)
    return "solution"

# load the mbpp dataset
def load_mbpp_sanitized() -> list[dict]:
    print("Loading MBPP Sanitized dataset...")
    dataset = load_dataset(config.MBPP_DATASET, "sanitized", split="test")

    problems = []
    for item in dataset:
        task_id = item.get("task_id", 0)
        description = item.get("prompt", item.get("text", ""))
        test_list = item.get("test_list", [])
        code = item.get("code", "")

        entry_point = "solution"
        if test_list:
            entry_point = _extract_entry_point(test_list[0])
        elif code:
            match = re.search(r"def\s+(\w+)\s*\(", code)
            if match:
                entry_point = match.group(1)

        problems.append({
            "id": f"mbpp_sanitized_{task_id}",
            "description": description,
            "entry_point": entry_point,
            "test_cases": test_list,
            "source": "mbpp_sanitized",
            "original_code": code,
        })

    print(f"   Loaded {len(problems)} problems from MBPP Sanitized")
    return problems


def load_mbpp_full() -> list[dict]:
    print("Loading MBPP Full dataset...")
    dataset = load_dataset(config.MBPP_DATASET, "full", split="test")

    problems = []
    for item in dataset:
        task_id = item.get("task_id", 0)
        description = item.get("prompt", item.get("text", ""))
        test_list = item.get("test_list", [])
        code = item.get("code", "")

        entry_point = "solution"
        if test_list:
            entry_point = _extract_entry_point(test_list[0])
        elif code:
            match = re.search(r"def\s+(\w+)\s*\(", code)
            if match:
                entry_point = match.group(1)

        problems.append({
            "id": f"mbpp_full_{task_id}",
            "description": description,
            "entry_point": entry_point,
            "test_cases": test_list,
            "source": "mbpp_full",
            "original_code": code,
        })

    print(f"   Loaded {len(problems)} problems from MBPP Full")
    return problems

# load the custom json problem
def load_custom_problems() -> list[dict]:
    path = config.CUSTOM_PROBLEMS_FILE
    if not os.path.exists(path):
        print(f"   Custom problems file not found: {path}")
        return []

    print("Loading custom problems...")
    with open(path, "r") as f:
        custom = json.load(f)

    problems = []
    for i, item in enumerate(custom):
        problems.append({
            "id": f"custom_{i+1}",
            "description": item["description"],
            "entry_point": item.get("entry_point", "solution"),
            "test_cases": item["test_cases"],
            "source": "custom",
            "original_code": item.get("reference_code", ""),
        })

    print(f"   Loaded {len(problems)} custom problems")
    return problems


def load_dataset_for_experiment(
    use_sanitized: bool = True,
    use_custom: bool = True,
    limit: int | None = None,
) -> list[dict]:

    problems = []

    if use_sanitized:
        problems.extend(load_mbpp_sanitized())

    if use_custom:
        problems.extend(load_custom_problems())

    if limit:
        problems = problems[:limit]

    print(f"\nTotal problems for experiment: {len(problems)}")
    return problems
