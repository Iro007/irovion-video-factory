"""Voice-first TTS synthesis with SHA-256 caching, auto-editor silence trimming,
and faster-whisper word-level timestamps."""
from __future__ import annotations

import asyncio
import hashlib
import json
import os
import subprocess
from pathlib import Path
from typing import Any

import edge_tts
import numpy as np
import soundfile as sf
from faster_whisper import WhisperModel

from .subtitles import align_scene

SR = 48000
SCENE_GAP_SEC = 0.14


def _ffprobe_duration(path: Path) -> float:
    res = subprocess.run(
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
        capture_output=True,
        text=True,
        check=True,
    )
    return float(res.stdout.strip())


def _load_pcm_16k(path: Path) -> np.ndarray:
    """Decode any audio file to 16 kHz mono float32 via ffmpeg (avoids PyAV v17 bug)."""
    res = subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-i",
            str(path),
            "-ar",
            "16000",
            "-ac",
            "1",
            "-f",
            "f32le",
            "-",
        ],
        capture_output=True,
        check=True,
    )
    return np.frombuffer(res.stdout, dtype=np.float32)


async def _synth_edge(text: str, voice: str, rate: str, out_mp3: Path) -> list[dict[str, Any]]:
    comm = edge_tts.Communicate(text, voice, rate=rate, boundary="WordBoundary")
    words: list[dict[str, Any]] = []
    chunks = bytearray()
    async for chunk in comm.stream():
        if chunk["type"] == "audio":
            chunks.extend(chunk["data"])
        elif chunk["type"] == "WordBoundary":
            start = chunk["offset"] / 10_000_000.0
            end = (chunk["offset"] + chunk["duration"]) / 10_000_000.0
            words.append({"text": chunk["text"], "start": round(start, 3), "end": round(end, 3)})
    out_mp3.write_bytes(bytes(chunks))
    return words


_KOKORO_INSTANCE: Any = None


def _synth_kokoro(text: str, voice: str, speed: float, out_mp3: Path, model_dir: Path) -> None:
    global _KOKORO_INSTANCE
    import espeakng_loader
    from kokoro_onnx import EspeakConfig, Kokoro

    if _KOKORO_INSTANCE is None:
        cfg = EspeakConfig(
            lib_path=espeakng_loader.get_library_path(),
            data_path=espeakng_loader.get_data_path(),
        )
        _KOKORO_INSTANCE = Kokoro(
            str(model_dir / "kokoro-v1.0.onnx"),
            str(model_dir / "voices-v1.0.bin"),
            espeak_config=cfg,
        )
    samples, sr = _KOKORO_INSTANCE.create(text, voice=voice, speed=speed, lang="es")
    tmp_wav = out_mp3.with_suffix(".tmp.wav")
    sf.write(str(tmp_wav), samples, sr)
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-i", str(tmp_wav), "-c:a", "libmp3lame", "-b:a", "192k", str(out_mp3)],
        check=True,
    )
    tmp_wav.unlink(missing_ok=True)


def _trim_silence_auto_editor(src_mp3: Path, dst_wav: Path, auto_editor_bin: str) -> None:
    """Tighten dead silences with auto-editor (gentle margin so speech isn't clipped)."""
    tmp_ae = dst_wav.with_suffix(".ae.wav")
    res = subprocess.run(
        [
            auto_editor_bin,
            str(src_mp3),
            "--edit",
            "audio:threshold=0.03",
            "--margin",
            "0.14s,0.16s",
            "--smooth",
            "0.22s,0.12s",
            "--output",
            str(tmp_ae),
        ],
        capture_output=True,
        text=True,
    )
    src_for_pcm = tmp_ae if (res.returncode == 0 and tmp_ae.exists() and tmp_ae.stat().st_size > 1000) else src_mp3
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-v",
            "error",
            "-i",
            str(src_for_pcm),
            "-ac",
            "1",
            "-ar",
            str(SR),
            "-c:a",
            "pcm_s16le",
            str(dst_wav),
        ],
        check=True,
    )
    tmp_ae.unlink(missing_ok=True)


