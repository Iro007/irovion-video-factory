#!/usr/bin/env python3
"""Generate ElevenLabs narration (with word timestamps) and the instrumental score.

Reads ELEVENLABS_API_KEY from the environment. Never prints or writes the key.

Voice: Juan, voice_id mxfnT7ZdnXVUiapCJnjq, model eleven_multilingual_v2.
Timestamps come from POST /v1/text-to-speech/{voice_id}/with-timestamps.
Music: POST /v1/music, model music_v2_5 (ElevenLabs Music v2.5), instrumental,
length equal to the video duration from the timings JSON.
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCENES_PATH = ROOT / "src" / "data" / "scenes.json"
TIMINGS_PATH = ROOT / "src" / "data" / "voice_timings_v3.json"
VOICE_DIR = ROOT / "public" / "audio" / "v3"
NARRATION_MP3 = VOICE_DIR / "narration.mp3"
SCORE_MP3 = VOICE_DIR / "score.mp3"

VOICE_ID = "mxfnT7ZdnXVUiapCJnjq"
VOICE_NAME = "Juan"
TTS_MODEL = "eleven_multilingual_v2"
MUSIC_MODEL = "music_v2_5"
MUSIC_PROMPT = (
    "Original instrumental cinematic documentary score, no vocals. Warm low strings, "
    "soft felt piano, subtle deep pulse and airy pads. Begins with quiet curiosity, "
    "slowly builds tension and momentum with a rising string ostinato, reaching a peak "
    "of anticipation around 30 seconds, then a brief moment of near-silence (a held breath) "
    "right after the peak, followed by a warm, resolved, hopeful ending that gently fades out. "
    "Organic, intimate, modern nature-documentary feel. No electronic beeps, no glitch sounds."
)
API = "https://api.elevenlabs.io"


def api_key() -> str:
    key = os.environ.get("ELEVENLABS_API_KEY", "").strip()
    if not key:
        raise SystemExit("ELEVENLABS_API_KEY is not set. Copy docu/.env.example and export the key.")
    return key


def request_json(method: str, path: str, body: dict | None = None, accept: str = "application/json") -> tuple[bytes, str]:
    data = None if body is None else json.dumps(body).encode("utf-8")
    req = urllib.request.Request(
        API + path,
        data=data,
        method=method,
        headers={
            "xi-api-key": api_key(),
            "Content-Type": "application/json",
            "Accept": accept,
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=180) as resp:
            return resp.read(), resp.headers.get("Content-Type", "")
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace")[:800]
        raise SystemExit(f"ElevenLabs {method} {path} failed: HTTP {exc.code}: {detail}") from exc


def ffprobe_duration(path: Path) -> float:
    out = subprocess.check_output(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(path),
        ],
        text=True,
    )
    return float(out.strip())


def words_from_alignment(text: str, alignment: dict) -> list[dict]:
    chars = alignment.get("characters") or []
    starts = alignment.get("character_start_times_seconds") or []
    ends = alignment.get("character_end_times_seconds") or []
    if not chars or len(chars) != len(starts) or len(chars) != len(ends):
        raise SystemExit("ElevenLabs alignment is missing or incomplete.")

    tokens = text.split()
    words: list[dict] = []
    i = 0
    n = len(chars)
    for token in tokens:
        while i < n and str(chars[i]).isspace():
            i += 1
        if i >= n:
            raise SystemExit(f"Alignment ended before token {token!r}")
        start = float(starts[i])
        consumed = ""
        end = float(ends[i])
        while i < n and consumed != token:
            ch = str(chars[i])
            if ch.isspace() and consumed:
                break
            if not ch.isspace():
                consumed += ch
            end = float(ends[i])
            i += 1
            if len(consumed) >= len(token):
                break
        if consumed != token:
            # Fall back to the spoken span even if punctuation grouping differs.
            if not consumed:
                raise SystemExit(f"Could not align token {token!r}")
        words.append(
            {
                "text": token,
                "startMs": round(start * 1000.0, 1),
                "endMs": round(end * 1000.0, 1),
            }
        )
    return words


def synth_scene(scene: dict, previous_text: str | None, next_text: str | None) -> tuple[bytes, list[dict]]:
    body: dict = {
        "text": scene["text"],
        "model_id": TTS_MODEL,
        "apply_text_normalization": "off",
    }
    if previous_text:
        body["previous_text"] = previous_text
    if next_text:
        body["next_text"] = next_text
    raw, _ = request_json(
        "POST",
        f"/v1/text-to-speech/{VOICE_ID}/with-timestamps?output_format=mp3_44100_128",
        body,
    )
    payload = json.loads(raw.decode("utf-8"))
    audio = base64.b64decode(payload["audio_base64"])
    alignment = payload.get("alignment") or payload.get("normalized_alignment")
    if not alignment:
        raise SystemExit(f"No alignment returned for scene {scene['id']}")
    return audio, words_from_alignment(scene["text"], alignment)


def concat_mp3(parts: list[Path], gap_ms: int, tail_pad_sec: float, out_mp3: Path) -> float:
    wavs: list[Path] = []
    for i, part in enumerate(parts):
        wav = VOICE_DIR / f"scene_{i}.wav"
        subprocess.run(
            ["ffmpeg", "-y", "-i", str(part), "-ar", "48000", "-ac", "2", str(wav)],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        wavs.append(wav)

    inputs: list[str] = []
    filters: list[str] = []
    labels: list[str] = []
    idx = 0
    for i, wav in enumerate(wavs):
        inputs.extend(["-i", str(wav)])
        filters.append(f"[{idx}:a]aformat=sample_rates=48000:channel_layouts=stereo[s{i}]")
        labels.append(f"[s{i}]")
        idx += 1
        if i < len(wavs) - 1 and gap_ms > 0:
            inputs.extend(["-f", "lavfi", "-t", f"{gap_ms / 1000.0:.3f}", "-i", "anullsrc=r=48000:cl=stereo"])
            filters.append(f"[{idx}:a]aformat=sample_rates=48000:channel_layouts=stereo[g{i}]")
            labels.append(f"[g{i}]")
            idx += 1
    if tail_pad_sec > 0:
        inputs.extend(["-f", "lavfi", "-t", f"{tail_pad_sec:.3f}", "-i", "anullsrc=r=48000:cl=stereo"])
        filters.append(f"[{idx}:a]aformat=sample_rates=48000:channel_layouts=stereo[tail]")
        labels.append("[tail]")
    n = len(labels)
    filter_complex = ";".join(filters) + f";{''.join(labels)}concat=n={n}:v=0:a=1[out]"
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            *inputs,
            "-filter_complex",
            filter_complex,
            "-map",
            "[out]",
            "-c:a",
            "libmp3lame",
            "-q:a",
            "2",
            str(out_mp3),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    for wav in wavs:
        wav.unlink(missing_ok=True)
    return ffprobe_duration(out_mp3)


def generate_voice() -> dict:
    spec = json.loads(SCENES_PATH.read_text(encoding="utf-8"))
    scenes = spec["scenes"]
    gap_ms = float(spec.get("gapMs", 180))
    tail_pad = float(spec.get("tailPadSec", 0.8))
    VOICE_DIR.mkdir(parents=True, exist_ok=True)

    scene_files: list[Path] = []
    built: list[dict] = []
    cursor_ms = 0.0
    for i, scene in enumerate(scenes):
        prev_text = scenes[i - 1]["text"] if i else None
        next_text = scenes[i + 1]["text"] if i + 1 < len(scenes) else None
        audio, words = synth_scene(scene, prev_text, next_text)
        mp3_path = VOICE_DIR / f"{scene['id']}.mp3"
        mp3_path.write_bytes(audio)
        scene_files.append(mp3_path)
        duration = ffprobe_duration(mp3_path)
        for word in words:
            word["globalStartMs"] = round(cursor_ms + word["startMs"], 1)
            word["globalEndMs"] = round(cursor_ms + word["endMs"], 1)
        start_sec = round(cursor_ms / 1000.0, 3)
        end_sec = round(start_sec + duration, 3)
        built.append(
            {
                "id": scene["id"],
                "text": scene["text"],
                "durationSec": round(duration, 3),
                "words": words,
                "startSec": start_sec,
                "endSec": end_sec,
            }
        )
        cursor_ms += duration * 1000.0 + (gap_ms if i < len(scenes) - 1 else 0.0)

    total = concat_mp3(scene_files, int(gap_ms), tail_pad, NARRATION_MP3)
    built[-1]["endSec"] = round(total, 3)
    built[-1]["durationSec"] = round(built[-1]["endSec"] - built[-1]["startSec"], 3)
    meta = {
        "voice": f"ElevenLabs {VOICE_NAME} ({VOICE_ID}) {TTS_MODEL}",
        "voiceId": VOICE_ID,
        "modelId": TTS_MODEL,
        "gapMs": gap_ms,
        "totalDurationSec": round(total, 3),
        "scenes": built,
    }
    TIMINGS_PATH.write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"VOICE_OK total={meta['totalDurationSec']}s file={NARRATION_MP3}")
    return meta


def generate_music(duration_sec: float) -> None:
    length_ms = int(round(duration_sec * 1000.0))
    length_ms = max(3000, min(600000, length_ms))
    body = {
        "prompt": MUSIC_PROMPT,
        "music_length_ms": length_ms,
        "model_id": MUSIC_MODEL,
        "force_instrumental": True,
    }
    audio, _ = request_json("POST", "/v1/music?output_format=mp3_48000_192", body, accept="audio/mpeg")
    VOICE_DIR.mkdir(parents=True, exist_ok=True)
    SCORE_MP3.write_bytes(audio)
    print(f"MUSIC_OK length_ms={length_ms} file={SCORE_MP3}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--voice-only", action="store_true")
    parser.add_argument("--music-only", action="store_true")
    args = parser.parse_args()
    if args.voice_only and args.music_only:
        raise SystemExit("Choose at most one of --voice-only and --music-only")

    meta = None
    if not args.music_only:
        meta = generate_voice()
    if not args.voice_only:
        if meta is None:
            if not TIMINGS_PATH.exists():
                raise SystemExit("voice_timings_v3.json is missing; generate the voice first.")
            meta = json.loads(TIMINGS_PATH.read_text(encoding="utf-8"))
        generate_music(float(meta["totalDurationSec"]))


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit(130)
