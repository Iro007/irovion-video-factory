# Reusable HyperFrames Templates (Irovion Video Factory)

The Remotion documentary equivalents of these archetypes live in [`docu/TEMPLATES.md`](../docu/TEMPLATES.md). Mapping: `map_hook` → `BrollShot` + `KineticTitle`; `lake_volume_card` → `BrollShot` + `MapFlyover` + `DataCallout`; `orinoco_river_map` → `MapFlyover` + `RiverTrace` + `DataCallout`; `lake_fill_counter` → `MapFlyover` + `WaterFill`; `range_bars_assumption` → `BrollShot` + `RangeBarsOverlay`; `twist_lockup_close` → `BrollShot` + `KineticTitle` + transparent lockup.

All scene archetypes in `src/factory/render_hf.py` are parameterized via each scene's `visual_archetype` and `visual` object in the script JSON. Every template follows **Flujo Silencioso v3** (`#0D261F`, `#14352B`, `#1E4438`, `#F7F5EE`, `#B8E62E` strictly on dark, `#145A45` strictly on ivory), **Video Studio safe zones** (`220 px` top, `140 px` right, `380 px` bottom, karaoke subtitles in the `62%–72%` height band), and smooth GSAP easing (`power3.out` / `expo.out` / `power2.out` / `power1.inOut`, never bounce or elastic).

## Global Scene Parameters
- `visual_archetype`: one of the 6 templates below.
- `narration`: Spanish narration text (source of truth for TTS and force-aligned karaoke `.ass` subtitles; write numbers in words for natural TTS).
- `background_video` *(optional, scene-level or `visual.background_video`)*: path to a local MP4/WebM B-roll clip. When set, the template renders as an **overlay on video footage** with an automatic dark forest gradient scrim (`.bg-footage` + `.bg-scrim`) for legibility.
- `visual.source_label`: source citation rendered in `IBM Plex Mono` `22 px` in the bottom footer.
- Script-level `map_asset`: path to a projected map JSON (default `assets/maps/venezuela_orinoco_maracaibo.json`, generated from public-domain Natural Earth data via `scripts/build_venezuela_map.py`).
- Script-level `closing_lockup`: path to transparent PNG lockup (default `/workspace/demo-facturas-studio/public/captures/lockup-v3-dark-transparent.png`).

---

## 1. `map_hook` — Kinetic Headline + Animated Country/Basin Map (No Opening Logo)
- **Use for:** 0–2 s hook with kinetic word-by-word headline (`Plus Jakarta Sans` ExtraBold), subtle camera push (`1.0 → 1.08`), map callouts, and river stroke preview.
- **Parameters (`visual`):** `headline`, `source_label`.

## 2. `lake_volume_card` — Ivory Metric Count-Up + Zoomed Basin Card
- **Use for:** Base data beat on warm ivory (`#F7F5EE` + `#145A45`, zero lime). Animates a rolling `tabular-nums` count-up, zoomed SVG basin inset, and secondary unit punch-in card.
- **Parameters (`visual`):** `kicker`, `count_target` (int), `unit`, `secondary_number`, `secondary_unit`, `source_label`.

## 3. `orinoco_river_map` — Directional Mask Wipe + West-to-East River Draw
- **Use for:** Flow/rate beat on dark ground. Uses a directional clip-path wipe, `stroke-dashoffset` river animation (lime `#B8E62E` + SVG blur glow, tributaries in `#9BB3A8` at 40%), rolling rate count-up, and formula pill.
- **Parameters (`visual`):** `kicker`, `count_target` (int), `unit`, `daily_formula`, `source_label`.

## 4. `lake_fill_counter` — Real-Polygon Water Fill + Synchronized Dual Counters
- **Use for:** Hero calculation result. Clips an animated sine-wave water surface (lime `#B8E62E` 70% → `#145A45` gradient, no blue) inside the real basin polygon while rolling both the hero counter (`0 → count_target`) and basin fill percentage (`0% → 100%`) on the exact same `power2.out` curve (held steady `≥ 0.6 s`).
- **Parameters (`visual`):** `kicker`, `count_target` (int), `unit`, `formula`, `source_label`.

## 5. `range_bars_assumption` — Animated Range Bars + Explicit Assumption Band
- **Use for:** Sensitivity/range/complication beat on ivory. Displays an `ESTIMACIÓN CON SUPUESTO` header band, kinetic section title, staggered horizontal bars with rolling value counters, and a bordered assumption callout.
- **Parameters (`visual`):** `kicker`, `assumption_band`, `headline`, `bars[]` (`{ label, target, suffix, pct, highlight }`), `assumption_note`, `source_label`.

## 6. `twist_lockup_close` — Scale Twist Headline + Brand Lockup Close (No CTA)
- **Use for:** Closing ~4 s beat. Kinetic takeaway line transitions cleanly (`power2.in` → `expo.out`) to the transparent Irovion AI lockup PNG and handle line.
- **Parameters (`visual`):** `headline`, `handle`, `source_label`.

## Running Any Script With These Templates
```bash
cd /workspace/irovion-video-factory
./run.sh <slug> <path/to/script.json>
```
