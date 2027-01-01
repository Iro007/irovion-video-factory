#!/usr/bin/env python3
"""Color-grade documentary B-roll and extract real ambience from the same clips.

Place raw 9:16 clips in public/broll/:
  orinoco_hook.mp4, maracaibo_aerial.mp4, orinoco_delta.mp4,
  catatumbo_storm.mp4, venezuela_dusk.mp4

Writes graded_*.mp4 next to the sources and amb_*.wav under public/audio/.
No synthesized beeps, ticks, or whooshes.
"""
from __future__ import annotations

import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BROLL_DIR = ROOT / "public" / "broll"
AUDIO_DIR = ROOT / "public" / "audio"
CLIPS = ["orinoco_hook", "maracaibo_aerial", "orinoco_delta", "catatumbo_storm", "venezuela_dusk"]

GRADE = (
    "scale=1080:1920:force_original_aspect_ratio=increase,"
    "crop=1080:1920,fps=30,"
    "eq=contrast=1.10:brightness=-0.04:saturation=0.92,"
    "colorbalance=rs=-0.04:gs=0.02:bs=0.01:rm=-0.02:gm=0.01:bm=0.01"
)


def run(cmd: list[str]) -> None:
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def main() -> None:
    AUDIO_DIR.mkdir(parents=True, exist_ok=True)
    missing = [name for name in CLIPS if not (BROLL_DIR / f"{name}.mp4").exists()]
    if missing:
        raise SystemExit(f"Missing B-roll in {BROLL_DIR}: {', '.join(missing)}. See MEDIA.md.")

    for name in CLIPS:
        src = BROLL_DIR / f"{name}.mp4"
        dst = BROLL_DIR / f"graded_{name}.mp4"
        run(
            [
                "ffmpeg",
                "-y",
                "-i",
                str(src),
                "-vf",
                GRADE,
                "-an",
                "-c:v",
                "libx264",
                "-preset",
                "fast",
                "-crf",
                "18",
                "-pix_fmt",
                "yuv420p",
                str(dst),
            ]
        )
        amb_dst = AUDIO_DIR / f"amb_{name}.wav"
        run(
            [
                "ffmpeg",
                "-y",
                "-i",
                str(src),
                "-vn",
                "-af",
                "highpass=f=70,lowpass=f=6500,volume=0.8",
                "-ar",
                "48000",
                "-ac",
                "2",
                str(amb_dst),
            ]
        )
    print("BROLL_GRADED_OK")


if __name__ == "__main__":
    main()
