"""
Free trend signals, no API keys needed:
  - Google Trends via pytrends (unofficial but free and widely used)
  - Reddit's public .json endpoints (no auth required for read-only
    access to public subreddit listings)

These feed the LLM as context, not as a guarantee of "going viral" —
see the strategy notes in README.md about why no free, honest tool can
promise that.
"""

import requests

NICHE_SEED_TERMS = {
    "Personal Finance / Money Tips": ["budgeting tips", "saving money", "personal finance", "investing basics"],
}


def google_trends_signals(niche_name: str, geo: str = "") -> list:
    try:
        from pytrends.request import TrendReq
        pytrends = TrendReq(hl="en-US", tz=330)
        seeds = NICHE_SEED_TERMS.get(niche_name, [niche_name])
        pytrends.build_payload(seeds[:5], timeframe="now 7-d", geo=geo)
        related = pytrends.related_queries()
        signals = []
        for term, data in related.items():
            top = data.get("rising")
            if top is not None:
                signals.extend(top["query"].head(5).tolist())
        return list(dict.fromkeys(signals))[:15]  # dedupe, keep order
    except Exception as e:
        return [f"(Google Trends unavailable this run: {e})"]


def reddit_signals(subreddits: list) -> list:
    headers = {"User-Agent": "ig-content-research-bot/1.0"}
    signals = []
    for sub in subreddits:
        try:
            r = requests.get(
                f"https://www.reddit.com/r/{sub}/top.json?t=week&limit=10",
                headers=headers, timeout=10,
            )
            r.raise_for_status()
            for post in r.json()["data"]["children"]:
                title = post["data"].get("title")
                if title:
                    signals.append(title)
        except Exception:
            continue
    return signals[:20]


def collect_trend_signals(cfg: dict, reddit_subs: list = None) -> list:
    niche_name = cfg["niche"]["name"]
    signals = google_trends_signals(niche_name)
    if reddit_subs:
        signals += reddit_signals(reddit_subs)
    return signals
