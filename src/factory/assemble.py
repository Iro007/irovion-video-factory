"""FFmpeg assembly: karaoke .ass subtitles, two-pass -16 LUFS loudnorm, H.264/AAC 1080x1920@30fps."""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path
from typing import Any


def _ass_ts(sec: float) -> str:
    total_cs = max(0, int(round(sec * 100)))
    cs = total_cs % 100
    total_s = total_cs // 100
    h, rem = divmod(total_s, 3600)
    m, s = divmod(rem, 60)
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def _font_width(text: str, size: int = 54) -> float:
    """Estimate rendered width, using the actual brand font when Pillow is available."""
    font_path = Path(__file__).resolve().parents[2] / "assets" / "fonts" / "PlusJakartaSans.ttf"
    try:
        from PIL import ImageFont
        font = ImageFont.truetype(str(font_path), size)
        try:
            axes = font.get_variation_axes()
            values = []
            for axis in axes:
                name = axis.get("name", b"")
                if isinstance(name, bytes):
                    name = name.decode("utf-8", "ignore")
                values.append(700 if str(name).lower() == "weight" else axis.get("default", 0))
            font.set_variation_by_axes(values)
        except Exception:
            pass
        return float(font.getlength(text)) * 1.04
    except Exception:
        return len(text) * size * 0.57


MAX_LINE_WIDTH = 900


def _layout_break(chunk_texts: list[str]) -> int | None:
    """Return the index where a two-line layout should break, or None for one line."""
    full = " ".join(chunk_texts)
    if _font_width(full) <= MAX_LINE_WIDTH or len(chunk_texts) < 2:
        return None
    best_idx = 1
    best_width = float("inf")
    for k in range(1, len(chunk_texts)):
        left = _font_width(" ".join(chunk_texts[:k]))
        right = _font_width(" ".join(chunk_texts[k:]))
        width = max(left, right)
        if width < best_width:
            best_width = width
            best_idx = k
    return best_idx


def _group_subtitle_words(
    words: list[dict[str, Any]], words_per_line: int
) -> list[list[list[dict[str, Any]]]]:
    """Partition subtitle chunks while keeping each number and its unit together."""
    chunks: list[list[dict[str, Any]]] = []
    for w in words:
        same = False
        if chunks and w.get("group") is not None:
            prev = chunks[-1][-1]
            same = prev.get("scene_id") == w.get("scene_id") and prev.get("group") == w.get("group")
        if same:
            chunks[-1].append(w)
        else:
            chunks.append([w])

    # Always end an event at a scene boundary or punctuation.
    sections: list[list[list[dict[str, Any]]]] = []
    section: list[list[dict[str, Any]]] = []
    for idx, c in enumerate(chunks):
        section.append(c)
        boundary = bool(re.search(r"[.,;:!?…]$", c[-1]["text"]))
        if idx + 1 < len(chunks):
            boundary = boundary or chunks[idx + 1][0].get("scene_id") != c[-1].get("scene_id")
        if boundary:
            sections.append(section)
            section = []
    if section:
        sections.append(section)

    weak_endings = {
        "a", "al", "con", "de", "del", "el", "en", "entre", "la", "las", "lo", "los",
        "por", "su", "sus", "un", "una", "y", "o", "que",
    }
    width_cache: dict[str, float] = {}

    def width(text: str) -> float:
        if text not in width_cache:
            width_cache[text] = _font_width(text)
        return width_cache[text]

    groups: list[list[list[dict[str, Any]]]] = []
    for section in sections:
        n = len(section)
        costs = [float("inf")] * (n + 1)
        next_cut = [n] * (n + 1)
        costs[n] = 0.0
        for i in range(n - 1, -1, -1):
            for j in range(i + 1, n + 1):
                event = section[i:j]
                text = " ".join(w["text"] for c in event for w in c)
                count = sum(
                    1 if c[0].get("atomic") or c[0].get("spoken_text") else len(c)
                    for c in event
                )
                if j > i + 1 and (count > words_per_line or width(text) > MAX_LINE_WIDTH):
                    break
                duration = float(event[-1][-1]["end"]) - float(event[0][0]["start"])
                cost = 3.0
                if len(event) == 1 and n > 1:
                    cost += 1.5
                if duration < 0.55:
                    cost += 6.0 * (0.55 - duration) / 0.55
                last_word = event[-1][-1]["text"].lower().strip("¿?¡!.,;:")
                if j < n and last_word in weak_endings:
                    cost += 6.0
                total = cost + costs[j]
                if total < costs[i]:
                    costs[i] = total
                    next_cut[i] = j
        i = 0
        while i < n:
            j = next_cut[i]
            groups.append(section[i:j])
            i = j

    # Attach very short events to an adjacent event in the same phrase.
    def duration(g: list[list[dict[str, Any]]]) -> float:
        return float(g[-1][-1]["end"]) - float(g[0][0]["start"])

    gi = 0
    while gi < len(groups):
        g = groups[gi]
        if duration(g) < 0.45:
            first, last = g[0][0], g[-1][-1]
            if (
                gi + 1 < len(groups)
                and not re.search(r"[.,;:!?…]$", last["text"])
                and groups[gi + 1][0][0].get("scene_id") == first.get("scene_id")
            ):
                combined = " ".join(w["text"] for c in g + groups[gi + 1] for w in c)
                if width(combined) <= MAX_LINE_WIDTH * 2:
                    groups[gi:gi + 2] = [g + groups[gi + 1]]
                    continue
            if gi > 0:
                previous = groups[gi - 1]
                prev_last = previous[-1][-1]
                if (
                    not re.search(r"[.,;:!?…]$", prev_last["text"])
                    and prev_last.get("scene_id") == first.get("scene_id")
                ):
                    combined = " ".join(w["text"] for c in previous + g for w in c)
                    if width(combined) <= MAX_LINE_WIDTH * 2:
                        groups[gi - 1:gi + 1] = [previous + g]
                        continue
        gi += 1

    flattened = [w for g in groups for c in g for w in c]
    if flattened != words:
        raise ValueError("Subtitle grouping changed or dropped words.")
    return groups


