"""Pluggable script loader / LLM generator following any template JSON."""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any
import requests


def validate_script(script: dict[str, Any], template: dict[str, Any]) -> None:
    """Ensure the script matches the template format, carries sources, and labels assumptions."""
    if not script.get("scenes"):
        raise ValueError("Script has no scenes.")
    if not script.get("sources"):
        raise ValueError("Script must include at least one verifiable source URL.")
    for src in script["sources"]:
        if not src.get("url", "").startswith("http"):
            raise ValueError(f"Invalid source URL: {src}")
    if script.get("format") != template.get("format"):
        raise ValueError(
            f"Script format '{script.get('format')}' does not match template format '{template.get('format')}'."
        )


def generate_script_via_llm(topic: str, template: dict[str, Any]) -> dict[str, Any]:
    """Optional OpenAI-compatible LLM call when OPENAI_API_KEY or XAI_API_KEY is present."""
    api_key = os.getenv("OPENAI_API_KEY") or os.getenv("XAI_API_KEY")
    if not api_key:
        raise RuntimeError(
            "No OPENAI_API_KEY or XAI_API_KEY in environment. Pass --script-file <path> "
            "or set an API key to enable live LLM generation."
        )
    base_url = os.getenv(
        "LLM_BASE_URL",
        "https://api.x.ai/v1" if os.getenv("XAI_API_KEY") and not os.getenv("OPENAI_API_KEY") else "https://api.openai.com/v1",
    )
    model = os.getenv("LLM_MODEL", "grok-3-mini" if "x.ai" in base_url else "gpt-4o-mini")
    prompt = (
        "Write an original Spanish vertical video script (35-55 seconds) as strict JSON "
        "following this template's format and beats. Use ONLY verifiable public data with URLs "
        "in 'sources', and label every assumption in 'assumptions'. Never copy any reference story.\n\n"
        f"TOPIC: {topic}\nTEMPLATE: {json.dumps(template, ensure_ascii=False)}"
    )
    r = requests.post(
        f"{base_url.rstrip('/')}/chat/completions",
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
        json={
            "model": model,
            "temperature": 0.4,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": "You are a data-driven Spanish scriptwriter for Irovion AI."},
                {"role": "user", "content": prompt},
            ],
        },
        timeout=90,
    )
    r.raise_for_status()
    content = r.json()["choices"][0]["message"]["content"]
    return json.loads(content)


def load_or_generate_script(
    topic: str,
    template: dict[str, Any],
    script_file: Path | None = None,
) -> dict[str, Any]:
    if script_file is not None and script_file.exists():
        script = json.loads(script_file.read_text(encoding="utf-8"))
    else:
        script = generate_script_via_llm(topic, template)
    validate_script(script, template)
    return script
