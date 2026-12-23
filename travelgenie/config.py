"""Paths and settings. Reads .env from the project root (no extra packages needed)."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
PROMPTS = ROOT / "prompts"
RESULTS = ROOT / "results"
UI = ROOT / "ui"


def _load_env():
    env_file = ROOT / ".env"
    if not env_file.exists():
        return
    for line in env_file.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        if key.startswith("export "):
            key = key[7:].strip()
        if key and not os.environ.get(key):
            os.environ[key] = value.strip().strip('"').strip("'")


_load_env()


def get(name, default=None):
    return os.environ.get(name, default)


GEMINI_API_KEY = get("GEMINI_API_KEY", "")
GEMINI_MODEL = get("GEMINI_MODEL", "gemini-3.5-flash")
HAIKU_MODEL = get("HAIKU_MODEL", "haiku")
JUDGE_MODEL = get("JUDGE_MODEL", "opus")
TEMPERATURE = float(get("TEMPERATURE", "0.2"))
MAX_OUTPUT_TOKENS = int(get("MAX_OUTPUT_TOKENS", "4096"))
CALL_DELAY_S = float(get("CALL_DELAY_S", "4"))
CLAUDE_BIN = get("CLAUDE_BIN", "claude")
