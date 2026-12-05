"""
Free voiceover generation using edge-tts (uses Microsoft Edge's online
TTS voices, no API key, no account needed). Also exports word-boundary
timing so video.py can burn in roughly-synced subtitles.
"""

import asyncio
import edge_tts


async def _synthesize(text: str, voice: str, out_path: str) -> list:
    communicate = edge_tts.Communicate(text, voice)
    boundaries = []
    with open(out_path, "wb") as f:
        async for chunk in communicate.stream():
            if chunk["type"] == "audio":
                f.write(chunk["data"])
            elif chunk["type"] == "WordBoundary":
                boundaries.append({
                    "text": chunk["text"],
                    "offset_s": chunk["offset"] / 10_000_000,  # 100ns units -> seconds
                    "duration_s": chunk["duration"] / 10_000_000,
                })
    return boundaries


def generate_voiceover(text: str, voice: str, out_path: str) -> list:
    """Writes an mp3 to out_path, returns word boundary list for subtitles."""
    return asyncio.run(_synthesize(text, voice, out_path))
