#!/usr/bin/env python3
"""Mix narration, original ElevenLabs score, and real ambience with ducking.

Final master: -16 LUFS integrated, true peak <= -1 dBTP (loudnorm two-pass + ebur128).
Ambience is real only: B-roll water/wind plus public-domain thunder. No synthesized SFX.
"""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
AUDIO = ROOT / "public" / "audio"
OUT = AUDIO / "v3"
TIMINGS = ROOT / "src" / "data" / "voice_timings_v3.json"
THUNDER = ROOT / "public" / "sfx" / "thunder_pd.ogg"
VOICE = OUT / "narration.mp3"
SCORE = OUT / "score.mp3"


def run(cmd: list[str]) -> None:
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def lufs(path: Path) -> tuple[str, str]:
    err = subprocess.run(
        ["ffmpeg", "-i", str(path), "-filter_complex", "ebur128=peak=true", "-f", "null", "-"],
        capture_output=True,
        text=True,
    ).stderr
    integrated = re.findall(r"I:\s+(-?\d+\.\d+)\s+LUFS", err)
    peak = re.findall(r"Peak:\s+(-?\d+\.\d+)\s+dBFS", err)
    return (integrated[-1] if integrated else "?", peak[-1] if peak else "?")


def loudnorm_two_pass(src: Path, dst: Path, integrated: float, true_peak: float) -> None:
    measured = subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-i",
            str(src),
            "-af",
            f"loudnorm=I={integrated}:TP={true_peak}:LRA=7:print_format=json",
            "-f",
            "null",
            "-",
        ],
        capture_output=True,
        text=True,
        check=True,
    ).stderr
    stats = json.loads(measured[measured.rfind("{") : measured.rfind("}") + 1])
    filt = (
        f"loudnorm=I={integrated}:TP={true_peak}:LRA=7:linear=true:"
        f"measured_I={stats['input_i']}:measured_TP={stats['input_tp']}:"
        f"measured_LRA={stats['input_lra']}:measured_thresh={stats['input_thresh']}:"
        f"offset={stats['target_offset']}"
    )
    run(["ffmpeg", "-y", "-i", str(src), "-af", filt, "-ar", "48000", "-ac", "2", str(dst)])


def impact_seconds(timings: dict) -> float:
    for scene in timings["scenes"]:
        if scene["id"] != "lake_fill":
            continue
        for word in scene["words"]:
            if str(word["text"]).lower().startswith("días"):
                return float(word["globalStartMs"]) / 1000.0
    return 29.46


