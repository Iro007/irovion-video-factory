"""One-command CLI for Irovion AI's programmatic video factory."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .analyze import analyze_references, save_template
from .assemble import assemble_final_video, build_karaoke_ass
from .ingest import ingest_reference
from .notion_queue import push_to_notion_queue
from .originality import check_originality
from .render_hf import build_hyperframes_project, render_with_hyperframes
from .scriptgen import load_or_generate_script
from .subtitles import align_script_subtitles
from .voice import generate_episode_voice


def cmd_run(args: argparse.Namespace) -> int:
    root = Path(args.root).resolve()
    slug = args.slug
    work_dir = root / "tmp" / slug
    work_dir.mkdir(parents=True, exist_ok=True)
    ytdlp_bin = str(root / ".venv" / "bin" / "yt-dlp")
    ae_bin = str(root / ".venv" / "bin" / "auto-editor")

    # 1. Ingest references
    ref_urls = [u.strip() for u in args.refs.split(",") if u.strip()]
    print(f"[1/6] Ingesting {len(ref_urls)} reference(s)...")
    refs = [ingest_reference(u, root / "cache" / "refs", ytdlp_bin=ytdlp_bin) for u in ref_urls]

    # 2. Analyze references -> Template JSON (multi-format, never hardcoded)
    print("[2/6] Analyzing references -> Template JSON...")
    template = analyze_references(refs, topic_hint=args.topic or slug, preferred_format=args.format)
    template_path = save_template(template, root / "templates" / f"{slug}_template.json")
    print(f"      Format selected: {template['format']} ({template['format_label']})")
    print(f"      Justification: {template['format_justification']}")

    # 3. Script + Originality Check
    print("[3/6] Loading/generating original script + originality check...")
    script_path = Path(args.script_file) if args.script_file else None
    script = load_or_generate_script(args.topic or slug, template, script_file=script_path)
    full_narration = " ".join(s["narration"] for s in script["scenes"])

    corpus = [
        {"label": r["title"] or r["id"], "kind": "reference", "text": r.get("transcript", "")}
        for r in refs
    ]
    history_dir = root / "scripts" / "history"
    if history_dir.exists():
        for prev in sorted(history_dir.glob("*.json")):
            if prev.stem == slug:
                continue
            pdata = json.loads(prev.read_text(encoding="utf-8"))
            corpus.append(
                {
                    "label": prev.name,
                    "kind": "previous_script",
                    "text": " ".join(s.get("narration", "") for s in pdata.get("scenes", [])),
                }
            )

    orig = check_originality(full_narration, corpus)
    print(
        f"      Originality score: {orig['originality_score']:.4f} "
        f"(worst_3gram={orig['worst_ngram3']}, worst_cosine={orig['worst_cosine']}, passed={orig['passed']})"
    )
    if not orig["passed"]:
        print("ERROR: Script failed originality threshold!", file=sys.stderr)
        return 2

    # 4. Voice FIRST (cached TTS + auto-editor + faster-whisper word timestamps)
    print(f"[4/6] Generating voice FIRST (engine={args.tts_engine})...")
    timings = generate_episode_voice(
        script,
        work_dir=work_dir,
        cache_dir=root / "cache" / "tts",
        engine=args.tts_engine,
        voice=args.voice,
        auto_editor_bin=ae_bin,
    )
    print(f"      Measured total narration duration: {timings['total_duration_sec']:.2f}s across {len(timings['scenes'])} scenes")

    # 5. Render scenes via HyperFrames (HTML + GSAP -> MP4)
    print("[5/6] Rendering scenes via HyperFrames (Flujo Silencioso v3)...")
    hf_dir = build_hyperframes_project(script, timings, root, work_dir / "hf_project")
    silent_mp4 = work_dir / f"{slug}_silent.mp4"
    render_with_hyperframes(hf_dir, silent_mp4, root, fps=30)

    # 6. FFmpeg assembly (karaoke .ass + two-pass -16 LUFS + H.264/AAC)
    print("[6/6] Assembling final MP4 (karaoke .ass + -16 LUFS loudnorm)...")
    subtitle_words = align_script_subtitles(script, timings)
    ass_path = build_karaoke_ass(subtitle_words, work_dir / f"{slug}.ass")
    out_mp4 = root / "out" / f"{slug}.mp4"
    qa = assemble_final_video(
        silent_video=silent_mp4,
        narration_wav=Path(timings["master_wav"]),
        ass_path=ass_path,
        fonts_dir=root / "assets" / "fonts",
        out_mp4=out_mp4,
    )

    # Notion approval queue payload / sync (status Render, never Aprobado/Publicado)
    sources_text = "; ".join(f"{s['label']} ({s['url']})" for s in script["sources"])
    notion_res = push_to_notion_queue(
        title=script["title"],
        status="Render",
        format_name=template["format"],
        script_summary=full_narration,
        render_path=str(out_mp4),
        sources_text=sources_text,
        originality_score=orig["originality_score"],
        payload_out=root / "out" / f"{slug}_notion_payload.json",
    )

    report = {
        "slug": slug,
        "title": script["title"],
        "template_path": str(template_path),
        "format": template["format"],
        "format_justification": template["format_justification"],
        "originality": orig,
        "voice": {"engine": timings["engine"], "voice": timings["voice"], "duration_sec": timings["total_duration_sec"]},
        "qa": qa,
        "notion": notion_res,
    }
    report_path = root / "out" / f"{slug}_report.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"DONE -> {out_mp4}")
    print(f"LUFS -> {qa['loudness']['integrated_lufs']} LUFS (TP {qa['loudness']['true_peak_dbtp']} dBTP)")
    print(f"REPORT -> {report_path}")
    return 0


def main() -> int:
    p = argparse.ArgumentParser(prog="factory", description="Irovion AI Programmatic Video Factory")
    sub = p.add_subparsers(dest="cmd", required=True)

    r = sub.add_parser("run", help="Run the full end-to-end video pipeline")
    r.add_argument("--slug", required=True, help="Episode slug (e.g. orinoco-lago-maracaibo)")
    r.add_argument("--topic", default="", help="Topic hint for template format scoring / LLM generation")
    r.add_argument("--refs", required=True, help="Comma-separated reference URLs")
    r.add_argument("--format", default=None, help="Optional override format (otherwise derived from refs)")
    r.add_argument("--script-file", default=None, help="Path to script JSON (or omit to use LLM via env key)")
    r.add_argument("--tts-engine", default="edge", choices=["edge", "kokoro"])
    r.add_argument("--voice", default=None)
    r.add_argument("--root", default=".", help="Factory root directory")
    r.set_defaults(func=cmd_run)

    args = p.parse_args()
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
