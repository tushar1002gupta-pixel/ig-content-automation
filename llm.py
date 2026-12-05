"""
Thin wrapper around the Gemini API (free tier, text only — see README
for why video generation is NOT used here). Every function returns
plain text or a parsed list; none of it reproduces anyone else's
writing, it only synthesizes new scripts/captions from topic/context
strings you pass in.
"""

import json
import re
import google.generativeai as genai

from .config import require

_MODEL = "gemini-3.5-flash-lite"  # fast + has a free tier; change in one place if needed


def _client(cfg: dict):
    genai.configure(api_key=require(cfg, "apis", "gemini_api_key"))
    return genai.GenerativeModel(_MODEL)


def _generate(cfg: dict, prompt: str) -> str:
    model = _client(cfg)
    resp = model.generate_content(prompt)
    return (resp.text or "").strip()


def pick_topic(cfg: dict, trend_signals: list, competitor_notes: str, avoid_topics: list) -> dict:
    """Returns {"topic": str, "angle": str} for today's content."""
    prompt = f"""
You help run a faceless Instagram account in this niche: {cfg['niche']['name']}.
Niche description: {cfg['niche']['description']}

Rising signals from Google Trends / Reddit this week:
{json.dumps(trend_signals, indent=2)}

Notes on what's working for similar accounts right now:
{competitor_notes or "(no competitor notes yet)"}

Topics already covered recently (do NOT repeat these):
{json.dumps(avoid_topics, indent=2)}

Pick ONE specific, narrow topic for today's short-form content (not a
broad category — something like "the 50/30/20 rule explained with one
example" rather than "budgeting"). Respond ONLY as JSON:
{{"topic": "...", "angle": "one sentence on the hook/angle to take"}}
"""
    raw = _generate(cfg, prompt)
    return _parse_json(raw, default={"topic": "money mistake to avoid", "angle": "direct warning"})


def generate_script(cfg: dict, topic: str, angle: str, content_type: str) -> dict:
    """
    content_type: one of mistake | howto | trend_reaction | story
    Returns {"hook": str, "script": str, "words": int}
    Target ~75-85 words total (~30s spoken) per the strategy discussed.
    """
    prompt = f"""
Write a {cfg['niche']['name']} short-form video script, type "{content_type}",
on this topic: "{topic}". Angle: {angle}

Rules:
- 75 to 85 words total, spoken, natural, second person ("you").
- First line must be a scroll-stopping hook (under 12 words).
- End with a "save this" or "follow for more" call to action.
- No emojis, no hashtags, no stage directions — just the words to speak.
- Plain, direct language. No filler, no "in conclusion" style wrap-ups.

Respond ONLY as JSON:
{{"hook": "first line", "script": "full spoken script including the hook"}}
"""
    raw = _generate(cfg, prompt)
    data = _parse_json(raw, default={"hook": topic, "script": topic})
    data["words"] = len(data.get("script", "").split())
    return data


def generate_caption(cfg: dict, topic: str, script: str) -> str:
    prompt = f"""
Write an Instagram caption (not the video script) for a reel about:
"{topic}". The spoken script was:
---
{script}
---
Caption rules: 1-3 short sentences, plain language, no emojis unless one
fits naturally, end with a soft call to action (e.g. "Save this for later").
Do not include hashtags — those are added separately.
Respond with the caption text only, nothing else.
"""
    return _generate(cfg, prompt)


def generate_hashtags(cfg: dict, topic: str, avoid_tags: list) -> list:
    h = cfg["hashtags"]
    prompt = f"""
Suggest hashtags for an Instagram reel about: "{topic}"
Niche: {cfg['niche']['name']}

Rules:
- Exactly {h['count_min']} to {h['count_max']} hashtags.
- Mix: 2 niche-specific tags, 1-2 topic-specific tags, leave room for a
  branded tag which will be added separately (don't invent one).
- Never suggest these generic tags: {', '.join(h['banned'])}.
- Avoid repeating any of these recently used tags if a fresher
  equivalent exists: {', '.join(avoid_tags[:30])}
- Prefer tags that plausibly sit in the
  {h['target_post_count_low']:,}-{h['target_post_count_high']:,} post
  range (mid-sized, not mega-generic, not dead). You don't have live
  counts — use judgement, the user will spot-check each tag in the
  Instagram search bar before posting.

Respond ONLY as a JSON list of lowercase hashtags with the # symbol,
e.g. ["#personalfinance", "#moneytips101"]
"""
    raw = _generate(cfg, prompt)
    tags = _parse_json(raw, default=[])
    if not isinstance(tags, list):
        tags = []
    tags = [t for t in tags if t.lower().lstrip("#") not in h["banned"]]
    tags = tags[: h["count_max"] - 1]  # leave a slot for the branded tag
    tags.append(h["branded"])
    return tags


def generate_carousel_slides(cfg: dict, topic: str, script: str) -> list:
    prompt = f"""
Turn this topic into a 5-slide Instagram carousel outline.
Topic: "{topic}"
Related reel script for context: {script}

Slide 1: bold hook/title (under 10 words).
Slides 2-4: one idea per slide, short (under 18 words each).
Slide 5: a "save this" closing line.

Respond ONLY as a JSON list of 5 short strings, one per slide.
"""
    raw = _generate(cfg, prompt)
    slides = _parse_json(raw, default=[topic])
    return slides if isinstance(slides, list) else [topic]


def summarize_competitor_notes(cfg: dict, raw_notes: str) -> str:
    if not raw_notes.strip():
        return ""
    prompt = f"""
Summarize these raw public post stats from competitor accounts in the
{cfg['niche']['name']} niche into 3-5 bullet observations about what
format/posting pattern seems to be working (e.g. posting frequency,
which post types get more engagement). Don't invent numbers that
aren't in the data.

Raw data:
{raw_notes}
"""
    return _generate(cfg, prompt)


def generate_weekly_strategy(cfg: dict, history_entries: list) -> str:
    prompt = f"""
Here is this week's posting history for a {cfg['niche']['name']}
Instagram account (topics, types, and Telegram approval status —
approved/rejected is the user's own judgement on quality):
{json.dumps(history_entries, indent=2)}

Write a short weekly strategy note (under 150 words):
- which topics/types got approved vs rejected, and what that suggests
- one thing to try next week
- one thing to drop
Plain language, no "in conclusion" style wrap-up.
"""
    return _generate(cfg, prompt)


def _parse_json(raw: str, default):
    """Gemini sometimes wraps JSON in ```json fences — strip and parse."""
    cleaned = re.sub(r"^```(json)?|```$", "", raw.strip(), flags=re.MULTILINE).strip()
    try:
        return json.loads(cleaned)
    except Exception:
        return default