def loop_segment(src: Path, dur: float, dst: Path, extra: str) -> None:
    fade = (
        f"aloop=loop=-1:size=480000,atrim=0:{dur:.3f},"
        f"afade=t=in:st=0:d=0.6,afade=t=out:st={max(0.0, dur - 0.6):.3f}:d=0.6"
    )
    af = f"{extra},{fade}" if extra else fade
    run(["ffmpeg", "-y", "-i", str(src), "-af", af, "-ar", "48000", "-ac", "2", str(dst)])


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    timings = json.loads(TIMINGS.read_text(encoding="utf-8"))
    total = float(timings["totalDurationSec"])
    scenes = {s["id"]: s for s in timings["scenes"]}
    missing = [p for p in (VOICE, SCORE, THUNDER) if not p.exists()]
    amb_needed = [
        AUDIO / "amb_orinoco_hook.wav",
        AUDIO / "amb_maracaibo_aerial.wav",
        AUDIO / "amb_orinoco_delta.wav",
        AUDIO / "amb_venezuela_dusk.wav",
    ]
    missing.extend(p for p in amb_needed if not p.exists())
    if missing:
        raise SystemExit("Missing mix inputs:\n" + "\n".join(str(p) for p in missing))

    run(["ffmpeg", "-y", "-i", str(VOICE), "-af", "highpass=f=80", "-ar", "48000", "-ac", "2", str(OUT / "voice_hp.wav")])
    loudnorm_two_pass(OUT / "voice_hp.wav", OUT / "voice_norm.wav", -16, -1.0)

    impact = impact_seconds(timings)
    dip = (
        f"volume='if(between(t,{impact - 0.25},{impact + 0.75}),0.10,"
        f"if(between(t,{impact - 0.6},{impact - 0.25}),1-0.9*(t-{impact - 0.6})/0.35,"
        f"if(between(t,{impact + 0.75},{impact + 1.6}),0.10+0.9*(t-{impact + 0.75})/0.85,1)))':eval=frame"
    )
    run(
        [
            "ffmpeg",
            "-y",
            "-i",
            str(SCORE),
            "-af",
            f"atrim=0:{total},afade=t=in:st=0:d=0.8,afade=t=out:st={max(0.0, total - 2.2):.3f}:d=2.2,{dip}",
            "-ar",
            "48000",
            "-ac",
            "2",
            str(OUT / "music_trim.wav"),
        ]
    )
    loudnorm_two_pass(OUT / "music_trim.wav", OUT / "music_norm.wav", -32.5, -6)

    segs = [
        (AUDIO / "amb_orinoco_hook.wav", "hook", "volume=0.35"),
        (AUDIO / "amb_maracaibo_aerial.wav", "lake_volume", "volume=0.30"),
        (AUDIO / "amb_orinoco_delta.wav", "orinoco_flow", "volume=0.38"),
        (AUDIO / "amb_maracaibo_aerial.wav", "lake_fill", "volume=0.30"),
        (THUNDER, "rain_range", "highpass=f=55,lowpass=f=2200,volume=0.45"),
        (AUDIO / "amb_venezuela_dusk.wav", "close", "volume=0.28"),
    ]
    inputs: list[str] = []
    filters: list[str] = []
    for i, (src, sid, af) in enumerate(segs):
        scene = scenes[sid]
        dur = float(scene["durationSec"]) + (0.8 if sid == "close" else 0.3)
        dst = OUT / f"seg_{i}.wav"
        loop_segment(src, dur, dst, af)
        inputs.extend(["-i", str(dst)])
        delay = int(round(float(scene["startSec"]) * 1000))
        filters.append(f"[{i}:a]adelay={delay}|{delay}[s{i}]")
    mix = "".join(f"[s{i}]" for i in range(len(segs)))
    run(
        [
            "ffmpeg",
            "-y",
            *inputs,
            "-filter_complex",
            ";".join(filters) + f";{mix}amix=inputs={len(segs)}:normalize=0,apad=whole_dur={total}[out]",
            "-map",
            "[out]",
            "-t",
            str(total),
            "-ar",
            "48000",
            "-ac",
            "2",
            str(OUT / "ambience.wav"),
        ]
    )
    loudnorm_two_pass(OUT / "ambience.wav", OUT / "amb_norm.wav", -34, -6)

    fc = (
        "[1:a][2:a]amix=inputs=2:normalize=0[bed];"
        "[0:a]asplit=2[v_main][v_sc];"
        "[bed][v_sc]sidechaincompress=threshold=0.03:ratio=3.5:attack=25:release=320[bed_duck];"
        f"[v_main][bed_duck]amix=inputs=2:normalize=0,apad=whole_dur={total}[out]"
    )
    run(
        [
            "ffmpeg",
            "-y",
            "-i",
            str(OUT / "voice_norm.wav"),
            "-i",
            str(OUT / "music_norm.wav"),
            "-i",
            str(OUT / "amb_norm.wav"),
            "-filter_complex",
            fc,
            "-map",
            "[out]",
            "-t",
            str(total),
            "-ar",
            "48000",
            "-ac",
            "2",
            str(OUT / "mix_raw.wav"),
        ]
    )
    loudnorm_two_pass(OUT / "mix_raw.wav", OUT / "mix_v3.wav", -16, -1.0)

    for name in ("voice_norm", "music_norm", "amb_norm", "mix_v3"):
        path = OUT / f"{name}.wav"
        integrated, peak = lufs(path)
        dur = subprocess.check_output(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
            text=True,
        ).strip()
        print(f"{name}: I={integrated} LUFS TP={peak} dBTP dur={dur}s")
        if name == "mix_v3":
            if integrated != "?" and abs(float(integrated) + 16.0) > 1.0:
                raise SystemExit(f"Master loudness {integrated} LUFS is outside -16 ± 1")
            if peak != "?" and float(peak) > -1.0:
                raise SystemExit(f"Master true peak {peak} dBTP exceeds -1 dBTP")


if __name__ == "__main__":
    main()
