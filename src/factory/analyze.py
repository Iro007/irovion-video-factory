"""Multi-format reference analyzer producing OpenMontage-compatible template JSON.

Supports multiple short-form formats derived from analyzed outlier references:
- data_calculation
- comparison
- ranking
- second_person_story
- myth_vs_data
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any


FORMAT_CATALOG: dict[str, dict[str, Any]] = {
    "data_calculation": {
        "label": "Cálculo con datos verificables",
        "signals": [
            r"cu[aá]nto\s+tardar",
            r"cu[aá]ntos?\b",
            r"kil[oó]metros?",
            r"metros?\s+c[uú]bicos?",
            r"divid|multiplic|por\s+segundo|por\s+d[ií]a|cuentas?\s+hechas",
            r"promedio|volumen|velocidad|distancia|d[ií]as|a[nñ]os",
        ],
        "beats": [
            {
                "id": "hook",
                "role": "hook",
                "target_sec": 4.0,
                "on_screen_text_rule": "Pregunta concreta en <= 12 palabras; visible en los primeros 2 s",
                "visual_archetype": "kinetic_question",
            },
            {
                "id": "data_a",
                "role": "base_data",
                "target_sec": 8.0,
                "on_screen_text_rule": "Dato 1 verificado con unidad grande y etiqueta de fuente",
                "visual_archetype": "metric_card",
            },
            {
                "id": "data_b",
                "role": "rate_data",
                "target_sec": 8.5,
                "on_screen_text_rule": "Dato 2 (tasa/ritmo) + conversión explícita de unidad",
                "visual_archetype": "formula_flow",
            },
            {
                "id": "result",
                "role": "calculation_result",
                "target_sec": 8.5,
                "on_screen_text_rule": "Resultado central animado + barra de progreso / escala",
                "visual_archetype": "hero_counter",
            },
            {
                "id": "complication",
                "role": "complication_range",
                "target_sec": 9.5,
                "on_screen_text_rule": "Rango real (mínimo vs. máximo) + badge explícito SUPUESTO",
                "visual_archetype": "range_bars",
            },
            {
                "id": "twist_close",
                "role": "twist_and_close",
                "target_sec": 7.5,
                "on_screen_text_rule": "Giro de escala memorable + cierre sobrio Irovion AI",
                "visual_archetype": "twist_card",
            },
        ],
    },
    "comparison": {
        "label": "Comparación A vs. B con datos",
        "signals": [
            r"\bvs\.?\b|versus|compar|diferencia|m[aá]s\s+grande|m[aá]s\s+barato|frente\s+a",
        ],
        "beats": [
            {"id": "hook", "role": "hook", "target_sec": 3.5, "on_screen_text_rule": "A vs. B directo en < 2 s", "visual_archetype": "kinetic_question"},
            {"id": "side_a", "role": "subject_a", "target_sec": 9.0, "on_screen_text_rule": "Métrica verificada de A", "visual_archetype": "metric_card"},
            {"id": "side_b", "role": "subject_b", "target_sec": 9.0, "on_screen_text_rule": "Métrica equivalente de B", "visual_archetype": "formula_flow"},
            {"id": "delta", "role": "delta_analysis", "target_sec": 10.0, "on_screen_text_rule": "Brecha exacta y condiciones", "visual_archetype": "range_bars"},
            {"id": "twist_close", "role": "twist_and_close", "target_sec": 8.0, "on_screen_text_rule": "Conclusión verificable + cierre", "visual_archetype": "twist_card"},
        ],
    },
    "ranking": {
        "label": "Ranking / Escala ordenada",
        "signals": [
            r"top\s+\d+|\b\d+\s+datos|ranking|puesto\s+#?\d+|n[uú]mero\s+uno|de\s+menor\s+a\s+mayor",
        ],
        "beats": [
            {"id": "hook", "role": "hook", "target_sec": 3.5, "on_screen_text_rule": "Promesa del ranking en < 2 s", "visual_archetype": "kinetic_question"},
            {"id": "item_3", "role": "rank_3", "target_sec": 9.0, "on_screen_text_rule": "#3 con dato y fuente", "visual_archetype": "metric_card"},
            {"id": "item_2", "role": "rank_2", "target_sec": 9.0, "on_screen_text_rule": "#2 con salto de escala", "visual_archetype": "formula_flow"},
            {"id": "item_1", "role": "rank_1", "target_sec": 10.5, "on_screen_text_rule": "#1 sorpresivo + comparativa", "visual_archetype": "range_bars"},
            {"id": "twist_close", "role": "twist_and_close", "target_sec": 7.5, "on_screen_text_rule": "Cierre con lectura de conjunto", "visual_archetype": "twist_card"},
        ],
    },
    "second_person_story": {
        "label": "Historia en segunda persona (¿Y si...?)",
        "signals": [
            r"¿y\s+si\b|qu[eé]\s+pasar[ií]a\s+si|imagina\s+que|si\s+pudieras|te\s+despiertas",
        ],
        "beats": [
            {"id": "hook", "role": "hook", "target_sec": 3.5, "on_screen_text_rule": "Premisa hipotética en < 2 s", "visual_archetype": "kinetic_question"},
            {"id": "setup", "role": "scenario_setup", "target_sec": 8.5, "on_screen_text_rule": "Regla inicial + primer dato", "visual_archetype": "metric_card"},
            {"id": "escalation", "role": "escalation", "target_sec": 10.0, "on_screen_text_rule": "El problema se complica con números", "visual_archetype": "formula_flow"},
            {"id": "turning_point", "role": "turn", "target_sec": 10.0, "on_screen_text_rule": "Giro inesperado + supuestos claros", "visual_archetype": "range_bars"},
            {"id": "twist_close", "role": "twist_and_close", "target_sec": 7.5, "on_screen_text_rule": "Remate con dato real + cierre", "visual_archetype": "twist_card"},
        ],
    },
    "myth_vs_data": {
        "label": "Mito vs. Dato verificable",
        "signals": [
            r"mito|realidad|falso|verdadero|pensabas|mentira|cre[ií]as",
        ],
        "beats": [
            {"id": "hook", "role": "hook", "target_sec": 3.5, "on_screen_text_rule": "Mito común cuestionado en < 2 s", "visual_archetype": "kinetic_question"},
            {"id": "myth", "role": "popular_belief", "target_sec": 8.0, "on_screen_text_rule": "Lo que suele decirse", "visual_archetype": "metric_card"},
            {"id": "evidence", "role": "verified_data", "target_sec": 10.0, "on_screen_text_rule": "Dato real con fuente y año", "visual_archetype": "hero_counter"},
            {"id": "nuance", "role": "nuance_limits", "target_sec": 9.5, "on_screen_text_rule": "Matiz, rango y supuestos", "visual_archetype": "range_bars"},
            {"id": "twist_close", "role": "twist_and_close", "target_sec": 7.5, "on_screen_text_rule": "Veredicto limpio + cierre", "visual_archetype": "twist_card"},
        ],
    },
}


def detect_format(ref: dict[str, Any]) -> tuple[str, dict[str, int]]:
    corpus = f"{ref.get('title', '')} {ref.get('description', '')} {ref.get('transcript', '')[:1200]}".lower()
    scores: dict[str, int] = {}
    for fmt, spec in FORMAT_CATALOG.items():
        s = 0
        for pat in spec["signals"]:
            s += len(re.findall(pat, corpus, flags=re.I))
        scores[fmt] = s
    best = max(scores, key=lambda k: scores[k])
    if scores[best] == 0:
        best = "data_calculation"
    return best, scores


def analyze_references(
    refs: list[dict[str, Any]],
    topic_hint: str = "",
    preferred_format: str | None = None,
) -> dict[str, Any]:
    """Analyze 1..N ingested references and emit a reusable template JSON."""
    analyzed: list[dict[str, Any]] = []
    aggregate_scores: dict[str, int] = {k: 0 for k in FORMAT_CATALOG}
    wps_samples: list[float] = []

    for r in refs:
        fmt, scores = detect_format(r)
        for k, v in scores.items():
            aggregate_scores[k] += v
        dur = max(float(r.get("duration_sec") or 0), 1.0)
        wc = int(r.get("word_count") or 0)
        wps = round(wc / dur, 2) if wc > 0 and dur > 0 else 2.6
        if 1.2 <= wps <= 4.5:
            wps_samples.append(wps)
        hook_excerpt = " ".join((r.get("transcript") or r.get("title") or "").split()[:14])
        analyzed.append(
            {
                "url": r["url"],
                "id": r["id"],
                "title": r["title"],
                "duration_sec": r["duration_sec"],
                "word_count": wc,
                "words_per_sec": wps,
                "detected_format": fmt,
                "format_scores": scores,
                "hook_excerpt": hook_excerpt,
                "ingest_method": r.get("ingest_method", ""),
            }
        )

    # Also score topic hint lightly if provided
    topic_lower = topic_hint.lower()
    for fmt, spec in FORMAT_CATALOG.items():
        for pat in spec["signals"]:
            if re.search(pat, topic_lower, flags=re.I):
                aggregate_scores[fmt] += 2

    if preferred_format and preferred_format in FORMAT_CATALOG:
        chosen_format = preferred_format
        reason = f"Explicitly requested format '{preferred_format}'."
    else:
        chosen_format = max(aggregate_scores, key=lambda k: aggregate_scores[k])
        top_refs = [a["title"] for a in analyzed if a["detected_format"] == chosen_format]
        reason = (
            f"Selected '{chosen_format}' ({FORMAT_CATALOG[chosen_format]['label']}) "
            f"with aggregate signal score {aggregate_scores[chosen_format]} across {len(analyzed)} references "
            f"(matching refs: {top_refs or ['topic_signals']})."
        )

    avg_wps = round(sum(wps_samples) / len(wps_samples), 2) if wps_samples else 2.65
    # Keep Spanish narration crisp and natural (~2.5-2.9 words/sec)
    target_wps = min(max(avg_wps, 2.4), 2.95)
    beats = FORMAT_CATALOG[chosen_format]["beats"]

    return {
        "schema": "irovion.video_template.v1",
        "inspired_by": "OpenMontage scene-JSON storyboard pattern",
        "format": chosen_format,
        "format_label": FORMAT_CATALOG[chosen_format]["label"],
        "format_justification": reason,
        "aggregate_format_scores": aggregate_scores,
        "hook_window_sec": 2.0,
        "target_duration_sec": round(sum(b["target_sec"] for b in beats), 1),
        "cut_rhythm": {
            "target_words_per_sec": target_wps,
            "visual_change_every_sec": 3.5,
            "beat_count": len(beats),
        },
        "brand": {
            "name": "Flujo Silencioso v3",
            "palette": {
                "bg_dark": "#0D261F",
                "surface_dark": "#14352B",
                "card_dark": "#1E4438",
                "ivory": "#F7F5EE",
                "lime_on_dark_only": "#B8E62E",
                "emerald_on_ivory": "#145A45",
            },
            "fonts": {
                "display": "Plus Jakarta Sans",
                "mono": "IBM Plex Mono",
            },
            "loudness_lufs": -16.0,
        },
        "beats": beats,
        "references_analyzed": analyzed,
    }


def save_template(template: dict[str, Any], out_path: Path) -> Path:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(template, ensure_ascii=False, indent=2), encoding="utf-8")
    return out_path
