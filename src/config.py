import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = BASE_DIR / "data"
DOCS_DIR = DATA_DIR / "docs"
PDFS_DIR = DATA_DIR / "pdfs"
JSON_DIR = DATA_DIR / "json"
SQL_DIR = DATA_DIR / "sql"
CSV_DIR = DATA_DIR / "csv"
SECURITY_DIR = DATA_DIR / "security"
INDEX_DIR = DATA_DIR / "index"

EMBEDDING_MODEL = "sentence-transformers/all-MiniLM-L6-v2"
CHUNK_SIZE_WORDS = 400
CHUNK_OVERLAP_WORDS = 50

SENSITIVITY_ORDER = ["public", "internal", "confidential", "restricted"]
ROLE_MAX_SENSITIVITY = {
    "HR": "confidential",
    "Finance": "confidential",
    "Legal": "restricted",
    "IT": "confidential",
    "Ops": "confidential",
    "Executive": "restricted",
    "Guest": "public",
}

# LLM provider configuration
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")

# Confidence thresholds
CONFIDENCE_HIGH = 0.65
CONFIDENCE_MEDIUM = 0.35
