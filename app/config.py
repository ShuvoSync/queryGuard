import os
from enum import StrEnum
from dotenv import load_dotenv

load_dotenv()

class Provider(StrEnum):
    OPENAI = "openai"
    OPENROUTER = "openrouter"
    ANTHROPIC = "anthropic"

LLM_API_KEY = os.getenv("LLM_API_KEY")
LLM_MODEL = os.getenv("LLM_MODEL") or "gpt-4o-mini"
LLM_BASE_URL = os.getenv("LLM_BASE_URL") or None
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")


def get_chat_provider() -> Provider:
    provider_name = os.getenv("LLM_PROVIDER", "openai").strip().lower() or "openai"
    return Provider(provider_name)


# Paths
PROJECT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(PROJECT_DIR, "data")
DB_PATH = os.path.join(DATA_DIR, "sample.db")
DOCS_DIR = os.path.join(DATA_DIR, "docs")

# SQL Guardrails
MAX_ROWS = 100
QUERY_TIMEOUT_SECONDS = 10
ALLOWED_TABLES = {"orders", "customers", "products", "support_tickets"}