import shutil
import subprocess
from pathlib import Path

import pytest

from app.services.video_renderer import render_vertical_mp4


def _has_ffmpeg() -> bool:
    return shutil.which("ffmpeg") is not None and shutil.which("ffprobe") is not None


@pytest.mark.skipif(not _has_ffmpeg(), reason="ffmpeg not installed")
def test_render_smoke_png(tmp_path: Path) -> None:
    png = tmp_path / "in.png"
    # minimal valid 100x100 PNG (1x1 red pixel expanded conceptually — use tiny via PIL optional)
    # Use ffmpeg to generate test pattern instead
    subprocess.run(
        ["ffmpeg", "-y", "-f", "lavfi", "-i", "color=c=red:s=100x100", "-frames:v", "1", str(png)],
        check=True,
        capture_output=True,
    )
    out = tmp_path / "out.mp4"
    meta = render_vertical_mp4(input_path=png, output_path=out, duration_sec=2.0, hook_text="Hi")
    assert out.is_file()
    assert meta["width"] == 1080
    assert meta["height"] == 1920
