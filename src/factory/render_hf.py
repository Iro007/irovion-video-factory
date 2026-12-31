"""HyperFrames HTML + GSAP v2 motion renderer using Flujo Silencioso v3 & Video Studio art direction."""
from __future__ import annotations

import html
import json
import os
import shutil
import subprocess
from pathlib import Path
from typing import Any


def _esc(val: Any) -> str:
    return html.escape(str(val or ""))


def _kinetic_words_html(text: str) -> str:
    words = str(text or "").split()
    return " ".join(f'<span class="kw">{_esc(w)}</span>' for w in words)


def _scene_theme(idx: int, role: str) -> str:
    # Dark/Ivory alternation only on idea changes:
    # Hook (dark) -> Step 1 Volume (ivory) -> Step 2 Orinoco Map (dark)
    # -> Step 3 Fill Lake (dark) -> Step 4 Range & Assumption (ivory) -> Close (dark)
    if role in ("base_data", "complication_range"):
        return "ivory"
    return "dark"


def _find_word_time(scene_words: list[dict[str, Any]], needle: str, fallback: float) -> float:
    n = needle.lower()
    for w in scene_words:
        if n in str(w.get("text", "")).lower():
            return float(w["start"])
    return fallback


def _load_map_asset(script: dict[str, Any], project_root: Path) -> dict[str, Any] | None:
    rel = script.get("map_asset")
    if not rel:
        default = project_root / "assets" / "maps" / "venezuela_orinoco_maracaibo.json"
        if default.exists():
            return json.loads(default.read_text(encoding="utf-8"))
        return None
    p = Path(rel)
    if not p.is_absolute():
        p = project_root / p
    if p.exists():
        return json.loads(p.read_text(encoding="utf-8"))
    return None


def _build_map_svg(
    map_data: dict[str, Any],
    svg_id: str,
    *,
    show_orinoco: bool = True,
    show_tribs: bool = True,
    show_lake: bool = True,
    show_water_fill: bool = False,
    ivory_mode: bool = False,
    viewbox_override: str | None = None,
) -> str:
    vb = viewbox_override or map_data["viewBox"]
    ve_fill = "#E4DFD1" if ivory_mode else "#14352B"
    ve_stroke = "#145A45" if ivory_mode else "#1E4438"
    lake_stroke = "#145A45" if ivory_mode else "#F7F5EE"
    mb = map_data["maracaibo_bbox"]

    ve_paths = "".join(
        f'<path d="{d}" fill="{ve_fill}" stroke="{ve_stroke}" stroke-width="1.5"/>'
        for d in map_data["venezuela_paths"]
    )
    trib_paths = ""
    if show_tribs:
        trib_paths = (
            '<g class="map-tribs" opacity="0.4">'
            + "".join(
                f'<path d="{d}" fill="none" stroke="#9BB3A8" stroke-width="1.4" stroke-linecap="round"/>'
                for d in map_data["tributary_paths"]
            )
            + "</g>"
        )
    ori_paths = ""
    if show_orinoco:
        ori_paths = (
            f'<g class="map-orinoco" filter="url(#glow-{svg_id})">'
            + "".join(
                f'<path class="orinoco-stroke" d="{d}" fill="none" stroke="#B8E62E" stroke-width="3.6" stroke-linecap="round" stroke-linejoin="round"/>'
                for d in map_data["orinoco_paths"]
            )
            + "</g>"
        )

    water_block = ""
    if show_water_fill:
        # Rising water clipped strictly inside the real Lake Maracaibo polygon.
        # Sine-wave surface (amplitude ~3.5px), lime #B8E62E (70%) -> #145A45 gradient, NO BLUE.
        wx = mb["x"] - 20
        ww = mb["w"] + 40
        wy_empty = mb["y"] + mb["h"] + 12
        wh = mb["h"] + 30
        wave_d = (
            f"M 0 6 Q 16 2 32 6 T 64 6 T 96 6 T 128 6 T 160 6 T 192 6 "
            f"L 192 {wh} L 0 {wh} Z"
        )
        water_block = f"""
        <clipPath id="clip-lake-{svg_id}">
          <path d="{map_data['maracaibo_path']}"/>
        </clipPath>
        <g clip-path="url(#clip-lake-{svg_id})">
          <g class="water-rise" transform="translate({wx:.1f}, {wy_empty:.1f})">
            <path class="water-wave" d="{wave_d}" fill="url(#water-grad-{svg_id})"/>
          </g>
        </g>
        """

    lake_block = ""
    if show_lake:
        lake_block = (
            f'<path class="lake-outline" d="{map_data["maracaibo_path"]}" '
            f'fill="none" stroke="{lake_stroke}" stroke-width="2.4" stroke-linejoin="round"/>'
        )

    return f"""
    <svg id="{svg_id}" class="geo-svg" viewBox="{vb}" preserveAspectRatio="xMidYMid meet">
      <defs>
        <filter id="glow-{svg_id}" x="-25%" y="-25%" width="150%" height="150%">
          <feGaussianBlur stdDeviation="6.5" result="blur"/>
          <feComponentTransfer in="blur" result="soft">
            <feFuncA type="linear" slope="0.32"/>
          </feComponentTransfer>
          <feMerge>
            <feMergeNode in="soft"/>
            <feMergeNode in="SourceGraphic"/>
          </feMerge>
        </filter>
        <linearGradient id="water-grad-{svg_id}" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stop-color="#B8E62E" stop-opacity="0.72"/>
          <stop offset="100%" stop-color="#145A45" stop-opacity="0.96"/>
        </linearGradient>
      </defs>
      <g class="map-camera">
        <g class="map-ve">{ve_paths}</g>
        {trib_paths}
        {ori_paths}
        {water_block}
        {lake_block}
      </g>
    </svg>
    """


