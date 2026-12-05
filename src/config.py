"""
Loads config.yaml and layers environment variables on top of it, so
secrets can live in GitHub Actions repo secrets instead of the file.

Env var names (all optional, override config.yaml if set):
  TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID,
  GEMINI_API_KEY, PEXELS_API_KEY, PIXABAY_API_KEY
"""

import os
import yaml
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def load_config() -> dict:
    with open(ROOT / "config.yaml", "r", encoding="utf-8") as f:
        cfg = yaml.safe_load(f)

    overrides = {
        ("telegram", "bot_token"): "TELEGRAM_BOT_TOKEN",
        ("telegram", "chat_id"): "TELEGRAM_CHAT_ID",
        ("apis", "gemini_api_key"): "GEMINI_API_KEY",
        ("apis", "pexels_api_key"): "PEXELS_API_KEY",
        ("apis", "pixabay_api_key"): "PIXABAY_API_KEY",
    }
    for (section, key), env_name in overrides.items():
        val = os.environ.get(env_name)
        if val:
            cfg[section][key] = val

    # Resolve relative paths against the project root
    for key in cfg["paths"]:
        cfg["paths"][key] = str(ROOT / cfg["paths"][key])

    cfg["_root"] = str(ROOT)
    return cfg


def require(cfg: dict, section: str, key: str) -> str:
    val = cfg[section][key]
    if not val or str(val).startswith("YOUR_"):
        raise RuntimeError(
            f"Missing config value: {section}.{key}. "
            f"Set it in config.yaml or as an environment variable / repo secret."
        )
    return val
