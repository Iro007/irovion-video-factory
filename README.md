# Irovion Video Factory

Programmatic vertical video factory (`1080x1920`, `30 fps`, H.264/AAC, `-16 LUFS`) built for **Irovion AI** using the **Flujo Silencioso v3** brand system.

## Architecture & Pipeline

1. **Reference Ingestion (`src/factory/ingest.py`)** — Uses `yt-dlp` with multi-player-client fallbacks (`default` → `android_vr,tv_embedded` → `ios,mweb` → public HTTP fallback; never uses user cookies or captcha bypasses) to extract metadata and WebVTT transcripts, cached under `cache/refs/`.
2. **Multi-Format Template Analyzer (`src/factory/analyze.py`)** — Analyzes 1–N outlier references and emits an OpenMontage-inspired template JSON (`templates/<slug>_template.json`) with a `format` field and beat plan. **No format is hardcoded**: supports `data_calculation`, `comparison`, `ranking`, `second_person_story`, and `myth_vs_data`.
3. **Script & Originality Gate (`src/factory/scriptgen.py`, `src/factory/originality.py`)** — Loads a script JSON or calls a pluggable OpenAI-compatible LLM (`OPENAI_API_KEY` / `XAI_API_KEY`). Validates verifiable source URLs and labeled assumptions, then runs a 3-gram/4-gram Jaccard + stopword-filtered content cosine originality check against all references and previous scripts (fails if similarity exceeds threshold).
4. **Voice-First TTS (`src/factory/voice.py`)** — Synthesizes voice **before** rendering visuals, cached by SHA-256 of `(engine, voice, rate, text)` in `cache/tts/`. Supports `edge-tts` (`es-VE-SebastianNeural`, default) and local `kokoro-onnx` (`em_alex`, `ef_dora`, `em_santa`). Tightens dead silences with `auto-editor`, measures exact per-scene durations via `ffprobe`, and extracts word-level timestamps with `faster-whisper` (using FFmpeg 16 kHz PCM decoding to avoid PyAV v17 `metadata_errors` incompatibility).
5. **HTML + GSAP Scene Rendering (`src/factory/render_hf.py`)** — Generates a self-contained **HyperFrames** (`v0.10.84`) portrait composition using local **Plus Jakarta Sans** & **IBM Plex Mono** fonts and **Flujo Silencioso v3** tokens (`#0D261F`, `#14352B`, `#1E4438`, `#F7F5EE`, `#B8E62E` on dark only, `#145A45` on ivory). Timed strictly to measured voice durations. Remotion (`/workspace/irovion-radar-studio`) remains available as an alternative renderer.
6. **FFmpeg Finishing (`src/factory/assemble.py`)** — Builds karaoke-style `.ass` subtitles (`\kf` word highlight), runs two-pass `loudnorm=I=-16:TP=-1.5:LRA=11` to `-16 LUFS`, burns in subtitles, encodes H.264/AAC `1080x1920@30fps`, and verifies output with `ffprobe` + integrated LUFS measurement.
Subtitle text is derived exclusively from each scene's `narration` in the script (`src/factory/subtitles.py`). Faster-whisper supplies only timing. Script and recognized words are normalized, numeric tokens are expanded into Spanish words, and a global sequence alignment maps script tokens to timestamps. Unmatched spans are interpolated. Written script numbers are displayed as Spanish-formatted digits derived from the script itself (or preserve the original wording with `numeric_digits=False`). Each number and its unit form an indivisible subtitle chunk, and consecutive subtitle events do not overlap. Run the regression tests with:

```bash
PYTHONPATH=src .venv/bin/python -m unittest discover -s tests -v
```

7. **Notion Approval Queue (`src/factory/notion_queue.py`)** — Pushes episodes to `Cola de videos Irovion` via `NOTION_TOKEN` + `NOTION_VIDEO_QUEUE_DB_ID` (or writes a JSON payload to `out/<slug>_notion_payload.json` when no token is configured). **Hard guardrail**: only `Plantilla`, `Guion`, and `Render` can be set automatically; `Aprobado` and `Publicado` are strictly manual by Ignacio.

## Installation