def _render_scene_inner(
    scene: dict[str, Any],
    theme: str,
    map_data: dict[str, Any] | None,
    has_lockup: bool,
) -> str:
    vis = scene.get("visual", {})
    arch = scene.get("visual_archetype", "metric_card")
    kicker = _esc(vis.get("kicker", ""))
    headline = vis.get("headline", "")

    if arch == "map_hook" and map_data:
        svg = _build_map_svg(map_data, "svg-hook", show_orinoco=True, show_tribs=True, show_lake=True)
        return f"""
        <div class="stage">
          <h1 class="hero-question">{_kinetic_words_html(headline)}</h1>
          <div class="map-frame hook-map">
            {svg}
            <div class="map-callout callout-lake">
              <span class="callout-line"></span>
              <span class="callout-text">LAGO DE MARACAIBO</span>
            </div>
            <div class="map-callout callout-orinoco">
              <span class="callout-line"></span>
              <span class="callout-text">RÍO ORINOCO</span>
            </div>
          </div>
        </div>
        """

    if arch == "lake_volume_card" and map_data:
        mb = map_data["maracaibo_bbox"]
        pad = 38
        lake_vb = f"{mb['x'] - pad:.1f} {mb['y'] - pad:.1f} {mb['w'] + 2*pad:.1f} {mb['h'] + 2*pad:.1f}"
        svg = _build_map_svg(
            map_data,
            "svg-vol",
            show_orinoco=False,
            show_tribs=False,
            show_lake=True,
            ivory_mode=True,
            viewbox_override=lake_vb,
        )
        return f"""
        <div class="stage">
          <div class="kicker anim-up">{kicker}</div>
          <div class="hero-metric-row anim-up">
            <span class="mono-hero count-up" data-target="{int(vis.get('count_target', 280))}">0</span>
            <span class="mono-unit">{_esc(vis.get('unit', 'km³'))}</span>
          </div>
          <div class="split-card anim-up">
            <div class="mini-map">{svg}</div>
            <div class="mini-meta">
              <div class="callout-text ivory-label">CUENCA REAL</div>
              <div class="mini-sub">Lago de Maracaibo</div>
              <div class="sec-metric punch-metric">
                <div class="sec-num">{_esc(vis.get('secondary_number', '280.000.000.000'))}</div>
                <div class="sec-unit">{_esc(vis.get('secondary_unit', 'm³ de agua'))}</div>
              </div>
            </div>
          </div>
        </div>
        """

    if arch == "orinoco_river_map" and map_data:
        svg = _build_map_svg(map_data, "svg-ori", show_orinoco=True, show_tribs=True, show_lake=True)
        return f"""
        <div class="stage">
          <div class="kicker anim-up">{kicker}</div>
          <div class="hero-metric-row anim-up">
            <span class="mono-hero count-up" data-target="{int(vis.get('count_target', 39000))}">0</span>
            <span class="mono-unit">{_esc(vis.get('unit', 'm³/s'))}</span>
          </div>
          <div class="map-frame orinoco-map">
            {svg}
            <div class="map-callout callout-ori-flow">
              <span class="callout-line"></span>
              <span class="callout-text">OESTE → ESTE · DELTA</span>
            </div>
          </div>
          <div class="formula-pill daily-pill">{_esc(vis.get('daily_formula', ''))}</div>
        </div>
        """

    if arch == "lake_fill_counter" and map_data:
        mb = map_data["maracaibo_bbox"]
        pad = 24
        lake_vb = f"{mb['x'] - pad:.1f} {mb['y'] - pad:.1f} {mb['w'] + 2*pad:.1f} {mb['h'] + 2*pad:.1f}"
        svg = _build_map_svg(
            map_data,
            "svg-fill",
            show_orinoco=False,
            show_tribs=False,
            show_lake=True,
            show_water_fill=True,
            viewbox_override=lake_vb,
        )
        return f"""
        <div class="stage">
          <div class="kicker anim-up">{kicker}</div>
          <div class="fill-grid">
            <div class="fill-basin">{svg}</div>
            <div class="fill-counters">
              <div class="counter-block">
                <div class="hero-days count-days">0</div>
                <div class="hero-days-unit">{_esc(vis.get('unit', 'días'))}</div>
              </div>
              <div class="pct-block">
                <span class="pct-val count-pct">0%</span>
                <span class="pct-label">DE LA CUENCA</span>
              </div>
            </div>
          </div>
          <div class="formula-pill fill-formula">{_esc(vis.get('formula', ''))}</div>
        </div>
        """

    if arch == "range_bars_assumption":
        bars = vis.get("bars", [])
        bars_html = ""
        for bi, b in enumerate(bars):
            pct = max(10, min(100, int(b.get("pct", 50))))
            hi = " highlight" if b.get("highlight") else ""
            bars_html += f"""
            <div class="bar-item bar-item-{bi}">
              <div class="bar-head">
                <span class="bar-label">{_esc(b.get('label'))}</span>
                <span class="bar-val bar-count-{bi}" data-target="{int(b.get('target', 0))}" data-suffix="{_esc(b.get('suffix', ''))}">0{_esc(b.get('suffix', ''))}</span>
              </div>
              <div class="bar-track">
                <div class="bar-fill{hi} bar-fill-{bi}" style="width:{pct}%"></div>
              </div>
            </div>
            """
        return f"""
        <div class="stage">
          <div class="assumption-band anim-up">{_esc(vis.get('assumption_band', 'ESTIMACIÓN CON SUPUESTO'))}</div>
          <div class="kicker anim-up">{kicker}</div>
          <h2 class="section-title">{_kinetic_words_html(headline)}</h2>
          <div class="bars-stack">{bars_html}</div>
          <div class="assumption-note">{_esc(vis.get('assumption_note', ''))}</div>
        </div>
        """

    # twist_lockup_close (or fallback)
    lockup_tag = (
        '<img class="closing-lockup" src="./assets/img/lockup-v3-dark-transparent.png" alt="Irovion AI"/>'
        if has_lockup
        else '<div class="outro-brand">IROVION AI</div>'
    )
    return f"""
    <div class="stage close-stage">
      <div class="close-answer">
        <h2 class="twist-headline">{_kinetic_words_html(headline)}</h2>
        <div class="accent-rule"></div>
      </div>
      <div class="close-brand">
        {lockup_tag}
        <div class="closing-handle">{_esc(vis.get('handle', '@irovion.ai · Curiosidades de Venezuela'))}</div>
      </div>
    </div>
    """


