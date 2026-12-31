"""Notion approval queue updater (Plantilla -> Guion -> Render; never Aprobado/Publicado)."""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any
import requests

ALLOWED_STATES = {"Plantilla", "Guion", "Render"}
FORBIDDEN_STATES = {"Aprobado", "Publicado"}


def push_to_notion_queue(
    *,
    title: str,
    status: str,
    format_name: str,
    script_summary: str,
    render_path: str,
    sources_text: str,
    originality_score: float,
    payload_out: Path,
) -> dict[str, Any]:
    """Create a row in 'Cola de videos Irovion' if NOTION_TOKEN is set; else save payload."""
    if status in FORBIDDEN_STATES or status not in ALLOWED_STATES:
        raise ValueError(
            f"Automated status '{status}' is forbidden. Only {sorted(ALLOWED_STATES)} are allowed; "
            "Ignacio approves and publishes manually."
        )

    record = {
        "Titulo": title,
        "Estado": status,
        "Formato": format_name,
        "Guion": script_summary[:1900],
        "Ruta render": render_path,
        "Fuentes": sources_text[:1900],
        "Originalidad": round(originality_score, 4),
    }
    payload_out.parent.mkdir(parents=True, exist_ok=True)
    payload_out.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")

    token = os.getenv("NOTION_TOKEN")
    db_id = os.getenv("NOTION_VIDEO_QUEUE_DB_ID")
    if not token or not db_id:
        return {
            "synced": False,
            "reason": "NOTION_TOKEN or NOTION_VIDEO_QUEUE_DB_ID not set; saved payload for manual/MCP sync.",
            "payload_path": str(payload_out),
        }

    headers = {
        "Authorization": f"Bearer {token}",
        "Notion-Version": "2022-06-28",
        "Content-Type": "application/json",
    }
    body = {
        "parent": {"database_id": db_id},
        "properties": {
            "Título": {"title": [{"text": {"content": title}}]},
            "Estado": {"status": {"name": status}},
            "Formato": {"rich_text": [{"text": {"content": format_name}}]},
            "Guion": {"rich_text": [{"text": {"content": script_summary[:1900]}}]},
            "Ruta render": {"rich_text": [{"text": {"content": render_path}}]},
            "Fuentes": {"rich_text": [{"text": {"content": sources_text[:1900]}}]},
            "Originalidad": {"number": round(originality_score, 4)},
        },
    }
    resp = requests.post("https://api.notion.com/v1/pages", headers=headers, json=body, timeout=30)
    resp.raise_for_status()
    data = resp.json()
    return {"synced": True, "page_id": data.get("id"), "url": data.get("url"), "payload_path": str(payload_out)}
