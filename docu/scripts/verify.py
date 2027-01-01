#!/usr/bin/env python3
"""Verify a finished render: ffprobe streams, ebur128 loudness, and a frame strip."""
from __future__ import annotations

import argparse
import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def ffprobe(path: Path) -> dict:
    raw = subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)],
        text=True,
    )
    return json.loads(raw)


def ebur128(path: Path) -> tuple[str, str]:
    err = subprocess.run(
        ["ffmpeg", "-i", str(path), "-filter_complex", "ebur128=peak=true", "-f", "null", "-"],
        capture_output=True,
        text=True,
    ).stderr
    integrated = re.findall(r"I:\s+(-?\d+\.\d+)\s+LUFS", err)
    peak = re.findall(r"Peak:\s+(-?\d+\.\d+)\s+dBFS", err)
    return (integrated[-1] if integrated else "?", peak[-1] if peak else "?")


def frame_strip(path: Path, dest: Path, height: int) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    tile_h = 384 if height >= 1800 else 270
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-i",
            str(path),
            "-vf",
            f"fps=1,scale=216:{tile_h},tile=9x6",
            str(dest),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def check_one(path: Path, expect_w: int, expect_h: int) -> None:
    info = ffprobe(path)
    video = next(s for s in info["streams"] if s["codec_type"] == "video")
    audio = next(s for s in info["streams"] if s["codec_type"] == "audio")
    fps_num, fps_den = video.get("r_frame_rate", "0/1").split("/")
    fps = float(fps_num) / float(fps_den or 1)
    problems = []
    if video.get("codec_name") != "h264":
        problems.append(f"video codec {video.get('codec_name')}")
    if int(video.get("width", 0)) != expect_w or int(video.get("height", 0)) != expect_h:
        problems.append(f"size {video.get('width')}x{video.get('height')}")
    if abs(fps - 30) > 0.05:
        problems.append(f"fps {fps}")
    if video.get("pix_fmt") != "yuv420p":
        problems.append(f"pix_fmt {video.get('pix_fmt')}")
    if audio.get("codec_name") != "aac":
        problems.append(f"audio codec {audio.get('codec_name')}")
    if int(audio.get("sample_rate", 0)) != 48000:
        problems.append(f"sample_rate {audio.get('sample_rate')}")
    integrated, peak = ebur128(path)
    if integrated != "?" and abs(float(integrated) + 16.0) > 1.0:
        problems.append(f"loudness {integrated} LUFS")
    if peak != "?" and float(peak) > -1.0:
        problems.append(f"true peak {peak} dBTP")
    strip = ROOT / "out" / f"{path.stem}-strip.png"
    frame_strip(path, strip, expect_h)
    status = "OK" if not problems else "FAIL " + "; ".join(problems)
    print(f"{path.name}: {status} I={integrated} LUFS TP={peak} dBTP strip={strip}")
    if problems:
        raise SystemExit(1)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("files", nargs="*", type=Path)
    args = parser.parse_args()
    files = args.files or [
        ROOT / "out" / "orinoco-maracaibo-v3-9x16.mp4",
        ROOT / "out" / "orinoco-maracaibo-v3-4x5.mp4",
    ]
    sizes = {
        "9x16": (1080, 1920),
        "4x5": (1080, 1350),
    }
    for path in files:
        key = "4x5" if "4x5" in path.name else "9x16"
        check_one(path, *sizes[key])


if __name__ == "__main__":
    main()
