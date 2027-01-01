# Media manifest — Docu Studio

Rendered MP4s, WAV/MP3 masters, satellite JPEGs, and B-roll stay out of git. This file lists where each asset comes from and how to regenerate or download it.

## Included in git

| Asset | Path | Source | License |
|---|---|---|---|
| Plus Jakarta Sans | `public/fonts/PlusJakartaSans.ttf` | Google Fonts | SIL OFL 1.1 |
| IBM Plex Mono Regular / Bold | `public/fonts/IBMPlexMono-Regular.ttf`, `IBMPlexMono-Bold.ttf` | Google Fonts | SIL OFL 1.1 |
| Distant thunder and rain | `public/sfx/thunder_pd.ogg` | Wikimedia Commons `File:Rain_and_thunder_(1).ogg` by `ezwa` | Public Domain |
| Satellite map config | `src/data/satellite_maps.json` | Projected from Natural Earth + Esri tile grid | Vectors CC0; imagery attributed on screen |
| Published word timings | `src/data/voice_timings_v3.json` | ElevenLabs with-timestamps (reference timings for the approved cut) | Generated for Irovion AI |
| Narration script | `src/data/scenes.json` | Episode copy, numbers written in words | Original |

## Generate locally

| Asset | How |
|---|---|
| Narration MP3 + scene stems | `export ELEVENLABS_API_KEY=...` then `python3 scripts/gen_voice_and_music.py --voice-only`. Writes `public/audio/v3/narration.mp3` and updates `src/data/voice_timings_v3.json`. |
| Instrumental score | `python3 scripts/gen_voice_and_music.py --music-only`. Writes `public/audio/v3/score.mp3` with ElevenLabs Music (`music_v2_5`), length of the video, prompt in [CREDITS.md](CREDITS.md). |
| Satellite JPEGs | `python3 scripts/build_satellite_maps.py`. Downloads Esri World Imagery tiles (`https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer`) into `public/maps/venezuela_sat.jpg` and `public/maps/maracaibo_sat.jpg`. Keep the on-screen attribution `Satélite: Esri World Imagery`. |
| Natural Earth GeoJSON | The same script downloads `ne_50m_admin_0_countries`, `ne_10m_rivers_lake_centerlines`, and `ne_10m_lakes` from `nvkelso/natural-earth-vector` into `cache/ne/` (CC0). |
| Graded B-roll + ambience WAVs | Place raw clips in `public/broll/` and run `python3 scripts/prep_media.py`. |
| Final mix | `python3 scripts/mix_v3.py` → `public/audio/v3/mix_v3.wav`. |
| Episode renders | `./scripts/render.sh` → `out/orinoco-maracaibo-v3-9x16.mp4` and `out/orinoco-maracaibo-v3-4x5.mp4`. |

## B-roll (AI-generated, re-graded with ffmpeg)

Place these files in `public/broll/` before grading:

- `orinoco_hook.mp4`
- `maracaibo_aerial.mp4`
- `orinoco_delta.mp4`
- `catatumbo_storm.mp4`
- `venezuela_dusk.mp4`

They are original 9:16 AI-generated documentary clips for Irovion AI. `scripts/prep_media.py` scales/crops to 1080x1920, 30 fps, applies the Flujo Silencioso grade, strips the video audio for Remotion, and extracts the real clip ambience. Label them `Imágenes ilustrativas` on screen.

If the original generation pipeline is unavailable, recreate equivalent 9:16 clips (Orinoco aerial, Lake Maracaibo aerial, Orinoco delta, Catatumbo storm, Venezuela dusk) and grade them with the same script.

## Brand lockup

`lockup-v3-dark-transparent.png` is a proprietary Irovion AI Flujo Silencioso v3 asset. This repository does not contain the PNG.

Place it at:

```
docu/public/brand/lockup-v3-dark-transparent.png
```

The closing scene loads that path. The HyperFrames factory copies the same lockup from the script field `closing_lockup` into the render tree.

## Approved published renders

Download the approved finals (do not commit them):

- 9:16: https://irovion-media-assets-lexaso.vercel.app/curiosidades-2026-12-31/orinoco-maracaibo-v3-9x16.mp4
- 4:5: https://irovion-media-assets-lexaso.vercel.app/curiosidades-2026-12-31/orinoco-maracaibo-v3-4x5.mp4

```bash
mkdir -p out
curl -fsSL -o out/orinoco-maracaibo-v3-9x16.mp4 \
  https://irovion-media-assets-lexaso.vercel.app/curiosidades-2026-12-31/orinoco-maracaibo-v3-9x16.mp4
curl -fsSL -o out/orinoco-maracaibo-v3-4x5.mp4 \
  https://irovion-media-assets-lexaso.vercel.app/curiosidades-2026-12-31/orinoco-maracaibo-v3-4x5.mp4
```
