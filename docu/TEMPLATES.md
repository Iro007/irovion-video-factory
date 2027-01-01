# Irovion Docu Studio — Reusable Documentary Templates

Project root: `docu/`  
Brand system: **Flujo Silencioso v3** used as an **accent** (semi-transparent glass panels `rgba(10, 29, 23, 0.74)`, `#B8E62E` lime highlights on dark imagery, `#F7F5EE` ivory text, `#9BB3A8` sage secondary, `#145A45` on ivory, `Plus Jakarta Sans` + `IBM Plex Mono`, transparent lockup `lockup-v3-dark-transparent.png`).  
Safe zones enforced globally in `src/theme.ts`: **top 224 px, bottom 388 px, right 148 px, left 64 px** (usable width `868 px`). The 4:5 feed uses `SAFE_4X5`.

Factory HyperFrames templates: [`docs/TEMPLATES.md`](../docs/TEMPLATES.md).

---

## Component Catalog & Equivalences with the HyperFrames factory

Every Remotion component maps to a factory `visual_archetype` in `src/factory/render_hf.py`:

| Remotion Component (`src/components/`) | Factory HyperFrames Archetype (`docs/TEMPLATES.md`) | Upgrade over the factory slide | Key Props |
|---|---|---|---|
| `BrollShot` + `KineticTitle` | `map_hook` | Full-bleed graded 9:16 B-roll + Ken Burns zoom/pan + masked kinetic headline within 0.5 s | `src`, `durationInFrames`, `zoomFrom/To`, `scrimOpacity`, `lines`, `kicker` |
| `BrollShot` + `MapFlyover` + `DataCallout` | `lake_volume_card` | Aerial B-roll cut to 2.5D tilted Esri satellite flyover + glass `tabular-nums` animated counter | `imageSrc`, `keyframes`, `target`, `unit`, `secondary`, `formula` |
| `MapFlyover` + `RiverTrace` + `DataCallout` | `orinoco_river_map` | Real Esri World Imagery satellite tiles + 2.5D perspective camera + glowing `#B8E62E` `strokeDashoffset` river trace + landmark pins | `paths`, `tributaryPaths`, `startFrame/endFrame`, `landmarks` |
| `MapFlyover` + `WaterFill` | `lake_fill_counter` | Real satellite close-up + rising animated water gradient and wave crest clipped to the Natural Earth polygon + live `DÍA 01 → 83` HUD | `lakePath`, `bbox`, `startFrame/endFrame` |
| `BrollShot` + `RangeBarsOverlay` | `range_bars_assumption` | Glass animated horizontal bars over atmospheric storm B-roll + explicit `SUPUESTO` banner | `bars[]` (`label`, `targetDays`, `pct`, `highlight`, `startFrame`), `assumptionNote` |
| `BrollShot` + `KineticTitle` + transparent lockup | `twist_lockup_close` | Twilight B-roll + kinetic takeaway + glass transparent `lockup-v3-dark-transparent.png` panel | `lines`, `lockup`, `handle` |
| `LowerThirdSource` + `WordCaptions` | Global footer and karaoke captions | Word-timed 4-word documentary captions with `#B8E62E` active word + mono source/date/assumption footer inside safe zones | `words[]`, `source`, `assumptionBadge` |

Brand rules that apply to every template: sources and dates on every figure, visible **SUPUESTO** labels, lime only on dark backgrounds, `#145A45` on ivory, voice at -16 LUFS, real ambience only.

---

## How to Build a New Episode

1. **Voice + word timestamps.** Edit `src/data/scenes.json` (write numbers in Spanish words) and run `python3 scripts/gen_voice_and_music.py`. Outputs `src/data/voice_timings_v3.json` and `public/audio/v3/narration.mp3`. Point a new episode composition at its own timings file if you keep more than one episode.
2. **Satellite basemaps + pixel-aligned GeoJSON.** Adjust bounding boxes in `scripts/build_satellite_maps.py` and run it to stitch Esri World Imagery tiles and project Natural Earth GeoJSON into `src/data/satellite_maps.json`.
3. **B-roll grade, music, and master.** Place raw 9:16 clips in `public/broll/`, run `scripts/prep_media.py`, generate the score with the music step, then `scripts/mix_v3.py` to master `public/audio/v3/mix_v3.wav` at -16 LUFS / true peak <= -1 dBTP with sidechain ducking.
4. **Render and verify.**

   ```bash
   ./scripts/render.sh
   python3 scripts/verify.py
   ```

Reference composition: `src/episodes/OrinocoMaracaiboV3.tsx` (`OrinocoMaracaiboV3`, `OrinocoMaracaiboV3Feed4x5`).
