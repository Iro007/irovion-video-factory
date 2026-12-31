"""FFmpeg assembly: karaoke .ass subtitles, two-pass -16 LUFS loudnorm, H.264/AAC 1080x1920@30fps."""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path
from typing import Any


def _ass_ts(sec: float) -> str:
    sec = max(0.0, sec)
    h = int(sec // 3600)
    m = int((sec % 3600) // 60)
    s = int(sec % 60)
    cs = int(round((sec - int(sec)) * 100))
    if cs == 100:
        s += 1
        cs = 0
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def build_karaoke_ass(words: list[dict[str, Any]], out_ass: Path, words_per_line: int = 4) -> Path:
    """Build karaoke-style .ass subtitles (highlight #B8E62E on #0D261F pill, Plus Jakarta Sans)."""
    # ASS colors are &HAABBGGRR:
    # Lime #B8E62E -> &H002EE6B8
    # Ivory #F7F5EE -> &H00EEF5F7
    # Dark box #0D261F with slight alpha -> &H221F260D
    header = """[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Karaoke,Plus Jakarta Sans,54,&H002EE6B8,&H00EEF5F7,&H221F260D,&H221F260D,-1,0,0,0,100,100,0,0,3,18,0,2,72,72,210,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    lines = [header]
    groups: list[list[dict[str, Any]]] = []
    cur: list[dict[str, Any]] = []
    for w in words:
        if cur and (len(cur) >= words_per_line or w.get("scene_id") != cur[0].get("scene_id")):
            groups.append(cur)
            cur = []
        cur.append(w)
    if cur:
        groups.append(cur)

    for grp in groups:
        g_start = float(grp[0]["start"])
        g_end = float(grp[-1]["end"]) + 0.08
        parts: list[str] = []
        prev_end = g_start
        for w in grp:
            ws = float(w["start"])
            we = float(w["end"])
            gap_cs = max(0, int(round((ws - prev_end) * 100)))
            dur_cs = max(6, int(round((we - ws) * 100)))
            clean_txt = w["text"].replace("{", "").replace("}", "")
            if gap_cs > 0:
                parts.append(f"{{\\k{gap_cs}}}")
            parts.append(f"{{\\kf{dur_cs}}}{clean_txt}")
            prev_end = we
        text_line = " ".join(parts).replace("} ", "} ")
        lines.append(f"Dialogue: 0,{_ass_ts(g_start)},{_ass_ts(g_end)},Karaoke,,0,0,0,,{text_line}")

    out_ass.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return out_ass


def _measure_loudnorm(audio_path: Path) -> dict[str, Any]:
    res = subprocess.run(
        [
            "ffmpeg",
            "-v",
            "info",
            "-i",
            str(audio_path),
            "-af",
            "loudnorm=I=-16:TP=-1.5:LRA=11:print_format=json",
            "-f",
            "null",
            "-",
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    m = re.search(r'\{[\s\S]*?"input_i"[\s\S]*?\}', res.stderr)
    if not m:
        raise RuntimeError(f"Could not parse loudnorm JSON from ffmpeg stderr: {res.stderr[-500:]}")
    return json.loads(m.group(0))


def assemble_final_video(
    silent_video: Path,
    narration_wav: Path,
    ass_path: Path,
    fonts_dir: Path,
    out_mp4: Path,
) -> dict[str, Any]:
    """Two-pass -16 LUFS audio normalization + burned-in .ass karaoke + H.264/AAC final MP4."""
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    norm_wav = out_mp4.parent / f".{out_mp4.stem}_norm.wav"

    # Pass 1: measure
    m1 = _measure_loudnorm(narration_wav)
    # Pass 2: linear loudnorm to exact -16 LUFS
    af = (
        f"loudnorm=I=-16:TP=-1.5:LRA=11:measured_I={m1['input_i']}:"
        f"measured_LRA={m1['input_lra']}:measured_TP={m1['input_tp']}:"
        f"measured_thresh={m1['input_thresh']}:offset={m1['target_offset']}:linear=true"
    )
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-v",
            "error",
            "-i",
            str(narration_wav),
            "-af",
            af,
            "-ar",
            "48000",
            "-ac",
            "2",
            "-c:a",
            "pcm_s16le",
            str(norm_wav),
        ],
        check=True,
    )

    # Burn karaoke .ass subtitles and encode final H.264/AAC 1080x1920 @ 30fps
    ass_esc = str(ass_path.resolve()).replace(":", "\\:")
    fonts_esc = str(fonts_dir.resolve()).replace(":", "\\:")
    vf = f"scale=1080:1920:force_original_aspect_ratio=decrease,pad=1080:1920:(ow-iw)/2:(oh-ih)/2,fps=30,ass='{ass_esc}':fontsdir='{fonts_esc}'"

    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-v",
            "error",
            "-i",
            str(silent_video),
            "-i",
            str(norm_wav),
            "-vf",
            vf,
            "-map",
            "0:v:0",
            "-map",
            "1:a:0",
            "-c:v",
            "libx264",
            "-preset",
            "medium",
            "-crf",
            "18",
            "-pix_fmt",
            "yuv420p",
            "-r",
            "30",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-ar",
            "48000",
            "-shortest",
            "-movflags",
            "+faststart",
            str(out_mp4),
        ],
        check=True,
    )
    norm_wav.unlink(missing_ok=True)

    # Verify final output with ffprobe + loudnorm measurement
    probe = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration,size,bit_rate:stream=codec_type,codec_name,width,height,r_frame_rate,sample_rate,channels",
            "-of",
            "json",
            str(out_mp4),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    probe_json = json.loads(probe.stdout)
    final_lufs = _measure_loudnorm(out_mp4)
    return {
        "output_mp4": str(out_mp4),
        "ffprobe": probe_json,
        "loudness": {
            "integrated_lufs": float(final_lufs["input_i"]),
            "true_peak_dbtp": float(final_lufs["input_tp"]),
            "lra_lu": float(final_lufs["input_lra"]),
        },
    }
