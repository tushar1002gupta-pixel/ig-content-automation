"""
Assembles the final 9:16 reel with ffmpeg:
  1. Normalizes stock clips to the target resolution and loops/trims
     them to cover the voiceover's duration.
  2. Builds an .srt subtitle file from edge-tts word-boundary timings
     (grouped into short on-screen chunks).
  3. Burns in subtitles and mixes voiceover + background music
     (music volume ducked well under the voice per config.yaml).

Requires the `ffmpeg` binary on PATH (installed via apt in CI/README,
not a Python package).
"""

import os
import subprocess
import math


def _run(cmd: list):
    result = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if result.returncode != 0:
        raise RuntimeError(f"ffmpeg failed: {result.stderr.decode(errors='ignore')[-2000:]}")


def _probe_duration(path: str) -> float:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", path],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE,
    )
    try:
        return float(out.stdout.decode().strip())
    except Exception:
        return 0.0


def build_srt(word_boundaries: list, out_path: str, words_per_chunk: int = 4):
    def fmt(seconds: float) -> str:
        h = int(seconds // 3600)
        m = int((seconds % 3600) // 60)
        s = seconds % 60
        return f"{h:02d}:{m:02d}:{s:06.3f}".replace(".", ",")

    lines = []
    idx = 1
    for i in range(0, len(word_boundaries), words_per_chunk):
        chunk = word_boundaries[i:i + words_per_chunk]
        if not chunk:
            continue
        start = chunk[0]["offset_s"]
        end = chunk[-1]["offset_s"] + chunk[-1]["duration_s"]
        text = " ".join(w["text"] for w in chunk).strip()
        if not text:
            continue
        lines.append(f"{idx}\n{fmt(start)} --> {fmt(end)}\n{text}\n")
        idx += 1

    with open(out_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))


def _normalize_clip(src: str, dest: str, width: int, height: int):
    _run([
        "ffmpeg", "-y", "-i", src,
        "-vf", f"scale={width}:{height}:force_original_aspect_ratio=increase,"
               f"crop={width}:{height},setsar=1",
        "-an", "-r", "30", dest,
    ])


def build_background_video(clip_paths: list, target_duration: float, width: int,
                            height: int, work_dir: str) -> str:
    """Normalizes clips, loops through them to cover target_duration, concats."""
    norm_paths = []
    for i, clip in enumerate(clip_paths):
        dest = os.path.join(work_dir, f"norm_{i}.mp4")
        _normalize_clip(clip, dest, width, height)
        norm_paths.append(dest)

    if not norm_paths:
        raise RuntimeError("No usable stock clips to build the background video.")

    # Repeat the list of clips until total duration covers target_duration
    seq = []
    total = 0.0
    i = 0
    while total < target_duration:
        clip = norm_paths[i % len(norm_paths)]
        seq.append(clip)
        total += _probe_duration(clip) or 3.0
        i += 1
        if i > 50:
            break  # safety valve

    concat_list = os.path.join(work_dir, "concat.txt")
    with open(concat_list, "w") as f:
        for c in seq:
            f.write(f"file '{os.path.abspath(c)}'\n")

    concatenated = os.path.join(work_dir, "background_raw.mp4")
    _run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", concat_list,
          "-c", "copy", concatenated])

    trimmed = os.path.join(work_dir, "background.mp4")
    _run(["ffmpeg", "-y", "-i", concatenated, "-t", f"{target_duration:.2f}",
          "-c", "copy", trimmed])
    return trimmed


def assemble_reel(cfg: dict, background_path: str, voice_path: str, srt_path: str,
                   music_path: str, out_path: str) -> str:
    v = cfg["video"]
    font = v["subtitle_font"]
    size = v["subtitle_font_size"]
    style = (
        f"FontName={font},FontSize={size},PrimaryColour=&H00FFFFFF,"
        f"OutlineColour=&H00000000,BorderStyle=1,Outline=3,"
        f"Alignment=2,MarginV=120"
    )

    inputs = ["-i", background_path, "-i", voice_path]
    has_music = music_path and os.path.exists(music_path)
    if has_music:
        inputs += ["-i", music_path]

    filter_parts = [f"subtitles={srt_path}:force_style='{style}'[vout]"]
    if has_music:
        filter_parts.append(
            f"[1:a]volume={v['voice_volume']}[voice];"
            f"[2:a]volume={v['music_volume']}[music];"
            f"[voice][music]amix=inputs=2:duration=first[aout]"
        )
        audio_map = "[aout]"
    else:
        filter_parts.append(f"[1:a]volume={v['voice_volume']}[aout]")
        audio_map = "[aout]"

    filter_complex = f"[0:v]{filter_parts[0]};{filter_parts[1]}" if has_music else \
                     f"[0:v]{filter_parts[0]};{filter_parts[1]}"

    cmd = ["ffmpeg", "-y"] + inputs + [
        "-filter_complex", filter_complex,
        "-map", "[vout]", "-map", audio_map,
        "-c:v", "libx264", "-c:a", "aac", "-shortest", out_path,
    ]
    _run(cmd)
    return out_path
