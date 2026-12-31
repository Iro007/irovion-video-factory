"""HyperFrames HTML + GSAP renderer using Flujo Silencioso v3 brand system."""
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


def _scene_theme(idx: int, role: str) -> str:
    # Alternate dark forest and warm ivory; hook and hero result stay on dark with lime accent
    if role in ("hook", "calculation_result", "twist_and_close"):
        return "dark"
    return "ivory" if idx % 2 == 1 else "dark"


def _render_scene_inner(scene: dict[str, Any], theme: str) -> str:
    vis = scene.get("visual", {})
    arch = scene.get("visual_archetype", "metric_card")
    kicker = _esc(vis.get("kicker", ""))
    headline = _esc(vis.get("headline", ""))
    big_num = _esc(vis.get("big_number", ""))
    unit = _esc(vis.get("unit", ""))
    sub = _esc(vis.get("subline", ""))
    badge = _esc(vis.get("badge", ""))
    source = _esc(vis.get("source_label", ""))

    badge_html = f'<div class="pill-badge anim-up">{badge}</div>' if badge else ""
    source_html = f'<div class="source-tag anim-up">FUENTE · {source}</div>' if source else ""

    if arch == "kinetic_question":
        return f"""
        <div class="scene-card center-stack">
          <div class="brand-chip anim-up">IROVION AI · CURIOSIDADES DE VENEZUELA</div>
          {badge_html}
          <h1 class="hero-question anim-up">{headline}</h1>
          <div class="accent-rule anim-scale"></div>
          <p class="sub-copy anim-up">{sub}</p>
        </div>
        """

    if arch == "metric_card":
        return f"""
        <div class="scene-card">
          <div class="kicker anim-up">{kicker}</div>
          {badge_html}
          <div class="metric-box anim-up">
            <div class="big-number">{big_num}</div>
            <div class="big-unit">{unit}</div>
          </div>
          <p class="body-copy anim-up">{sub}</p>
          <div class="viz-box anim-up">
            <svg viewBox="0 0 840 240" width="840" height="240" class="lake-svg">
              <rect x="20" y="30" width="800" height="180" rx="22" class="tank-frame"/>
              <rect x="32" y="42" width="776" height="156" rx="14" class="tank-water anim-water"/>
              <text x="420" y="132" text-anchor="middle" class="svg-label">{_esc(vis.get("svg_label", big_num + " " + unit))}</text>
            </svg>
          </div>
          {source_html}
        </div>
        """

    if arch == "formula_flow":
        steps = vis.get("steps", [])
        steps_html = "".join(
            f'<div class="step-row anim-up"><span class="step-key">{_esc(s.get("label"))}</span>'
            f'<span class="step-val">{_esc(s.get("value"))}</span></div>'
            for s in steps
        )
        return f"""
        <div class="scene-card">
          <div class="kicker anim-up">{kicker}</div>
          {badge_html}
          <div class="metric-box compact anim-up">
            <div class="big-number">{big_num}</div>
            <div class="big-unit">{unit}</div>
          </div>
          <div class="steps-stack">{steps_html}</div>
          <p class="body-copy anim-up">{sub}</p>
          {source_html}
        </div>
        """

    if arch == "hero_counter":
        return f"""
        <div class="scene-card center-stack">
          <div class="kicker anim-up">{kicker}</div>
          {badge_html}
          <div class="hero-result-ring anim-scale">
            <div class="hero-number">{big_num}</div>
            <div class="hero-unit">{unit}</div>
          </div>
          <div class="formula-pill anim-up">{_esc(vis.get("formula", ""))}</div>
          <p class="sub-copy anim-up">{sub}</p>
          {source_html}
        </div>
        """

    if arch == "range_bars":
        bars = vis.get("bars", [])
        bars_html = ""
        for b in bars:
            pct = max(8, min(100, int(b.get("pct", 50))))
            hi = " highlight" if b.get("highlight") else ""
            bars_html += f"""
            <div class="bar-item anim-up">
              <div class="bar-head">
                <span class="bar-label">{_esc(b.get("label"))}</span>
                <span class="bar-val">{_esc(b.get("value"))}</span>
              </div>
              <div class="bar-track">
                <div class="bar-fill{hi}" style="width:{pct}%"></div>
              </div>
            </div>
            """
        return f"""
        <div class="scene-card">
          <div class="kicker anim-up">{kicker}</div>
          {badge_html}
          <h2 class="section-title anim-up">{headline}</h2>
          <div class="bars-stack">{bars_html}</div>
          <p class="body-copy anim-up">{sub}</p>
          {source_html}
        </div>
        """

    # twist_card / default
    return f"""
    <div class="scene-card center-stack">
      <div class="kicker anim-up">{kicker}</div>
      {badge_html}
      <h2 class="twist-headline anim-up">{headline}</h2>
      <div class="accent-rule anim-scale"></div>
      <p class="sub-copy anim-up">{sub}</p>
      <div class="outro-brand anim-up">IROVION AI · DATOS VERIFICADOS</div>
    </div>
    """


