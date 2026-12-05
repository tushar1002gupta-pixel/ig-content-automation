"""
Sends drafts to you on Telegram using the raw Bot API (free, just
needs a bot token from @BotFather — no paid service). You tap
Approve/Reject on each draft, then post the approved file to Instagram
yourself. This script never posts to Instagram directly.

Approval capture: GitHub Actions runs are not long-lived processes, so
we don't wait for your tap in real time. Each day's run first polls
getUpdates for any button presses since the last run (offset tracked
in data/telegram_offset.json) and logs them against the matching
message id in history.json, before sending today's new drafts.
"""

import json
import os
import requests

from .config import require

API = "https://api.telegram.org/bot{token}/{method}"


def _url(cfg: dict, method: str) -> str:
    return API.format(token=require(cfg, "telegram", "bot_token"), method=method)


def _offset_path(cfg: dict) -> str:
    return os.path.join(cfg["paths"]["data_dir"], "telegram_offset.json")


def _load_offset(cfg: dict) -> int:
    path = _offset_path(cfg)
    if not os.path.exists(path):
        return 0
    with open(path) as f:
        return json.load(f).get("offset", 0)


def _save_offset(cfg: dict, offset: int):
    path = _offset_path(cfg)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        json.dump({"offset": offset}, f)


def poll_approvals(cfg: dict) -> list:
    """Returns [{"message_id": int, "status": "approved"/"rejected"}, ...]"""
    offset = _load_offset(cfg)
    r = requests.get(_url(cfg, "getUpdates"), params={"offset": offset, "timeout": 5}, timeout=15)
    r.raise_for_status()
    updates = r.json().get("result", [])

    results = []
    max_update_id = offset - 1
    for u in updates:
        max_update_id = max(max_update_id, u["update_id"])
        cq = u.get("callback_query")
        if not cq:
            continue
        data = cq.get("data", "")
        msg = cq.get("message", {})
        if data.startswith("approve:"):
            results.append({"message_id": msg.get("message_id"), "status": "approved"})
        elif data.startswith("reject:"):
            results.append({"message_id": msg.get("message_id"), "status": "rejected"})
        # acknowledge the button press so Telegram stops showing a spinner
        try:
            requests.post(_url(cfg, "answerCallbackQuery"),
                          json={"callback_query_id": cq["id"], "text": "Logged."}, timeout=10)
        except Exception:
            pass

    if updates:
        _save_offset(cfg, max_update_id + 1)
    return results


def _approval_keyboard(tag: str) -> dict:
    return {
        "inline_keyboard": [[
            {"text": "Approve", "callback_data": f"approve:{tag}"},
            {"text": "Reject", "callback_data": f"reject:{tag}"},
        ]]
    }


def send_reel(cfg: dict, video_path: str, caption: str, hashtags: list) -> int:
    full_caption = f"{caption}\n\n{' '.join(hashtags)}"
    with open(video_path, "rb") as f:
        r = requests.post(
            _url(cfg, "sendVideo"),
            data={
                "chat_id": require(cfg, "telegram", "chat_id"),
                "caption": full_caption[:1024],
                "reply_markup": json.dumps(_approval_keyboard("reel")),
            },
            files={"video": f},
            timeout=120,
        )
    r.raise_for_status()
    return r.json()["result"]["message_id"]


def send_carousel(cfg: dict, image_paths: list, caption: str, hashtags: list) -> int:
    full_caption = f"{caption}\n\n{' '.join(hashtags)}"
    files = {}
    media = []
    for i, path in enumerate(image_paths):
        key = f"photo{i}"
        files[key] = open(path, "rb")
        item = {"type": "photo", "media": f"attach://{key}"}
        if i == 0:
            item["caption"] = full_caption[:1024]
        media.append(item)
    try:
        r = requests.post(
            _url(cfg, "sendMediaGroup"),
            data={"chat_id": require(cfg, "telegram", "chat_id"), "media": json.dumps(media)},
            files=files,
            timeout=120,
        )
        r.raise_for_status()
        first_id = r.json()["result"][0]["message_id"]
    finally:
        for fh in files.values():
            fh.close()

    # send the approve/reject buttons as a small follow-up message, since
    # sendMediaGroup doesn't support inline keyboards directly
    requests.post(_url(cfg, "sendMessage"), data={
        "chat_id": require(cfg, "telegram", "chat_id"),
        "text": "Approve this carousel?",
        "reply_markup": json.dumps(_approval_keyboard("carousel")),
    }, timeout=15)
    return first_id


def send_single_post(cfg: dict, image_path: str, caption: str, hashtags: list) -> int:
    full_caption = f"{caption}\n\n{' '.join(hashtags)}"
    with open(image_path, "rb") as f:
        r = requests.post(
            _url(cfg, "sendPhoto"),
            data={
                "chat_id": require(cfg, "telegram", "chat_id"),
                "caption": full_caption[:1024],
                "reply_markup": json.dumps(_approval_keyboard("post")),
            },
            files={"photo": f},
            timeout=60,
        )
    r.raise_for_status()
    return r.json()["result"]["message_id"]


def send_text(cfg: dict, text: str):
    requests.post(_url(cfg, "sendMessage"), data={
        "chat_id": require(cfg, "telegram", "chat_id"),
        "text": text[:4096],
    }, timeout=15)
