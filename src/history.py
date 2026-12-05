"""
Tracks what's already been posted so the pipeline doesn't repeat
topics or hashtags, and so the weekly report has something to read.

data/history.json shape:
{
  "entries": [
    {
      "date": "2026-12-05",
      "type": "reel",
      "content_type": "mistake",
      "topic": "...",
      "caption": "...",
      "hashtags": ["#...", ...],
      "telegram_message_id": 123,
      "approval_status": "pending" | "approved" | "rejected"
    },
    ...
  ]
}
"""

import json
from datetime import datetime, timezone
from pathlib import Path


def _history_path(cfg: dict) -> Path:
    return Path(cfg["paths"]["data_dir"]) / "history.json"


def load_history(cfg: dict) -> dict:
    path = _history_path(cfg)
    if not path.exists():
        return {"entries": []}
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def save_history(cfg: dict, history: dict) -> None:
    path = _history_path(cfg)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(history, f, indent=2, ensure_ascii=False)


def add_entry(cfg: dict, history: dict, entry: dict) -> dict:
    entry["date"] = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    history["entries"].append(entry)
    save_history(cfg, history)
    return entry


def recent_topics(history: dict, days: int = 21) -> list:
    """Topics used recently, so the LLM is told what to avoid repeating."""
    entries = history["entries"][-days:]
    return [e.get("topic", "") for e in entries if e.get("topic")]


def recent_hashtags(history: dict, limit: int = 60) -> list:
    tags = []
    for e in history["entries"][-14:]:
        tags.extend(e.get("hashtags", []))
    return tags[-limit:]


def next_content_type(cfg: dict, history: dict, kind: str) -> str:
    """
    Cycles through config content_mix lists (reel_types / post_types)
    based on how many of that kind have been posted so far.
    """
    mix = cfg["content_mix"][f"{kind}_types"]
    count = sum(1 for e in history["entries"] if e.get("type") == kind)
    return mix[count % len(mix)]


def pending_entries(history: dict) -> list:
    return [e for e in history["entries"] if e.get("approval_status") == "pending"]


def mark_approval(history: dict, telegram_message_id: int, status: str) -> bool:
    for e in history["entries"]:
        if e.get("telegram_message_id") == telegram_message_id:
            e["approval_status"] = status
            return True
    return False