```bash
# 1. Node dependencies (HyperFrames + GSAP)
npm install

# 2. Python environment (Python 3.11+, uv recommended)
uv venv .venv
uv pip install --python .venv/bin/python -e .

# 3. Fonts (Plus Jakarta Sans & IBM Plex Mono)
mkdir -p assets/fonts
curl -fsSL 'https://github.com/google/fonts/raw/main/ofl/plusjakartasans/PlusJakartaSans%5Bwght%5D.ttf' -o assets/fonts/PlusJakartaSans.ttf
curl -fsSL 'https://github.com/google/fonts/raw/main/ofl/ibmplexmono/IBMPlexMono-Regular.ttf' -o assets/fonts/IBMPlexMono-Regular.ttf
curl -fsSL 'https://github.com/google/fonts/raw/main/ofl/ibmplexmono/IBMPlexMono-Bold.ttf' -o assets/fonts/IBMPlexMono-Bold.ttf
```

Optional local Kokoro ONNX model (for `--tts-engine kokoro`):

```bash
mkdir -p cache/kokoro
curl -fsSL -L 'https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/kokoro-v1.0.onnx' -o cache/kokoro/kokoro-v1.0.onnx
curl -fsSL -L 'https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/voices-v1.0.bin' -o cache/kokoro/voices-v1.0.bin
```

## One-Command Run

```bash
./run.sh
```

Or explicitly via Python CLI:

```bash
PYTHONPATH=src .venv/bin/python -m factory run \
  --slug orinoco-lago-maracaibo \
  --refs "https://www.youtube.com/watch?v=AKehU1_amE8,https://www.youtube.com/watch?v=FmfvPk8mBkg,https://www.youtube.com/watch?v=lykQqBb253A,https://www.youtube.com/watch?v=2BABZ6kVXu4" \
  --script-file scripts/orinoco_maracaibo_script.json \
  --tts-engine edge
```

Or with `make` (if installed):

```bash
make episode TOPIC=orinoco-lago-maracaibo
```

### Voice A/B Test (Kokoro vs. edge-tts)

```bash
.venv/bin/python scripts/ab_voice_test.py
```

### Notion Queue Sync (Optional Env Vars)

```bash
export NOTION_TOKEN="ntn_..."
export NOTION_VIDEO_QUEUE_DB_ID="<database-id>"
```

When unset, the pipeline writes `out/<slug>_notion_payload.json` for manual or MCP sync.

## Documentary pipeline (`docu/`)

The Remotion documentary studio lives in [`docu/`](docu/). It is the approved Orinoco / Maracaibo v3 pipeline: ElevenLabs voice and original music, word timings, real ambience with ducking, a -16 LUFS master, and 9:16 plus 4:5 renders.

Requirements: Node.js 20.19+ / 22.13+ / 24+, Python 3.11+ with Pillow, FFmpeg/ffprobe, and `ELEVENLABS_API_KEY`. Copy [`docu/.env.example`](docu/.env.example) and export the key; never commit it.

```bash
cd docu
npm install
pip install -r requirements.txt
export ELEVENLABS_API_KEY=...   # from the environment, not git

python3 scripts/gen_voice_and_music.py   # Juan TTS + instrumental score + timings JSON
python3 scripts/build_satellite_maps.py  # Esri World Imagery + Natural Earth
python3 scripts/prep_media.py            # grade B-roll, extract real ambience
python3 scripts/mix_v3.py                # ducking mix, -16 LUFS, true peak <= -1 dBTP
./scripts/render.sh                      # 1080x1920 and 1080x1350, H.264 30 fps, AAC 48 kHz, faststart
python3 scripts/verify.py                # ffprobe + ebur128 + frame strip
```

Or `./run.sh` inside `docu/` after B-roll and the lockup PNG are in place. Full notes: [`docu/README.md`](docu/README.md), [`docu/MEDIA.md`](docu/MEDIA.md), [`docu/TEMPLATES.md`](docu/TEMPLATES.md), [`docu/CREDITS.md`](docu/CREDITS.md). Template equivalences with the HyperFrames archetypes (`map_hook`, `orinoco_river_map`, `lake_fill_counter`, and the rest) are linked from [`docs/TEMPLATES.md`](docs/TEMPLATES.md).
