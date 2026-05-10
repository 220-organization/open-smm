"""
Application settings from environment (and optional YAML for non-secret defaults).
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Optional

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent

# Local secrets and overrides: repo-root .env only (gitignored; not committed).
load_dotenv(BASE_DIR / ".env")


def _bool_env(name: str, default: bool = False) -> bool:
    v = os.environ.get(name)
    if v is None or v.strip() == "":
        return default
    s = v.strip().lower()
    if s in ("1", "true", "yes", "on"):
        return True
    if s in ("0", "false", "no", "off"):
        return False
    return default


def _yaml_config() -> dict[str, Any]:
    path = BASE_DIR / "app" / "config.yaml"
    if not path.is_file():
        return {}
    try:
        import yaml

        with open(path, encoding="utf-8") as f:
            data = yaml.safe_load(f) or {}
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


_yaml = _yaml_config()
_ai_yaml = (_yaml.get("ai_agent") or {}) if isinstance(_yaml.get("ai_agent"), dict) else {}


def read_ai_agent_enabled_from_env() -> Optional[bool]:
    v = os.environ.get("AI_AGENT_ENABLED")
    if v is None or v.strip() == "":
        return None
    s = v.strip().lower()
    if s in ("1", "true", "yes", "on"):
        return True
    if s in ("0", "false", "no", "off"):
        return False
    return None


def is_ai_agent_enabled() -> bool:
    from_env = read_ai_agent_enabled_from_env()
    if from_env is not None:
        return from_env
    return bool(_ai_yaml.get("enabled", True))


OPEN_SMM_SERVE_SPA = _bool_env("OPEN_SMM_SERVE_SPA", default=False)

DATABASE_URL = os.environ.get(
    "DATABASE_URL",
    "postgresql+asyncpg://opensmm:opensmm@127.0.0.1:5434/opensmm",
)

TELEGRAM_BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
TELEGRAM_SOURCE_CHAT_ID = int(os.environ["TELEGRAM_SOURCE_CHAT_ID"]) if os.environ.get("TELEGRAM_SOURCE_CHAT_ID") else 0
TELEGRAM_OWNER_CHAT_ID = int(os.environ["TELEGRAM_OWNER_CHAT_ID"]) if os.environ.get("TELEGRAM_OWNER_CHAT_ID") else 0

ANTHROPIC_API_URL = "https://api.anthropic.com/v1/chat/completions"
ANTHROPIC_API_KEY = (
    os.environ.get("ANTHROPIC_API_KEY", "").strip()
    or str(_ai_yaml.get("anthropic_api_key") or "").strip()
)

ANTHROPIC_MODEL_VISION = os.environ.get("ANTHROPIC_MODEL_VISION", "claude-sonnet-4-6").strip()
ANTHROPIC_MODEL_TEXT = os.environ.get("ANTHROPIC_MODEL_TEXT", "claude-sonnet-4-6").strip()
AI_AGENT_FEW_SHOT_LIMIT = int(os.environ.get("AI_AGENT_FEW_SHOT_LIMIT", "500"))
AI_AGENT_MAX_OUTPUT_TOKENS = int(os.environ.get("AI_AGENT_MAX_OUTPUT_TOKENS", "400"))

POSTIZ_BASE_URL = os.environ.get("POSTIZ_BASE_URL", "").rstrip("/")
POSTIZ_API_KEY = os.environ.get("POSTIZ_API_KEY", "").strip()
POSTIZ_INSTAGRAM_INTEGRATION_ID = os.environ.get("POSTIZ_INSTAGRAM_INTEGRATION_ID", "").strip()
POSTIZ_TIKTOK_INTEGRATION_ID = os.environ.get("POSTIZ_TIKTOK_INTEGRATION_ID", "").strip()
POSTIZ_INSTAGRAM_TYPE = os.environ.get("POSTIZ_INSTAGRAM_TYPE", "instagram").strip()
POSTIZ_INSTAGRAM_POST_TYPE = os.environ.get("POSTIZ_INSTAGRAM_POST_TYPE", "post").strip()

MUSIC_LIBRARY_DIR = Path(os.environ.get("MUSIC_LIBRARY_DIR", str(BASE_DIR / "data" / "music")))
JOBS_BASE_DIR = Path(os.environ.get("JOBS_BASE_DIR", str(BASE_DIR / "var" / "jobs")))
RENDER_DURATION_SEC = float(os.environ.get("RENDER_DURATION_SEC", "22"))

RATE_LIMIT_ENABLED = _bool_env("RATE_LIMIT_ENABLED", default=False)
RATE_LIMIT_PER_IP_PER_MINUTE = int(os.environ.get("RATE_LIMIT_PER_IP_PER_MINUTE", "120"))

PROCESSING_MESSAGE = "Processing new media into short video post..."