def build_hyperframes_project(
    script: dict[str, Any],
    timings: dict[str, Any],
    project_root: Path,
    hf_dir: Path,
) -> Path:
    """Create a self-contained HyperFrames HTML+GSAP portrait project timed to voice durations."""
    if hf_dir.exists():
        shutil.rmtree(hf_dir)
    (hf_dir / "assets" / "fonts").mkdir(parents=True, exist_ok=True)
    (hf_dir / "assets" / "js").mkdir(parents=True, exist_ok=True)

    # Copy local fonts and local GSAP so HyperFrames renders 100% offline and deterministically
    for font_file in (project_root / "assets" / "fonts").glob("*.ttf"):
        shutil.copy2(font_file, hf_dir / "assets" / "fonts" / font_file.name)
    gsap_src = project_root / "node_modules" / "gsap" / "dist" / "gsap.min.js"
    shutil.copy2(gsap_src, hf_dir / "assets" / "js" / "gsap.min.js")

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
    js_lines: list[str] = [
        "const tl = gsap.timeline({ paused: true });",
        "gsap.set('.scene', { autoAlpha: 0 });",
    ]

    for idx, ts in enumerate(timed_scenes):
        sc = scene_map[ts["id"]]
        theme = _scene_theme(idx, ts["role"])
        sid = f"scene-{idx}"
        start = float(ts["start_sec"])
        dur = float(ts["duration_sec"])
        end = float(ts["end_sec"])
        if idx == len(timed_scenes) - 1:
            dur = round(total_dur - start, 3)
            end = total_dur
        else:
            next_start = float(timed_scenes[idx + 1]["start_sec"])
            dur = round(next_start - start, 3)
            end = next_start

        inner = _render_scene_inner(sc, theme)
        progress_pct = round(((idx + 1) / len(timed_scenes)) * 100, 1)
        scene_blocks.append(
            f'<section id="{sid}" class="scene theme-{theme} clip" data-start="{start:.3f}" '
            f'data-duration="{dur:.3f}" data-track-index="0">'
            f'<div class="top-bar"><span class="top-tag">IROVION AI</span>'
            f'<span class="top-step">{idx + 1:02d} / {len(timed_scenes):02d}</span></div>'
            f'{inner}'
            f'<div class="progress-track"><div class="progress-fill" style="width:{progress_pct}%"></div></div>'
            f"</section>"
        )

        # Deterministic GSAP animation keyed strictly to measured voice timing
        js_lines.append(f"tl.set('#{sid}', {{ autoAlpha: 1 }}, {start:.3f});")
        js_lines.append(
            f"tl.fromTo('#{sid} .anim-up', {{ y: 34, opacity: 0 }}, "
            f"{{ y: 0, opacity: 1, duration: 0.42, stagger: 0.11, ease: 'power3.out' }}, {start + 0.04:.3f});"
        )
        js_lines.append(
            f"tl.fromTo('#{sid} .anim-scale', {{ scale: 0.88, opacity: 0 }}, "
            f"{{ scale: 1, opacity: 1, duration: 0.48, ease: 'power3.out' }}, {start + 0.16:.3f});"
        )
        js_lines.append(
            f"tl.fromTo('#{sid} .bar-fill', {{ scaleX: 0, transformOrigin: 'left center' }}, "
            f"{{ scaleX: 1, duration: 0.7, stagger: 0.16, ease: 'power2.out' }}, {start + 0.25:.3f});"
        )
        if idx < len(timed_scenes) - 1:
            js_lines.append(f"tl.set('#{sid}', {{ autoAlpha: 0 }}, {end:.3f});")

    js_lines.append("window.__timelines = window.__timelines || {};")
    js_lines.append('window.__timelines["main"] = tl;')
    js_lines.append("tl.seek(0);")

    # Flujo Silencioso v3 CSS — lime #B8E62E ONLY on dark, #145A45 ONLY on ivory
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
      #root {{
        position: relative;
        width: 1080px;
        height: 1920px;
      }}
      .scene {{
        position: absolute;
        inset: 0;
        width: 1080px;
        height: 1920px;
        padding: 120px 84px 410px 84px;
        display: flex;
        flex-direction: column;
        justify-content: space-between;
      }}
      .theme-dark {{
        background: radial-gradient(circle at 82% 14%, #1E4438 0%, #14352B 38%, #0D261F 88%);
        color: var(--ivory);
      }}
      .theme-ivory {{
        background: var(--ivory);
        color: var(--bg-dark);
      }}
      .top-bar {{
        display: flex;
        justify-content: space-between;
        align-items: center;
        font-family: var(--font-mono);
        font-size: 24px;
        letter-spacing: 0.12em;
        opacity: 0.85;
      }}
      .theme-dark .top-tag {{ color: var(--lime); font-weight: 700; }}
      .theme-ivory .top-tag {{ color: var(--emerald); font-weight: 700; }}
      .scene-card {{
        display: flex;
        flex-direction: column;
        gap: 30px;
      }}
      .center-stack {{
        align-items: flex-start;
        justify-content: center;
      }}
      .brand-chip {{
        font-family: var(--font-mono);
        font-size: 22px;
        font-weight: 700;
        letter-spacing: 0.1em;
        padding: 12px 22px;
        border-radius: 999px;
        background: var(--card-dark);
        color: var(--lime);
        border: 2px solid rgba(184, 230, 46, 0.35);
      }}
      .kicker {{
        font-family: var(--font-mono);
        font-size: 26px;
        font-weight: 700;
        letter-spacing: 0.12em;
        text-transform: uppercase;
      }}
      .theme-dark .kicker {{ color: var(--lime); }}
      .theme-ivory .kicker {{ color: var(--emerald); }}
      .pill-badge {{
        display: inline-block;
        align-self: flex-start;
        font-family: var(--font-mono);
        font-size: 22px;
        font-weight: 700;
        letter-spacing: 0.08em;
        padding: 10px 20px;
        border-radius: 12px;
      }}
      .theme-dark .pill-badge {{
        background: rgba(184, 230, 46, 0.16);
        color: var(--lime);
        border: 2px solid var(--lime);
      }}
      .theme-ivory .pill-badge {{
        background: rgba(20, 90, 69, 0.12);
        color: var(--emerald);
        border: 2px solid var(--emerald);
      }}
      .hero-question {{
        font-size: 84px;
        line-height: 1.07;
        font-weight: 800;
        letter-spacing: -0.03em;
      }}
      .twist-headline {{
        font-size: 68px;
        line-height: 1.12;
        font-weight: 800;
        letter-spacing: -0.025em;
      }}
      .section-title {{
        font-size: 56px;
        line-height: 1.14;
        font-weight: 800;
        letter-spacing: -0.02em;
      }}
      .accent-rule {{
        width: 180px;
        height: 10px;
        border-radius: 6px;
      }}
      .theme-dark .accent-rule {{ background: var(--lime); }}
      .theme-ivory .accent-rule {{ background: var(--emerald); }}
      .sub-copy, .body-copy {{
        font-size: 38px;
        line-height: 1.35;
        font-weight: 500;
        opacity: 0.92;
      }}
      .metric-box {{
        padding: 40px 44px;
        border-radius: 28px;
        display: flex;
        align-items: baseline;
        gap: 24px;
      }}
      .metric-box.compact {{ padding: 28px 36px; }}
      .theme-dark .metric-box {{
        background: var(--surface-dark);
        border: 2px solid var(--card-dark);
      }}
      .theme-ivory .metric-box {{
        background: #ECE8DC;
        border: 2px solid #D8D2C2;
      }}
      .big-number {{
        font-family: var(--font-mono);
        font-size: 112px;
        font-weight: 700;
        line-height: 1;
        letter-spacing: -0.04em;
      }}
      .theme-dark .big-number {{ color: var(--lime); }}
      .theme-ivory .big-number {{ color: var(--emerald); }}
      .big-unit {{
        font-family: var(--font-mono);
        font-size: 42px;
        font-weight: 700;
      }}
      .viz-box {{ width: 100%; }}
      .tank-frame {{ fill: none; stroke-width: 5; }}
      .theme-dark .tank-frame {{ stroke: var(--card-dark); }}
      .theme-ivory .tank-frame {{ stroke: var(--emerald); }}
      .theme-dark .tank-water {{ fill: rgba(184, 230, 46, 0.2); }}
      .theme-ivory .tank-water {{ fill: rgba(20, 90, 69, 0.16); }}
      .svg-label {{
        font-family: var(--font-mono);
        font-size: 32px;
        font-weight: 700;
      }}
      .theme-dark .svg-label {{ fill: var(--ivory); }}
      .theme-ivory .svg-label {{ fill: var(--bg-dark); }}
      .steps-stack {{
        display: flex;
        flex-direction: column;
        gap: 18px;
      }}
      .step-row {{
        display: flex;
        justify-content: space-between;
        align-items: center;
        padding: 24px 30px;
        border-radius: 18px;
        font-family: var(--font-mono);
        font-size: 30px;
      }}
      .theme-dark .step-row {{ background: var(--surface-dark); border: 2px solid var(--card-dark); }}
      .theme-ivory .step-row {{ background: #ECE8DC; border: 2px solid #D8D2C2; }}
      .step-val {{ font-weight: 700; }}
      .theme-dark .step-val {{ color: var(--lime); }}
      .theme-ivory .step-val {{ color: var(--emerald); }}
      .hero-result-ring {{
        padding: 48px 56px;
        border-radius: 34px;
        background: var(--surface-dark);
        border: 3px solid var(--lime);
        display: flex;
        align-items: baseline;
        gap: 24px;
      }}
      .hero-number {{
        font-family: var(--font-mono);
        font-size: 156px;
        font-weight: 700;
        line-height: 0.95;
        color: var(--lime);
      }}
      .hero-unit {{
        font-family: var(--font-display);
        font-size: 56px;
        font-weight: 800;
        color: var(--ivory);
      }}
      .formula-pill {{
        font-family: var(--font-mono);
        font-size: 28px;
        padding: 18px 28px;
        border-radius: 16px;
        background: var(--card-dark);
        color: var(--ivory);
      }}
      .bars-stack {{
        display: flex;
        flex-direction: column;
        gap: 26px;
      }}
      .bar-head {{
        display: flex;
        justify-content: space-between;
        font-family: var(--font-mono);
        font-size: 28px;
        font-weight: 700;
        margin-bottom: 10px;
      }}
      .bar-track {{
        width: 100%;
        height: 36px;
        border-radius: 12px;
        overflow: hidden;
      }}
      .theme-dark .bar-track {{ background: var(--surface-dark); }}
      .theme-ivory .bar-track {{ background: #DDD8CA; }}
      .bar-fill {{
        height: 100%;
        border-radius: 12px;
      }}
      .theme-dark .bar-fill {{ background: #4C7A68; }}
      .theme-dark .bar-fill.highlight {{ background: var(--lime); }}
      .theme-ivory .bar-fill {{ background: #6A9081; }}
      .theme-ivory .bar-fill.highlight {{ background: var(--emerald); }}
      .source-tag {{
        font-family: var(--font-mono);
        font-size: 22px;
        letter-spacing: 0.04em;
        opacity: 0.78;
      }}
      .outro-brand {{
        font-family: var(--font-mono);
        font-size: 26px;
        font-weight: 700;
        letter-spacing: 0.14em;
        color: var(--lime);
        margin-top: 16px;
      }}
      .progress-track {{
        width: 100%;
        height: 8px;
        border-radius: 4px;
        overflow: hidden;
      }}
      .theme-dark .progress-track {{ background: var(--card-dark); }}
      .theme-ivory .progress-track {{ background: #D8D2C2; }}
      .progress-fill {{ height: 100%; border-radius: 4px; }}
      .theme-dark .progress-fill {{ background: var(--lime); }}
      .theme-ivory .progress-fill {{ background: var(--emerald); }}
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
