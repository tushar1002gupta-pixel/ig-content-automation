"""
Daily pipeline entry point. Run with:  python -m src.main

Flow:
  1. Poll Telegram for approve/reject taps on yesterday's drafts, log them.
  2. Gather trend signals (free) + (weekly) competitor notes (free, anonymous).
  3. Pick today's topic via Gemini, avoiding recent repeats.
  4. Generate reel script, caption, hashtags.
  5. Generate voiceover (edge-tts) + fetch stock footage (Pexels/Pixabay)
     + assemble the 30s reel (ffmpeg) with burned-in subtitles + music.
  6. Generate today's post (carousel or single image per the weekly mix).
  7. Send both to Telegram with Approve/Reject buttons.
  8. Save everything to data/history.json.
  9. On Sundays, also send a weekly strategy note.

Every step is wrapped so one failure (e.g. a stock-footage API hiccup)
doesn't take down the whole run; partial failures are reported to
Telegram so you know what to check.
"""

import os
import shutil
import traceback
from datetime import datetime

from .config import load_config
from . import history as hist
from . import trends, competitors, llm, tts, stock, video, carousel, telegram_bot


def _keywords_from_topic(topic: str) -> list:
    stop = {"the", "a", "an", "to", "of", "for", "and", "your", "you", "how", "why", "in", "on"}
    words = [w.strip(".,!?").lower() for w in topic.split()]
    return [w for w in words if w and w not in stop][:4] or [topic]


def run():
    cfg = load_config()
    work_dir = os.path.join(cfg["paths"]["output_dir"], datetime.now().strftime("%Y-%m-%d"))
    os.makedirs(work_dir, exist_ok=True)
    history = hist.load_history(cfg)
    log = []

    # 1. Poll approvals from previous runs
    try:
        for result in telegram_bot.poll_approvals(cfg):
            hist.mark_approval(history, result["message_id"], result["status"])
        hist.save_history(cfg, history)
    except Exception as e:
        log.append(f"Telegram approval polling failed (non-fatal): {e}")

    # 2. Trend + competitor signals
    trend_signals = []
    competitor_notes = ""
    try:
        trend_signals = trends.collect_trend_signals(cfg)
    except Exception as e:
        log.append(f"Trend collection failed (non-fatal): {e}")

    is_sunday = datetime.now().weekday() == 6
    try:
        if is_sunday:  # run the (rate-limit-sensitive) competitor check weekly, not daily
            raw_notes = competitors.fetch_competitor_notes(cfg["competitors"])
            competitor_notes = llm.summarize_competitor_notes(cfg, raw_notes)
            with open(os.path.join(cfg["paths"]["data_dir"], "competitor_notes.txt"), "w") as f:
                f.write(competitor_notes)
        elif os.path.exists(os.path.join(cfg["paths"]["data_dir"], "competitor_notes.txt")):
            with open(os.path.join(cfg["paths"]["data_dir"], "competitor_notes.txt")) as f:
                competitor_notes = f.read()
    except Exception as e:
        log.append(f"Competitor analysis failed (non-fatal): {e}")

    # 3. Pick today's topic
    reel_type = hist.next_content_type(cfg, history, "reel")
    post_type = hist.next_content_type(cfg, history, "post")
    avoid_topics = hist.recent_topics(history)
    topic_data = llm.pick_topic(cfg, trend_signals, competitor_notes, avoid_topics)
    topic, angle = topic_data["topic"], topic_data.get("angle", "")

    # 4. Script, caption, hashtags
    script_data = llm.generate_script(cfg, topic, angle, reel_type)
    caption = llm.generate_caption(cfg, topic, script_data["script"])
    avoid_tags = hist.recent_hashtags(history)
    hashtags_list = llm.generate_hashtags(cfg, topic, avoid_tags)

    # 5. Reel: voiceover -> stock footage -> assemble
    reel_sent = False
    try:
        voice_path = os.path.join(work_dir, "voice.mp3")
        boundaries = tts.generate_voiceover(script_data["script"], cfg["niche"]["voice"], voice_path)
        voice_duration = (boundaries[-1]["offset_s"] + boundaries[-1]["duration_s"]) if boundaries else 28.0

        srt_path = os.path.join(work_dir, "captions.srt")
        video.build_srt(boundaries, srt_path)

        clips_dir = os.path.join(work_dir, "clips")
        clip_paths = stock.download_clips_for_topic(cfg, _keywords_from_topic(topic), clips_dir)

        bg_path = video.build_background_video(
            clip_paths, voice_duration,
            *map(int, cfg["video"]["resolution"].split("x")),
            work_dir,
        )

        music_dir = cfg["paths"]["music_dir"]
        music_files = [f for f in os.listdir(music_dir)] if os.path.isdir(music_dir) else []
        music_path = os.path.join(music_dir, music_files[0]) if music_files else None

        reel_path = os.path.join(work_dir, "reel.mp4")
        video.assemble_reel(cfg, bg_path, voice_path, srt_path, music_path, reel_path)

        msg_id = telegram_bot.send_reel(cfg, reel_path, caption, hashtags_list)
        hist.add_entry(cfg, history, {
            "type": "reel", "content_type": reel_type, "topic": topic,
            "caption": caption, "hashtags": hashtags_list,
            "telegram_message_id": msg_id, "approval_status": "pending",
        })
        reel_sent = True
    except Exception:
        log.append(f"Reel generation failed:\n{traceback.format_exc()[-800:]}")

    # 6 & 7. Post (carousel or single image)
    try:
        if post_type == "carousel":
            slides_text = llm.generate_carousel_slides(cfg, topic, script_data["script"])
            slide_paths = carousel.build_carousel(slides_text, os.path.join(work_dir, "carousel"))
            msg_id = telegram_bot.send_carousel(cfg, slide_paths, caption, hashtags_list)
        else:
            img_path = carousel.build_single_image(script_data["hook"], os.path.join(work_dir, "single"))
            msg_id = telegram_bot.send_single_post(cfg, img_path, caption, hashtags_list)
        hist.add_entry(cfg, history, {
            "type": "post", "content_type": post_type, "topic": topic,
            "caption": caption, "hashtags": hashtags_list,
            "telegram_message_id": msg_id, "approval_status": "pending",
        })
    except Exception:
        log.append(f"Post generation failed:\n{traceback.format_exc()[-800:]}")

    # 9. Weekly strategy note
    if is_sunday:
        try:
            note = llm.generate_weekly_strategy(cfg, history["entries"][-14:])
            telegram_bot.send_text(cfg, f"Weekly strategy note:\n\n{note}")
        except Exception as e:
            log.append(f"Weekly strategy note failed (non-fatal): {e}")

    if log:
        try:
            telegram_bot.send_text(cfg, "Pipeline notes for today:\n\n" + "\n\n".join(log))
        except Exception:
            pass

    # Keep the output dir from growing forever on self-hosted runs
    if reel_sent:
        try:
            shutil.rmtree(os.path.join(work_dir, "clips"), ignore_errors=True)
        except Exception:
            pass


if __name__ == "__main__":
    run()