def generate_episode_voice(
    script: dict[str, Any],
    work_dir: Path,
    cache_dir: Path,
    engine: str = "edge",
    voice: str | None = None,
    rate: str = "+4%",
    auto_editor_bin: str = "auto-editor",
    whisper_model_size: str = "small",
) -> dict[str, Any]:
    """Generate cached TTS per scene, trim silence, measure exact durations, and extract word timestamps."""
    cache_dir.mkdir(parents=True, exist_ok=True)
    voice_dir = work_dir / "voice"
    voice_dir.mkdir(parents=True, exist_ok=True)

    resolved_voice = voice or ("es-VE-SebastianNeural" if engine == "edge" else "em_alex")
    kokoro_dir = cache_dir.parent / "kokoro"
    whisper = WhisperModel(whisper_model_size, device="cpu", compute_type="int8")

    scenes_out: list[dict[str, Any]] = []
    all_words: list[dict[str, Any]] = []
    cursor = 0.0
    concat_parts: list[Path] = []

    gap_wav = voice_dir / "_gap.wav"
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-v",
            "error",
            "-f",
            "lavfi",
            "-i",
            f"anullsrc=r={SR}:cl=mono",
            "-t",
            f"{SCENE_GAP_SEC:.3f}",
            "-c:a",
            "pcm_s16le",
            str(gap_wav),
        ],
        check=True,
    )

    for idx, scene in enumerate(script["scenes"]):
        text = scene["narration"].strip()
        key_payload = json.dumps(
            {"engine": engine, "voice": resolved_voice, "rate": rate, "text": text},
            sort_keys=True,
            ensure_ascii=False,
        )
        h = hashlib.sha256(key_payload.encode("utf-8")).hexdigest()[:16]
        cached_mp3 = cache_dir / f"{h}.mp3"

        if not cached_mp3.exists():
            if engine == "edge":
                asyncio.run(_synth_edge(text, resolved_voice, rate, cached_mp3))
            elif engine == "kokoro":
                _synth_kokoro(text, resolved_voice, 1.05, cached_mp3, kokoro_dir)
            else:
                raise ValueError(f"Unsupported TTS engine: {engine}")

        scene_wav = voice_dir / f"scene_{idx:02d}_{scene['id']}.wav"
        _trim_silence_auto_editor(cached_mp3, scene_wav, auto_editor_bin)
        dur = _ffprobe_duration(scene_wav)

        # Word-level timestamps via faster-whisper on the trimmed scene WAV
        pcm = _load_pcm_16k(scene_wav)
        segs, _ = whisper.transcribe(pcm, language="es", word_timestamps=True)
        whisper_words: list[dict[str, Any]] = []
        for seg in segs:
            for w in seg.words or []:
                token = w.word.strip()
                if not token:
                    continue
                ws = round(cursor + float(w.start), 3)
                we = round(cursor + float(w.end), 3)
                whisper_words.append(
                    {"text": token, "start": ws, "end": max(we, ws + 0.06), "scene_id": scene["id"]}
                )

        scene_end = round(cursor + dur, 3)
        # The script is the only source of subtitle text; Whisper supplies timing.
        scene_words = align_scene(text, whisper_words, scene["id"], cursor, scene_end)
        all_words.extend(scene_words)
        scenes_out.append(
            {
                "id": scene["id"],
                "role": scene["role"],
                "visual_archetype": scene.get("visual_archetype", "metric_card"),
                "start_sec": round(cursor, 3),
                "end_sec": scene_end,
                "duration_sec": round(dur, 3),
                "audio_wav": str(scene_wav),
                "cache_hash": h,
                "words": scene_words,
                "whisper_words": whisper_words,
            }
        )
        concat_parts.append(scene_wav)
        if idx < len(script["scenes"]) - 1:
            concat_parts.append(gap_wav)
            cursor = round(scene_end + SCENE_GAP_SEC, 3)
        else:
            cursor = scene_end

    # Concatenate into one master narration WAV
    concat_list = voice_dir / "concat.txt"
    concat_list.write_text(
        "\n".join(f"file '{p.resolve()}'" for p in concat_parts) + "\n",
        encoding="utf-8",
    )
    master_wav = voice_dir / "narration_master.wav"
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-v",
            "error",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            str(concat_list),
            "-c:a",
            "pcm_s16le",
            str(master_wav),
        ],
        check=True,
    )

    total_dur = _ffprobe_duration(master_wav)
    timings = {
        "engine": engine,
        "voice": resolved_voice,
        "rate": rate,
        "total_duration_sec": round(total_dur, 3),
        "master_wav": str(master_wav),
        "scenes": scenes_out,
        "words": all_words,
    }
    (work_dir / "scene_timings.json").write_text(
        json.dumps(timings, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return timings