def build_hyperframes_project(
    script: dict[str, Any],
    timings: dict[str, Any],
    project_root: Path,
    hf_dir: Path,
) -> Path:
    """Create a self-contained HyperFrames HTML+GSAP portrait project with real Natural Earth map & motion."""
    if hf_dir.exists():
        shutil.rmtree(hf_dir)
    (hf_dir / "assets" / "fonts").mkdir(parents=True, exist_ok=True)
    (hf_dir / "assets" / "js").mkdir(parents=True, exist_ok=True)
    (hf_dir / "assets" / "img").mkdir(parents=True, exist_ok=True)

    for font_file in (project_root / "assets" / "fonts").glob("*.ttf"):
        shutil.copy2(font_file, hf_dir / "assets" / "fonts" / font_file.name)
    gsap_src = project_root / "node_modules" / "gsap" / "dist" / "gsap.min.js"
    shutil.copy2(gsap_src, hf_dir / "assets" / "js" / "gsap.min.js")

    lockup_src = Path(
        script.get(
            "closing_lockup",
            "/workspace/demo-facturas-studio/public/captures/lockup-v3-dark-transparent.png",
        )
    )
    has_lockup = False
    if lockup_src.exists():
        shutil.copy2(lockup_src, hf_dir / "assets" / "img" / "lockup-v3-dark-transparent.png")
        has_lockup = True

    map_data = _load_map_asset(script, project_root)
    mb = map_data["maracaibo_bbox"] if map_data else {"x": 127.6, "y": 131.5, "w": 61.9, "h": 94.6}

    (hf_dir / "hyperframes.json").write_text(
        json.dumps(
            {
                "$schema": "https://hyperframes.heygen.com/schema/hyperframes.json",
                "paths": {"blocks": "compositions", "components": "compositions/components", "assets": "assets"},
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    total_dur = round(float(timings["total_duration_sec"]) + 0.25, 3)
    scene_map = {s["id"]: s for s in script["scenes"]}
    timed_scenes = timings["scenes"]

    scene_blocks: list[str] = []
    beat_timestamps: list[float] = []

    js_lines: list[str] = [
        "const tl = gsap.timeline({ paused: true });",
        "gsap.set('.scene', { autoAlpha: 0 });",
        "const _esFmt = new Intl.NumberFormat('es-ES'); function fmtEs(n) { return _esFmt.format(Math.round(n)); }",
        "document.querySelectorAll('.orinoco-stroke').forEach(p => { const len = p.getTotalLength(); p.style.strokeDasharray = len; p.style.strokeDashoffset = len; });",
    ]

    for idx, ts in enumerate(timed_scenes):
        sc = scene_map[ts["id"]]
        vis = sc.get("visual", {})
        theme = _scene_theme(idx, ts["role"])
        arch = sc.get("visual_archetype", "metric_card")
        sid = f"scene-{idx}"
        start = float(ts["start_sec"])
        end = float(timed_scenes[idx + 1]["start_sec"]) if idx + 1 < len(timed_scenes) else total_dur
        dur = round(end - start, 3)
        swords = ts.get("words", [])

        # NO logo at the start (Scene 1 hook); subtle step counter on scenes 2..N-1; clean close on last scene
        top_html = ""
        if idx > 0 and idx < len(timed_scenes) - 1:
            top_html = f'<div class="top-meta"><span>{idx + 1:02d} / {len(timed_scenes):02d}</span></div>'

        bg_video_html = ""
        bg_vid = sc.get("background_video") or vis.get("background_video")
        if bg_vid:
            bg_src = Path(bg_vid)
            if bg_src.exists():
                dst_vid = hf_dir / "assets" / "img" / bg_src.name
                shutil.copy2(bg_src, dst_vid)
                bg_video_html = (
                    f'<video class="bg-footage" src="./assets/img/{_esc(bg_src.name)}" '
                    f'muted playsinline preload="auto"></video><div class="bg-scrim"></div>'
                )
        src_label = _esc(vis.get("source_label", ""))
        footer_html = f'<div class="source-footer">FUENTE · {src_label}</div>' if src_label else ""

        inner = _render_scene_inner(sc, theme, map_data, has_lockup)
        scene_blocks.append(
            f'<section id="{sid}" class="scene theme-{theme} clip" data-start="{start:.3f}" '
            f'data-duration="{dur:.3f}" data-track-index="0">'
            f"{bg_video_html}{top_html}{inner}{footer_html}</section>"
        )

        # Scene enter (clean cut or directional wipe; no bounce/elastic)
        beat_timestamps.append(round(start, 2))
        js_lines.append(f"tl.set('#{sid}', {{ autoAlpha: 1 }}, {start:.3f});")

        # Kinetic word-by-word headline (translateY 24->0, stagger 0.05s, power3.out)
        js_lines.append(
            f"tl.fromTo('#{sid} .kw', {{ y: 24, opacity: 0 }}, "
            f"{{ y: 0, opacity: 1, duration: 0.38, stagger: 0.05, ease: 'power3.out' }}, {start + 0.02:.3f});"
        )
        js_lines.append(
            f"tl.fromTo('#{sid} .anim-up', {{ y: 22, opacity: 0 }}, "
            f"{{ y: 0, opacity: 1, duration: 0.40, stagger: 0.09, ease: 'power3.out' }}, {start + 0.04:.3f});"
        )

        if arch == "map_hook":
            t_lake = _find_word_time(swords, "Maracaibo", start + 1.4)
            t_ori = _find_word_time(swords, "Orinoco", start + 3.0)
            beat_timestamps.extend([round(t_lake, 2), round(t_ori, 2)])
            # Subtle camera push-in 1.0 -> 1.08 on Venezuela map (power1.inOut)
            js_lines.append(
                f"tl.fromTo('#{sid} .map-camera', {{ scale: 1.0, transformOrigin: '25% 28%' }}, "
                f"{{ scale: 1.08, duration: 1.8, ease: 'power1.inOut' }}, {start + 0.4:.3f});"
            )
            js_lines.append(
                f"tl.fromTo('#{sid} .callout-lake', {{ opacity: 0, x: -16 }}, "
                f"{{ opacity: 1, x: 0, duration: 0.36, ease: 'power3.out' }}, {t_lake:.3f});"
            )
            js_lines.append(
                f"tl.to('#{sid} .orinoco-stroke', {{ strokeDashoffset: 0, duration: 1.2, ease: 'power2.out' }}, {t_ori - 0.35:.3f});"
            )
            js_lines.append(
                f"tl.fromTo('#{sid} .callout-orinoco', {{ opacity: 0, x: 16 }}, "
                f"{{ opacity: 1, x: 0, duration: 0.36, ease: 'power3.out' }}, {t_ori:.3f});"
            )

        elif arch == "lake_volume_card":
            t_280 = _find_word_time(swords, "doscientos", start + 1.2)
            t_sec = _find_word_time(swords, "millones", start + 4.0)
            beat_timestamps.extend([round(t_280, 2), round(t_sec, 2)])
            target_v = int(vis.get("count_target", 280))
            js_lines.append(
                f"(() => {{ const o = {{ v: 0 }}; const el = document.querySelector('#{sid} .count-up'); "
                f"tl.to(o, {{ v: {target_v}, duration: 1.1, ease: 'power2.out', onUpdate: () => {{ el.textContent = fmtEs(o.v); }} }}, {start + 0.35:.3f}); }})();"
            )
            js_lines.append(
                f"tl.fromTo('#{sid} .map-camera', {{ scale: 1.0, transformOrigin: '50% 50%' }}, "
                f"{{ scale: 1.08, duration: 1.8, ease: 'power1.inOut' }}, {t_280:.3f});"
            )
            js_lines.append(
                f"tl.fromTo('#{sid} .punch-metric', {{ y: 24, opacity: 0, scale: 0.96 }}, "
                f"{{ y: 0, opacity: 1, scale: 1, duration: 0.42, ease: 'expo.out' }}, {max(start + 2.5, t_sec - 0.7):.3f});"
            )

        elif arch == "orinoco_river_map":
            t_39 = _find_word_time(swords, "treinta", start + 1.4)
            t_day = _find_word_time(swords, "día", start + 4.2)
            beat_timestamps.extend([round(start + 0.6, 2), round(t_39, 2), round(t_day, 2)])
            target_v = int(vis.get("count_target", 39000))
            # Directional mask wipe + Orinoco drawing west -> east
            js_lines.append(
                f"tl.fromTo('#{sid} .orinoco-map', {{ clipPath: 'inset(0 100% 0 0)' }}, "
                f"{{ clipPath: 'inset(0 0% 0 0)', duration: 0.42, ease: 'power3.out' }}, {start + 0.05:.3f});"
            )
            js_lines.append(
                f"tl.to('#{sid} .orinoco-stroke', {{ strokeDashoffset: 0, duration: 2.0, stagger: 0.12, ease: 'power2.out' }}, {start + 0.45:.3f});"
            )
            js_lines.append(
                f"tl.fromTo('#{sid} .map-camera', {{ scale: 1.0, transformOrigin: '64% 55%' }}, "
                f"{{ scale: 1.08, duration: 2.0, ease: 'power1.inOut' }}, {start + 0.55:.3f});"
            )
            js_lines.append(
                f"(() => {{ const o = {{ v: 0 }}; const el = document.querySelector('#{sid} .count-up'); "
                f"tl.to(o, {{ v: {target_v}, duration: 1.3, ease: 'power2.out', onUpdate: () => {{ el.textContent = fmtEs(o.v); }} }}, {t_39 - 0.15:.3f}); }})();"
            )
            js_lines.append(
                f"tl.fromTo('#{sid} .callout-ori-flow', {{ opacity: 0, y: 12 }}, "
                f"{{ opacity: 1, y: 0, duration: 0.35, ease: 'power3.out' }}, {t_39 + 0.6:.3f});"
            )
            js_lines.append(
                f"tl.fromTo('#{sid} .daily-pill', {{ y: 22, opacity: 0 }}, "
                f"{{ y: 0, opacity: 1, duration: 0.40, ease: 'expo.out' }}, {t_day - 0.25:.3f});"
            )

        elif arch == "lake_fill_counter":
            t_fill_start = start + 0.55
            t_fill_end = _find_word_time(swords, "días", start + 3.8)
            fill_dur = max(1.8, min(3.4, t_fill_end - t_fill_start))
            t_formula = _find_word_time(swords, "Menos", t_fill_start + fill_dur + 0.2)
            beat_timestamps.extend([round(t_fill_start, 2), round(t_fill_start + fill_dur / 2, 2), round(t_formula, 2)])

            wy_empty = mb["y"] + mb["h"] + 10
            wy_full = mb["y"] - 8
            wx = mb["x"] - 20
            target_days = int(vis.get("count_target", 83))

            # Rising water inside real Lake Maracaibo clipPath + subtle sine wave translation
            js_lines.append(
                f"tl.fromTo('#{sid} .water-rise', {{ attr: {{ transform: 'translate({wx:.1f}, {wy_empty:.1f})' }} }}, "
                f"{{ attr: {{ transform: 'translate({wx:.1f}, {wy_full:.1f})' }}, duration: {fill_dur:.3f}, ease: 'power2.out' }}, {t_fill_start:.3f});"
            )
            js_lines.append(
                f"tl.fromTo('#{sid} .water-wave', {{ x: 0 }}, {{ x: -64, duration: {fill_dur + 1.5:.3f}, ease: 'none' }}, {t_fill_start:.3f});"
            )
            # Synchronized day counter (0 -> 83) + basin % counter (0% -> 100%), same power2.out easing, held >= 0.6s
            js_lines.append(
                f"(() => {{ const o = {{ d: 0, p: 0 }}; const ed = document.querySelector('#{sid} .count-days'); const ep = document.querySelector('#{sid} .count-pct'); "
                f"tl.to(o, {{ d: {target_days}, p: 100, duration: {fill_dur:.3f}, ease: 'power2.out', "
                f"onUpdate: () => {{ ed.textContent = Math.round(o.d); ep.textContent = Math.round(o.p) + '%'; }} }}, {t_fill_start:.3f}); }})();"
            )
            js_lines.append(
                f"tl.fromTo('#{sid} .map-camera', {{ scale: 1.0, transformOrigin: '50% 50%' }}, "
                f"{{ scale: 1.07, duration: 1.9, ease: 'power1.inOut' }}, {t_fill_start:.3f});"
            )
            js_lines.append(
                f"tl.fromTo('#{sid} .fill-formula', {{ y: 20, opacity: 0 }}, "
                f"{{ y: 0, opacity: 1, duration: 0.40, ease: 'power3.out' }}, {t_formula - 0.1:.3f});"
            )

        elif arch == "range_bars_assumption":
            t_b0 = _find_word_time(swords, "máximo", start + 1.8)
            t_b1 = t_b0 + 1.7
            t_b2 = _find_word_time(swords, "mínimo", start + 5.2)
            t_note = _find_word_time(swords, "supuesto", start + 7.8)
            beat_timestamps.extend([round(t_b0, 2), round(t_b1, 2), round(t_b2, 2), round(t_note, 2)])
            for bi, bt in enumerate([t_b0, t_b1, t_b2]):
                js_lines.append(
                    f"tl.fromTo('#{sid} .bar-item-{bi}', {{ y: 18, opacity: 0 }}, "
                    f"{{ y: 0, opacity: 1, duration: 0.36, ease: 'power3.out' }}, {bt:.3f});"
                )
                js_lines.append(
                    f"tl.fromTo('#{sid} .bar-fill-{bi}', {{ scaleX: 0, transformOrigin: 'left center' }}, "
                    f"{{ scaleX: 1, duration: 0.65, ease: 'power2.out' }}, {bt + 0.08:.3f});"
                )
                js_lines.append(
                    f"(() => {{ const el = document.querySelector('#{sid} .bar-count-{bi}'); if (!el) return; "
                    f"const tgt = parseInt(el.dataset.target, 10); const suf = el.dataset.suffix || ''; const o = {{ v: 0 }}; "
                    f"tl.to(o, {{ v: tgt, duration: 0.65, ease: 'power2.out', onUpdate: () => {{ el.textContent = fmtEs(o.v) + suf; }} }}, {bt + 0.08:.3f}); }})();"
                )
            js_lines.append(
                f"tl.fromTo('#{sid} .assumption-note', {{ y: 16, opacity: 0 }}, "
                f"{{ y: 0, opacity: 1, duration: 0.38, ease: 'power3.out' }}, {t_note - 0.15:.3f});"
            )

        elif arch == "twist_lockup_close":
            # ~4s closing: answer in one large line -> lockup-v3-dark-transparent.png + @irovion.ai (NO CTA)
            t_lockup = max(start + 3.2, end - 3.9)
            beat_timestamps.extend([round(start + 1.5, 2), round(t_lockup, 2)])
            js_lines.append(
                f"tl.fromTo('#{sid} .accent-rule', {{ scaleX: 0, transformOrigin: 'left center' }}, "
                f"{{ scaleX: 1, duration: 0.45, ease: 'power3.out' }}, {start + 0.45:.3f});"
            )
            js_lines.append(
                f"tl.to('#{sid} .close-answer', {{ y: -18, opacity: 0, duration: 0.25, ease: 'power2.in' }}, {t_lockup - 0.26:.3f});"
            )
            js_lines.append(
                f"tl.fromTo('#{sid} .close-brand', {{ y: 22, opacity: 0, scale: 0.96 }}, "
                f"{{ y: 0, opacity: 1, scale: 1, duration: 0.45, ease: 'expo.out' }}, {t_lockup:.3f});"
            )

        if idx < len(timed_scenes) - 1:
            js_lines.append(f"tl.set('#{sid}', {{ autoAlpha: 0 }}, {end:.3f});")

    js_lines.append("window.__timelines = window.__timelines || {};")
    js_lines.append('window.__timelines["main"] = tl;')
    js_lines.append("tl.seek(0);")

    # Save motion plan with measured average shot/beat length (ASL)
    beat_timestamps = sorted(set(beat_timestamps))
    asl = round(total_dur / max(len(beat_timestamps), 1), 2)
    (hf_dir / "motion_plan.json").write_text(
        json.dumps(
            {
                "total_duration_sec": total_dur,
                "visual_beats_count": len(beat_timestamps),
                "average_shot_length_sec": asl,
                "beat_timestamps_sec": beat_timestamps,
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    # Flujo Silencioso v3 + Video Studio Art Direction v2 CSS
    # Safe zones: 220px top, 140px right, 380px bottom; subtitles at 62%-72% (y=1190..1380)
    index_html = f"""<!doctype html>
<html lang="es" data-resolution="portrait">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=1080, height=1920" />
    <script src="./assets/js/gsap.min.js"></script>
    <style>
      @font-face {{
        font-family: "Plus Jakarta Sans";
        src: url("./assets/fonts/PlusJakartaSans.ttf") format("truetype");
        font-weight: 200 800;
        font-style: normal;
      }}
      @font-face {{
        font-family: "IBM Plex Mono";
        src: url("./assets/fonts/IBMPlexMono-Regular.ttf") format("truetype");
        font-weight: 400;
        font-style: normal;
      }}
      @font-face {{
        font-family: "IBM Plex Mono";
        src: url("./assets/fonts/IBMPlexMono-Bold.ttf") format("truetype");
        font-weight: 700;
        font-style: normal;
      }}
      :root {{
        --bg-dark: #0D261F;
        --surface-dark: #14352B;
        --card-dark: #1E4438;
        --ivory: #F7F5EE;
        --lime: #B8E62E;
        --emerald: #145A45;
        --muted: #9BB3A8;
        --font-display: "Plus Jakarta Sans", sans-serif;
        --font-mono: "IBM Plex Mono", monospace;
      }}
      * {{ box-sizing: border-box; margin: 0; padding: 0; }}
      html, body {{
        width: 1080px;
        height: 1920px;
        overflow: hidden;
        background: var(--bg-dark);
        font-family: var(--font-display);
      }}
      #root {{ position: relative; width: 1080px; height: 1920px; }}
      .scene {{
        position: absolute;
        inset: 0;
        width: 1080px;
        height: 1920px;
        /* Safe zones: 220px top, 140px right, 380px bottom */
        padding: 220px 140px 380px 84px;
        display: flex;
        flex-direction: column;
        justify-content: space-between;
      }}
      .theme-dark {{
        background: radial-gradient(circle at 80% 16%, #1E4438 0%, #14352B 36%, #0D261F 85%);
        color: var(--ivory);
      }}
      .theme-ivory {{
        background: var(--ivory);
        color: var(--bg-dark);
      }}
      .top-meta {{
        position: absolute;
        top: 150px;
        right: 140px;
        font-family: var(--font-mono);
        font-size: 22px;
        letter-spacing: 0.08em;
        color: var(--muted);
      }}
      .theme-ivory .top-meta {{ color: var(--emerald); opacity: 0.72; }}
      /* Visual stage strictly stays above y=1160px so subtitles at 62-72% (y=1200..1370) NEVER collide */
      .stage {{
        height: 920px;
        display: flex;
        flex-direction: column;
        justify-content: flex-start;
        gap: 26px;
        position: relative;
      }}
      .kicker {{
        font-family: var(--font-mono);
        font-size: 24px;
        font-weight: 700;
        letter-spacing: 0.08em;
        text-transform: uppercase;
      }}
      .theme-dark .kicker {{ color: var(--lime); }}
      .theme-ivory .kicker {{ color: var(--emerald); }}
      .kw {{ display: inline-block; margin-right: 0.14em; }}
      .hero-question {{
        font-size: 86px;
        line-height: 1.04;
        font-weight: 800;
        letter-spacing: -0.02em;
      }}
      .section-title {{
        font-size: 62px;
        line-height: 1.08;
        font-weight: 800;
        letter-spacing: -0.02em;
      }}
      .twist-headline {{
        font-size: 74px;
        line-height: 1.08;
        font-weight: 800;
        letter-spacing: -0.02em;
      }}
      .hero-metric-row {{
        display: flex;
        align-items: baseline;
        gap: 20px;
      }}
      .mono-hero {{
        font-family: var(--font-mono);
        font-variant-numeric: tabular-nums;
        font-size: 132px;
        font-weight: 700;
        line-height: 0.95;
        letter-spacing: -0.03em;
      }}
      .theme-dark .mono-hero {{ color: var(--lime); }}
      .theme-ivory .mono-hero {{ color: var(--emerald); }}
      .mono-unit {{
        font-family: var(--font-mono);
        font-size: 42px;
        font-weight: 700;
      }}
      .map-frame {{
        position: relative;
        width: 100%;
        height: 550px;
        border-radius: 24px;
        background: rgba(13, 38, 31, 0.72);
        border: 1.5px solid var(--card-dark);
        overflow: hidden;
      }}
      .orinoco-map {{ height: 500px; }}
      .geo-svg {{ width: 100%; height: 100%; display: block; }}
      .map-callout {{
        position: absolute;
        display: flex;
        align-items: center;
        gap: 10px;
        opacity: 0;
      }}
      .callout-lake {{ top: 88px; left: 26px; }}
      .callout-orinoco {{ bottom: 96px; right: 26px; flex-direction: row-reverse; }}
      .callout-ori-flow {{ bottom: 26px; left: 28px; }}
      .callout-line {{
        width: 34px;
        height: 1.5px;
        background: var(--ivory);
        opacity: 0.8;
      }}
      .callout-text {{
        font-family: var(--font-mono);
        font-size: 22px;
        font-weight: 700;
        letter-spacing: 0.04em;
        text-transform: uppercase;
        color: var(--ivory);
        background: rgba(13, 38, 31, 0.85);
        padding: 6px 12px;
        border-radius: 8px;
        border: 1px solid var(--card-dark);
      }}
      .ivory-label {{
        background: transparent;
        color: var(--emerald);
        border: none;
        padding: 0;
      }}
      .split-card {{
        display: flex;
        gap: 28px;
        align-items: center;
        padding: 28px;
        border-radius: 24px;
        background: #ECE8DC;
        border: 1.5px solid #D5CFC0;
      }}
      .mini-map {{
        width: 300px;
        height: 360px;
        border-radius: 18px;
        background: var(--ivory);
        border: 1.5px solid #D5CFC0;
        overflow: hidden;
        flex-shrink: 0;
      }}
      .mini-meta {{
        display: flex;
        flex-direction: column;
        gap: 16px;
      }}
      .mini-sub {{
        font-size: 36px;
        font-weight: 800;
        color: var(--bg-dark);
      }}
      .sec-metric {{
        padding: 20px 22px;
        border-radius: 16px;
        background: var(--ivory);
        border: 1.5px solid var(--emerald);
        opacity: 0;
      }}
      .sec-num {{
        font-family: var(--font-mono);
        font-variant-numeric: tabular-nums;
        font-size: 34px;
        font-weight: 700;
        color: var(--emerald);
      }}
      .sec-unit {{
        font-family: var(--font-mono);
        font-size: 22px;
        color: var(--bg-dark);
        margin-top: 4px;
      }}
      .fill-grid {{
        display: flex;
        gap: 28px;
        align-items: center;
        height: 540px;
      }}
      .fill-basin {{
        width: 410px;
        height: 520px;
        border-radius: 24px;
        background: rgba(13, 38, 31, 0.8);
        border: 1.5px solid var(--card-dark);
        overflow: hidden;
        flex-shrink: 0;
      }}
      .fill-counters {{
        display: flex;
        flex-direction: column;
        gap: 28px;
        flex: 1;
      }}
      .counter-block {{
        padding: 32px 28px;
        border-radius: 24px;
        background: var(--surface-dark);
        border: 2px solid var(--lime);
      }}
      .hero-days {{
        font-family: var(--font-mono);
        font-variant-numeric: tabular-nums;
        font-size: 156px;
        font-weight: 700;
        line-height: 0.92;
        color: var(--lime);
      }}
      .hero-days-unit {{
        font-size: 46px;
        font-weight: 800;
        color: var(--ivory);
        margin-top: 6px;
      }}
      .pct-block {{
        display: flex;
        flex-direction: column;
        gap: 4px;
        padding: 20px 26px;
        border-radius: 18px;
        background: var(--surface-dark);
        border: 1.5px solid var(--card-dark);
      }}
      .pct-val {{
        font-family: var(--font-mono);
        font-variant-numeric: tabular-nums;
        font-size: 56px;
        font-weight: 700;
        color: var(--ivory);
      }}
      .pct-label {{
        font-family: var(--font-mono);
        font-size: 22px;
        letter-spacing: 0.06em;
        color: var(--muted);
      }}
      .formula-pill {{
        font-family: var(--font-mono);
        font-variant-numeric: tabular-nums;
        font-size: 26px;
        font-weight: 700;
        padding: 18px 24px;
        border-radius: 16px;
        background: var(--surface-dark);
        border: 1.5px solid var(--card-dark);
        color: var(--ivory);
        opacity: 0;
      }}
      .assumption-band {{
        align-self: flex-start;
        font-family: var(--font-mono);
        font-size: 22px;
        font-weight: 700;
        letter-spacing: 0.08em;
        padding: 10px 18px;
        border-radius: 10px;
        background: var(--emerald);
        color: var(--ivory);
      }}
      .bars-stack {{
        display: flex;
        flex-direction: column;
        gap: 24px;
        margin-top: 6px;
      }}
      .bar-item {{ opacity: 0; }}
      .bar-head {{
        display: flex;
        justify-content: space-between;
        font-family: var(--font-mono);
        font-variant-numeric: tabular-nums;
        font-size: 26px;
        font-weight: 700;
        margin-bottom: 8px;
        color: var(--bg-dark);
      }}
      .bar-track {{
        width: 100%;
        height: 36px;
        border-radius: 10px;
        background: #DDD8CA;
        overflow: hidden;
      }}
      .bar-fill {{
        height: 100%;
        border-radius: 10px;
        background: #6D9183;
      }}
      .bar-fill.highlight {{ background: var(--emerald); }}
      .assumption-note {{
        font-family: var(--font-mono);
        font-size: 23px;
        line-height: 1.35;
        padding: 16px 20px;
        border-radius: 14px;
        background: #ECE8DC;
        border: 1.5px solid var(--emerald);
        color: var(--bg-dark);
        opacity: 0;
      }}
      .close-stage {{
        justify-content: center;
      }}
      .close-answer {{
        display: flex;
        flex-direction: column;
        gap: 28px;
      }}
      .accent-rule {{
        width: 180px;
        height: 10px;
        border-radius: 6px;
        background: var(--lime);
      }}
      .close-brand {{
        position: absolute;
        inset: 0;
        display: flex;
        flex-direction: column;
        align-items: center;
        justify-content: center;
        gap: 28px;
        opacity: 0;
      }}
      .closing-lockup {{
        width: 560px;
        height: auto;
        display: block;
      }}
      .closing-handle {{
        font-family: var(--font-mono);
        font-size: 26px;
        font-weight: 700;
        letter-spacing: 0.04em;
        color: var(--muted);
      }}
      .source-footer {{
        font-family: var(--font-mono);
        font-size: 22px;
        letter-spacing: 0.03em;
        color: var(--muted);
      }}
      .bg-footage {{
        position: absolute;
        inset: 0;
        width: 1080px;
        height: 1920px;
        object-fit: cover;
        z-index: 0;
      }}
      .bg-scrim {{
        position: absolute;
        inset: 0;
        background: linear-gradient(180deg, rgba(13,38,31,0.72) 0%, rgba(13,38,31,0.52) 50%, rgba(13,38,31,0.84) 100%);
        z-index: 1;
      }}
      .scene > *:not(.bg-footage):not(.bg-scrim) {{ position: relative; z-index: 2; }}
      .theme-ivory .source-footer {{
        color: var(--emerald);
        opacity: 0.78;
      }}
    </style>
  </head>
  <body>
    <div id="root" data-composition-id="main" data-start="0" data-duration="{total_dur:.3f}" data-width="1080" data-height="1920">
      {"".join(scene_blocks)}
    </div>
    <script>
      {chr(10).join(js_lines)}
    </script>
  </body>
</html>
"""
    (hf_dir / "index.html").write_text(index_html, encoding="utf-8")
    return hf_dir


def render_with_hyperframes(hf_dir: Path, out_mp4: Path, project_root: Path, fps: int = 30) -> Path:
    """Invoke HyperFrames CLI to render index.html to a silent MP4."""
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    hf_bin = project_root / "node_modules" / ".bin" / "hyperframes"
    env = os.environ.copy()
    env["HYPERFRAMES_NO_TELEMETRY"] = "1"
    res = subprocess.run(
        [
            str(hf_bin),
            "render",
            str(hf_dir),
            "--fps",
            str(fps),
            "--quality",
            "looks",
            "--output",
            str(out_mp4),
        ],
        env=env,
        capture_output=True,
        text=True,
        timeout=300,
    )
    if res.returncode != 0 or not out_mp4.exists():
        raise RuntimeError(f"HyperFrames render failed (exit {res.returncode}): {res.stderr or res.stdout}")
    return out_mp4
