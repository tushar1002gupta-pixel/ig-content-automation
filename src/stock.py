"""
Free stock video footage: Pexels API as primary source, Pixabay as a
fallback. Both have free tiers that only require signing up for an API
key (no payment). Downloads vertical-friendly clips matching keywords
extracted from the topic.
"""

import os
import requests


def _pexels_search(query: str, api_key: str, per_page: int = 5) -> list:
    r = requests.get(
        "https://api.pexels.com/videos/search",
        headers={"Authorization": api_key},
        params={"query": query, "per_page": per_page, "orientation": "portrait"},
        timeout=15,
    )
    r.raise_for_status()
    urls = []
    for video in r.json().get("videos", []):
        files = sorted(video["video_files"], key=lambda f: f.get("height", 0), reverse=True)
        portrait = [f for f in files if f.get("height", 0) >= f.get("width", 1)]
        pick = portrait[0] if portrait else files[0]
        urls.append(pick["link"])
    return urls


def _pixabay_search(query: str, api_key: str, per_page: int = 5) -> list:
    r = requests.get(
        "https://pixabay.com/api/videos/",
        params={"key": api_key, "q": query, "per_page": per_page},
        timeout=15,
    )
    r.raise_for_status()
    urls = []
    for hit in r.json().get("hits", []):
        videos = hit.get("videos", {})
        pick = videos.get("large") or videos.get("medium") or videos.get("small")
        if pick:
            urls.append(pick["url"])
    return urls


def download_clips_for_topic(cfg: dict, keywords: list, out_dir: str, max_clips: int = 4) -> list:
    os.makedirs(out_dir, exist_ok=True)
    pexels_key = cfg["apis"].get("pexels_api_key", "")
    pixabay_key = cfg["apis"].get("pixabay_api_key", "")

    urls = []
    for kw in keywords:
        try:
            if pexels_key and not pexels_key.startswith("YOUR_"):
                urls += _pexels_search(kw, pexels_key, per_page=3)
        except Exception:
            pass
        if len(urls) < max_clips:
            try:
                if pixabay_key and not pixabay_key.startswith("YOUR_"):
                    urls += _pixabay_search(kw, pixabay_key, per_page=3)
            except Exception:
                pass
        if len(urls) >= max_clips:
            break

    paths = []
    for i, url in enumerate(urls[:max_clips]):
        dest = os.path.join(out_dir, f"clip_{i}.mp4")
        try:
            resp = requests.get(url, timeout=30)
            resp.raise_for_status()
            with open(dest, "wb") as f:
                f.write(resp.content)
            paths.append(dest)
        except Exception:
            continue
    return paths
