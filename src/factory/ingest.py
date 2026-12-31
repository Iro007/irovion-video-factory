"""Reference video ingestion via yt-dlp with multi-client & transcript fallbacks."""
from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
from pathlib import Path
from typing import Any
import requests


def _clean_vtt(vtt_text: str) -> tuple[str, list[dict[str, Any]]]:
    """Parse WebVTT into clean transcript text and timestamped cues."""
    cues: list[dict[str, Any]] = []
    seen_lines: list[str] = []
    ts_re = re.compile(
        r"(\d{2}:\d{2}:\d{2}\.\d{3})\s+-->\s+(\d{2}:\d{2}:\d{2}\.\d{3})"
    )

    def to_sec(ts: str) -> float:
        h, m, s = ts.split(":")
        return int(h) * 3600 + int(m) * 60 + float(s)

    cur_start: float | None = None
    cur_end: float | None = None
    buf: list[str] = []

    for raw_line in vtt_text.splitlines():
        line = raw_line.strip()
        m = ts_re.search(line)
        if m:
            if cur_start is not None and buf:
                txt = re.sub(r"<[^>]+>", "", " ".join(buf)).strip()
                txt = re.sub(r"\s+", " ", txt)
                if txt and (not seen_lines or txt != seen_lines[-1]):
                    seen_lines.append(txt)
                    cues.append({"start": cur_start, "end": cur_end, "text": txt})
            cur_start, cur_end = to_sec(m.group(1)), to_sec(m.group(2))
            buf = []
        elif not line or line.startswith(("WEBVTT", "Kind:", "Language:", "NOTE")):
            continue
        else:
            buf.append(line)

    if cur_start is not None and buf:
        txt = re.sub(r"<[^>]+>", "", " ".join(buf)).strip()
        txt = re.sub(r"\s+", " ", txt)
        if txt and (not seen_lines or txt != seen_lines[-1]):
            seen_lines.append(txt)
            cues.append({"start": cur_start, "end": cur_end, "text": txt})

    # Deduplicate rolling auto-caption overlaps
    dedup_words: list[str] = []
    for line in seen_lines:
        words = line.split()
        if not dedup_words:
            dedup_words.extend(words)
            continue
        overlap = 0
        max_ov = min(len(dedup_words), len(words), 12)
        for k in range(max_ov, 0, -1):
            if dedup_words[-k:] == words[:k]:
                overlap = k
                break
        dedup_words.extend(words[overlap:])
    return " ".join(dedup_words), cues


def _run_ytdlp(ytdlp_bin: str, args: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [ytdlp_bin, "--no-warnings", *args],
        capture_output=True,
        text=True,
        timeout=90,
    )


def ingest_reference(url: str, cache_dir: Path, ytdlp_bin: str = "yt-dlp") -> dict[str, Any]:
    """Fetch metadata + transcript for a reference URL with client & HTML fallbacks.

    Never uses browser cookies or captcha bypasses.
    """
    cache_dir.mkdir(parents=True, exist_ok=True)
    key = hashlib.sha256(url.encode("utf-8")).hexdigest()[:12]
    cache_file = cache_dir / f"ref_{key}.json"
    if cache_file.exists():
        return json.loads(cache_file.read_text(encoding="utf-8"))

    client_strategies = [
        [],
        ["--extractor-args", "youtube:player_client=android_vr,tv_embedded"],
        ["--extractor-args", "youtube:player_client=ios,mweb"],
    ]

    meta: dict[str, Any] = {}
    method = "unknown"
    errors: list[str] = []

    for extra in client_strategies:
        res = _run_ytdlp(ytdlp_bin, ["--skip-download", "--dump-single-json", *extra, url])
        if res.returncode == 0 and res.stdout.strip():
            try:
                meta = json.loads(res.stdout)
                method = "yt-dlp:" + ("default" if not extra else extra[-1])
                break
            except json.JSONDecodeError as exc:
                errors.append(f"json_decode:{exc}")
        else:
            errors.append((res.stderr or res.stdout).strip()[:200])

    vid = meta.get("id") or key
    sub_dir = cache_dir / f"sub_{vid}"
    sub_dir.mkdir(parents=True, exist_ok=True)
    transcript = ""
    cues: list[dict[str, Any]] = []

    # Try downloading subtitles via yt-dlp without downloading video
    for extra in client_strategies[:2]:
        sub_res = _run_ytdlp(
            ytdlp_bin,
            [
                "--skip-download",
                "--write-sub",
                "--write-auto-sub",
                "--sub-lang",
                "es,es-419,es-orig,en,en-orig",
                "--sub-format",
                "vtt",
                "-o",
                str(sub_dir / "%(id)s.%(ext)s"),
                *extra,
                url,
            ],
        )
        vtts = sorted(sub_dir.glob("*.vtt"))
        if vtts:
            # Prefer Spanish VTT if present
            es_vtts = [p for p in vtts if ".es" in p.name]
            chosen = es_vtts[0] if es_vtts else vtts[0]
            transcript, cues = _clean_vtt(chosen.read_text(encoding="utf-8", errors="ignore"))
            break
        if sub_res.returncode != 0:
            errors.append((sub_res.stderr or "").strip()[:160])

    # Fallback: public HTML metadata if yt-dlp got 429/blocked
    if not meta:
        try:
            r = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=20)
            title_m = re.search(r"<title>(.*?)</title>", r.text, re.S)
            meta = {
                "id": vid,
                "title": (title_m.group(1).strip() if title_m else url),
                "duration": 0,
                "description": "",
            }
            method = f"http_fallback:{r.status_code}"
        except Exception as exc:
            errors.append(f"http_fallback:{exc}")

    record = {
        "url": url,
        "id": meta.get("id", vid),
        "title": meta.get("title", ""),
        "channel": meta.get("channel") or meta.get("uploader") or "",
        "duration_sec": meta.get("duration") or 0,
        "view_count": meta.get("view_count") or 0,
        "description": (meta.get("description") or "")[:1000],
        "transcript": transcript,
        "cues": cues[:200],
        "word_count": len(transcript.split()),
        "ingest_method": method,
        "errors": errors,
    }
    cache_file.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
    return record
