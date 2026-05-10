"""
Render vertical 9:16 MP4 with Ken Burns on stills or scale+crop on video input (FFmpeg subprocess).
"""
from __future__ import annotations

import random
import shutil
import subprocess
from pathlib import Path
from typing import Any

from app import settings


def _pick_music_file() -> Path | None:
    d = settings.MUSIC_LIBRARY_DIR
    if not d.is_dir():
        return None
    candidates = [p for p in d.iterdir() if p.suffix.lower() in (".mp3", ".m4a", ".aac", ".wav")]
    if not candidates:
        return None
    return random.choice(candidates)


def render_vertical_mp4(
    *,
    input_path: Path,
    output_path: Path,
    duration_sec: float | None = None,
    hook_text: str = "",
) -> dict[str, Any]:
    """
    Produce 1080x1920 H.264 MP4. If input is image, Ken Burns via zoompan; if video, scale+crop.
    """
    duration = float(duration_sec or settings.RENDER_DURATION_SEC)
    duration = max(15.0, min(30.0, duration))
    output_path.parent.mkdir(parents=True, exist_ok=True)

    is_video = input_path.suffix.lower() in (".mp4", ".mov", ".webm", ".mkv")

    music = _pick_music_file()
    vf_image = (
        f"scale=2200:-1,zoompan=z='min(zoom+0.0012,1.35)':d={int(duration * 30)}"
        f":x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s=1080x1920:fps=30"
    )
    vf_video = "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920"

    draw = ""
    if hook_text:
        # Commas separate filters in -vf; escape them inside drawtext (and in enable= expression).
        safe = (
            hook_text.replace("\\", "\\\\")
            .replace(":", "\\:")
            .replace("'", "\\'")
            .replace("%", "\\%")
            .replace(",", "\\,")
        )[:80]
        draw = (
            f",drawtext=text='{safe}':fontcolor=white:fontsize=56:borderw=4:bordercolor=black"
            f":x=(w-text_w)/2:y=h*0.12:enable=lt(t\\,3)"
        )

    cmd: list[str]
    if is_video:
        cmd = [
            "ffmpeg",
            "-y",
            "-i",
            str(input_path),
            "-vf",
            vf_video + draw,
            "-t",
            str(duration),
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-an",
            str(output_path),
        ]
    else:
        cmd = [
            "ffmpeg",
            "-y",
            "-loop",
            "1",
            "-i",
            str(input_path),
            "-vf",
            vf_image + draw,
            "-t",
            str(duration),
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-an",
            str(output_path),
        ]

    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(f"ffmpeg failed: {proc.stderr[-2000:]}")

    if music and music.is_file():
        tmp_out = output_path.with_suffix(".tmp.mp4")
        shutil.move(str(output_path), str(tmp_out))
        cmd_simple = [
            "ffmpeg",
            "-y",
            "-i",
            str(tmp_out),
            "-stream_loop",
            "-1",
            "-i",
            str(music),
            "-filter:a",
            "volume=0.22",
            "-shortest",
            "-map",
            "0:v:0",
            "-map",
            "1:a:0",
            "-c:v",
            "copy",
            "-c:a",
            "aac",
            str(output_path),
        ]
        proc3 = subprocess.run(cmd_simple, capture_output=True, text=True)
        if proc3.returncode != 0:
            shutil.move(str(tmp_out), str(output_path))
        else:
            tmp_out.unlink(missing_ok=True)

    size = output_path.stat().st_size
    w, h, dur = _ffprobe_dims(output_path)
    return {"width": w, "height": h, "duration_sec": dur, "byte_size": size, "ffmpeg_cmd_preview": " ".join(cmd[:8]) + " ..."}


def _ffprobe_dims(path: Path) -> tuple[int, int, float]:
    def _one(args: list[str]) -> str:
        p = subprocess.run(
            ["ffprobe", "-v", "error", *args, "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
            capture_output=True,
            text=True,
        )
        return (p.stdout or "").strip()

    w_s = _one(["-select_streams", "v:0", "-show_entries", "stream=width"])
    h_s = _one(["-select_streams", "v:0", "-show_entries", "stream=height"])
    d_s = _one(["-show_entries", "format=duration"])
    try:
        w = int(w_s) if w_s else 1080
        h = int(h_s) if h_s else 1920
        dur = float(d_s) if d_s else float(settings.RENDER_DURATION_SEC)
    except ValueError:
        return 1080, 1920, float(settings.RENDER_DURATION_SEC)
    return w, h, dur