def build_karaoke_ass(words: list[dict[str, Any]], out_ass: Path, words_per_line: int = 5) -> Path:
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
Style: Karaoke,Plus Jakarta Sans,54,&H002EE6B8,&H00EEF5F7,&H001F260D,&H001F260D,-1,0,0,0,100,100,0,0,3,18,0,2,84,140,580,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    groups = _group_subtitle_words(words, words_per_line)
    lines = [header.rstrip("\n")]

    for gi, grp in enumerate(groups):
        flat = [w for c in grp for w in c]
        g_start = float(flat[0]["start"])
        g_end = float(flat[-1]["end"]) + 0.08
        if gi + 1 < len(groups):
            next_start = float(groups[gi + 1][0][0]["start"])
            g_end = min(g_end, next_start)
        g_end = max(g_end, g_start + 0.01)

        chunk_texts = [" ".join(w["text"] for w in c) for c in grp]
        full_width = _font_width(" ".join(chunk_texts))
        # Layout at word level only when a single atomic expression is wider
        # than the screen. It remains one subtitle event.
        if MAX_LINE_WIDTH < full_width <= MAX_LINE_WIDTH * 54 / 44:
            break_before = set()
        elif len(grp) == 1 and _font_width(chunk_texts[0]) > MAX_LINE_WIDTH:
            word_texts = [w["text"] for w in flat]
            wb = _layout_break(word_texts)
            break_before = {wb} if wb is not None else set()
        else:
            cb = _layout_break(chunk_texts)
            break_before = set()
            if cb is not None:
                break_before.add(sum(len(c) for c in grp[:cb]))

        text_line = ""
        cursor_cs = int(round(g_start * 100))
        for wi, w in enumerate(flat):
            ws = int(round(float(w["start"]) * 100))
            we = int(round(float(w["end"]) * 100))
            clean_txt = w["text"].replace("{", "").replace("}", "")
            if wi:
                text_line += r"\N" if wi in break_before else " "
            gap_cs = max(0, ws - cursor_cs)
            start_cs = max(ws, cursor_cs)
            dur_cs = max(1, we - start_cs)
            if gap_cs:
                text_line += "{\\k" + str(gap_cs) + "}"
            text_line += "{\\kf" + str(dur_cs) + "}" + clean_txt
            cursor_cs = start_cs + dur_cs

        segments = re.sub(r"\{[^}]*\}", "", text_line).split(r"\N")
        widest = max((_font_width(seg) for seg in segments), default=0)
        if widest > MAX_LINE_WIDTH:
            size = max(30, int(54 * MAX_LINE_WIDTH / widest))
            text_line = "{\\fs" + str(size) + "}" + text_line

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
