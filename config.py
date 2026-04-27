import os
from dotenv import load_dotenv

load_dotenv()

# API keys
E2B_API_KEY = os.environ.get("E2B_API_KEY")
OPENROUTER_API_KEY = os.environ.get("OPENROUTER_API_KEY")

# Using OpenRouter for api key
OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"
LLM_MODEL = "google/gemini-2.0-flash-001"
GEMINI_TEMPERATURE = 0.7  
GEMINI_MAX_OUTPUT_TOKENS = 1024

# Sandbox settings
SANDBOX_TIMEOUT_SECONDS = 30
SANDBOX_EXECUTE_TIMEOUT_S = 30 

# Self-healing loop limits
MAX_RETRIES = 5                
SAME_ERROR_REPEAT_LIMIT = 3 
MAX_WALL_CLOCK_SECONDS = 120
CODE_UNCHANGED_STOP = True 

# FAISS
EMBEDDING_MODEL = "all-MiniLM-L6-v2"
FAISS_SIMILARITY_THRESHOLD = 0.75
FAISS_TOP_K = 3
MEMORY_STORE_DIR = "memory_store"

# Dataset
MBPP_DATASET = "google-research-datasets/mbpp"
MBPP_SPLIT_SANITIZED = "sanitized"
MBPP_SPLIT_FULL = "full"
DATASET_DEV_SIZE = 50
CUSTOM_PROBLEMS_FILE = "data/custom_problems.json"

# Results
RESULTS_DIR = "results"
BASELINE_RESULTS_DIR = os.path.join(RESULTS_DIR, "baseline")
MEMORY_RESULTS_DIR = os.path.join(RESULTS_DIR, "memory")
THRESHOLD_SWEEP_DIR = os.path.join(RESULTS_DIR, "threshold_sweep")

# Error types 
ERROR_CATEGORIES = [
    "SyntaxError",
    "TypeError",
    "NameError",
    "IndexError",
    "ValueError",
    "KeyError",
    "AttributeError",
    "ModuleNotFoundError",
    "ZeroDivisionError",
    "RecursionError",
    "TimeoutError",
    "AssertionError",  
    "LogicError",
    "EmptyOutput",
    "UnknownError",
]

MODE_BASELINE = "baseline"   # no memory, just raw reflect
MODE_MEMORY = "memory"       # queries FAISS for similar past fixes
