# Irovion Docu Studio

Remotion documentary pipeline for Irovion AI. The reference episode is **Orinoco → Lago de Maracaibo (v3)**, the approved published cut, in 9:16 (`1080x1920`) and 4:5 (`1080x1350`).

This folder sits next to the HyperFrames factory (`./run.sh`, `src/factory/render_hf.py`). Component equivalences live in [TEMPLATES.md](TEMPLATES.md). Asset sources live in [MEDIA.md](MEDIA.md) and [CREDITS.md](CREDITS.md).

## Brand rules (Flujo Silencioso v3)

Use the palette as an **accent** over footage and satellite imagery:

| Token | Hex | Use |
|---|---|---|
| Forest | `#0D261F` | Dark ground |
| Surface | `#14352B` | Panels |
| Border | `#1E4438` | Hairlines |
| Ivory | `#F7F5EE` | Primary text on dark |
| Sage | `#9BB3A8` | Secondary / source lines |
| Lime | `#B8E62E` | Highlights **only on dark backgrounds** |
| Deep green | `#145A45` | Accent **on ivory** |

Typography: **Plus Jakarta Sans** (titles, captions) and **IBM Plex Mono** (figures, kickers, sources). Fonts ship under `public/fonts` (SIL OFL 1.1).

Every figure carries a **source and date**. Assumption beats show a visible **SUPUESTO** label. Voice masters at **-16 LUFS**. Sound design uses **real ambience only**, mixed low under the voice. No synthesized sounds, beeps, ticks, or whooshes.

Safe zones (9:16): top 224 px, bottom 388 px, right 148 px, left 64 px. The 4:5 feed uses tighter bands in `src/theme.ts`.

## Requirements

- Node.js 20.19+, 22.13+, or 24+
- Python 3.11+ with Pillow (`pip install -r requirements.txt`)
- FFmpeg / ffprobe with `loudnorm` and `ebur128`
- `ELEVENLABS_API_KEY` for voice and music generation

```bash
cd docu
cp .env.example .env   # then put the key in the environment, never in git
export ELEVENLABS_API_KEY=...
npm install
pip install -r requirements.txt
```

## Pipeline

Run the steps in order. `./run.sh` executes the full chain after media and the lockup are in place.

### 1. Voice generation

Narration text lives in `src/data/scenes.json`. Numbers are written out in Spanish words.

```bash
python3 scripts/gen_voice_and_music.py --voice-only
```

The script calls ElevenLabs TTS `POST /v1/text-to-speech/mxfnT7ZdnXVUiapCJnjq/with-timestamps` with voice **Juan** and model `eleven_multilingual_v2`. Character alignment is grouped into word timestamps and written to `src/data/voice_timings_v3.json`. Scene MP3s and `public/audio/v3/narration.mp3` stay gitignored.

### 2. Timings

The episode reads `src/data/voice_timings_v3.json` for scene cuts, karaoke captions, and the DÍA 83 impact frame (the word `días` in the lake-fill scene). Regenerating the voice rewrites that file; re-render after any timing change.

### 3. Instrumental music

```bash
python3 scripts/gen_voice_and_music.py --music-only
```

Calls ElevenLabs Music `POST /v1/music` with model `music_v2_5` (ElevenLabs Music v2.5), `force_instrumental: true`, and `music_length_ms` equal to the video duration. The prompt is documented in [CREDITS.md](CREDITS.md). Output: `public/audio/v3/score.mp3`.

`python3 scripts/gen_voice_and_music.py` with no flags generates voice, then music.

### 4. Maps and B-roll

```bash
python3 scripts/build_satellite_maps.py
python3 scripts/prep_media.py
```

`build_satellite_maps.py` downloads Esri World Imagery tiles and Natural Earth GeoJSON (CC0), then writes `public/maps/*.jpg` and updates `src/data/satellite_maps.json`. `prep_media.py` grades the five B-roll clips to 1080x1920 30 fps and extracts real ambience WAVs.

Place the transparent lockup at `public/brand/lockup-v3-dark-transparent.png` (see [MEDIA.md](MEDIA.md)).

### 5. Ambient and music mix with ducking

```bash
python3 scripts/mix_v3.py
```

- Voice high-pass + two-pass loudnorm to -16 LUFS
- Original score trimmed to the video, faded, and dipped near the DÍA 83 impact, then normalized ~16.5 LU under the voice
- Real ambience (B-roll water/wind + public-domain thunder) normalized ~18 LU under the voice
- Sidechain ducking of the bed under the voice
- Final master `public/audio/v3/mix_v3.wav` at **-16 LUFS integrated** and **true peak <= -1 dBTP** via two-pass `loudnorm` and `ebur128`

### 6. Remotion render

```bash
./scripts/render.sh
```

Renders:

- `OrinocoMaracaiboV3` — 9:16, 1080x1920
- `OrinocoMaracaiboV3Feed4x5` — 4:5, 1080x1350

Delivery encode: H.264, 30 fps, `yuv420p`, AAC 48 kHz, `+faststart`. Outputs go to `out/` (gitignored).

Preview without a full render:

```bash
npx remotion studio
npx remotion still BrandStill out/brand-still.png --frame=30
npx tsc --noEmit
```

### 7. Verification

```bash
python3 scripts/verify.py
```

Checks each MP4 with **ffprobe** (H.264, size, 30 fps, yuv420p, AAC 48 kHz), measures **ebur128** integrated loudness and true peak, and writes a 1 fps **frame strip** PNG under `out/`.

## One-command run

```bash
cd docu
./run.sh
```

Requires `ELEVENLABS_API_KEY`, graded-source B-roll in `public/broll/`, and the lockup PNG.

## Approved published renders

The approved finals (not stored in git):

- https://irovion-media-assets-lexaso.vercel.app/curiosidades-2026-12-31/orinoco-maracaibo-v3-9x16.mp4
- https://irovion-media-assets-lexaso.vercel.app/curiosidades-2026-12-31/orinoco-maracaibo-v3-4x5.mp4
