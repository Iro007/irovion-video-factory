#!/usr/bin/env python3
"""Extract public-domain Natural Earth geometry for Venezuela, Orinoco, tributaries,
and Lake Maracaibo into a reusable lightweight SVG + JSON asset."""
from __future__ import annotations

import json
import math
from pathlib import Path

ROOT = Path("/workspace/irovion-video-factory")
NE = ROOT / "cache" / "ne"
OUT_DIR = ROOT / "assets" / "maps"
OUT_DIR.mkdir(parents=True, exist_ok=True)

countries = json.loads((NE / "ne_50m_admin_0_countries.geojson").read_text(encoding="utf-8"))
rivers = json.loads((NE / "ne_10m_rivers_lake_centerlines.geojson").read_text(encoding="utf-8"))
lakes = json.loads((NE / "ne_10m_lakes.geojson").read_text(encoding="utf-8"))

# 1. Venezuela polygon(s)
ve_feat = next(
    f for f in countries["features"]
    if (f["properties"].get("ISO_A2") == "VE" or f["properties"].get("ADMIN") == "Venezuela")
)
geom = ve_feat["geometry"]
ve_rings = []
if geom["type"] == "Polygon":
    ve_rings.append(geom["coordinates"][0])
elif geom["type"] == "MultiPolygon":
    for poly in geom["coordinates"]:
        ring = poly[0]
        if len(ring) >= 8:  # keep mainland + major islands (Margarita, etc.)
            ve_rings.append(ring)

# Bounding box of Venezuela mainland
mainland = max(ve_rings, key=len)
lons = [p[0] for r in ve_rings for p in r]
lats = [p[1] for r in ve_rings for p in r]
min_lon, max_lon = min(lons), max(lons)
min_lat, max_lat = min(lats), max(lats)
mid_lat_rad = math.radians((min_lat + max_lat) / 2.0)
cos_lat = math.cos(mid_lat_rad)

W, H = 900.0, 760.0
PAD = 42.0
span_x = (max_lon - min_lon) * cos_lat
span_y = max_lat - min_lat
scale = min((W - 2 * PAD) / span_x, (H - 2 * PAD) / span_y)
off_x = (W - span_x * scale) / 2.0
off_y = (H - span_y * scale) / 2.0


def proj(lon: float, lat: float) -> tuple[float, float]:
    x = off_x + (lon - min_lon) * cos_lat * scale
    y = off_y + (max_lat - lat) * scale
    return round(x, 1), round(y, 1)


def ring_to_path(ring: list[list[float]], close: bool = True) -> str:
    pts = [proj(p[0], p[1]) for p in ring]
    d = f"M {pts[0][0]} {pts[0][1]} " + " ".join(f"L {x} {y}" for x, y in pts[1:])
    return d + (" Z" if close else "")


def line_to_path(line: list[list[float]]) -> str:
    return ring_to_path(line, close=False)


# 2. Orinoco & Venezuelan tributaries from ne_10m_rivers_lake_centerlines
orinoco_lines = []
tributary_lines = []
ve_trib_names = {"Apure", "Caroní", "Caroni", "Meta", "Arauca", "Caura", "Guaviare", "Ventuari", "Casiquiare", "Cuyuní", "Cuyuni", "Inírida", "Vichada"}

for f in rivers["features"]:
    name = str(f["properties"].get("name") or f["properties"].get("name_en") or "")
    g = f["geometry"]
    lines = [g["coordinates"]] if g["type"] == "LineString" else (g["coordinates"] if g["type"] == "MultiLineString" else [])
    # Keep lines whose points fall mostly in Venezuela bbox
    for ln in lines:
        in_ve = [p for p in ln if (min_lon - 1.0 <= p[0] <= max_lon + 0.5 and min_lat - 0.5 <= p[1] <= max_lat + 0.5)]
        if len(in_ve) < 2:
            continue
        if "orinoco" in name.lower():
            # Ensure west-to-east ordering (or source -> delta: start lon < end lon or lower lat -> delta east)
            # Orinoco flows from Amazonas (~-63.5, 2.3) west to Puerto Ayacucho (~-67.6, 5.6) then east to Delta (~-60.6, 8.9).
            # Video Studio asked: "dibujado de oeste a este" -> orient so start is westernmost / source toward eastern delta (-60.6)
            if in_ve[0][0] > in_ve[-1][0]:
                in_ve = list(reversed(in_ve))
            orinoco_lines.append({"name": name, "coords": in_ve})
        elif any(t.lower() in name.lower() for t in ve_trib_names) or (
            all(min_lon <= p[0] <= max_lon and min_lat <= p[1] <= max_lat for p in ln[:2])
        ):
            tributary_lines.append({"name": name, "coords": in_ve})

# Join Orinoco segments if split, keeping longest / continuous main stem west -> east
orinoco_paths = [line_to_path(item["coords"]) for item in orinoco_lines]
trib_paths = [line_to_path(item["coords"]) for item in tributary_lines]

# 3. Lake Maracaibo polygon: check ne_10m_lakes first; if not present (since it connects to sea),
# extract the REAL Lake Maracaibo coastline contour directly from Venezuela's mainland polygon!
maracaibo_ring = None
maracaibo_source = ""
for f in lakes["features"]:
    name = str(f["properties"].get("name") or f["properties"].get("name_en") or "")
    if "maracaibo" in name.lower():
        g = f["geometry"]
        maracaibo_ring = g["coordinates"][0] if g["type"] == "Polygon" else g["coordinates"][0][0]
        maracaibo_source = "Natural Earth 10m Lakes"
        break

if maracaibo_ring is None:
    # Extract the contiguous coastal arc of Venezuela mainland inside the Maracaibo basin
    # (lon between -72.25 and -70.85, lat between 8.90 and 10.68)
    n = len(mainland)
    in_basin = [(-72.30 <= p[0] <= -70.80 and 8.85 <= p[1] <= 10.68) for p in mainland]
    # Find longest contiguous run of True (handling wrap-around)
    best_run = []
    cur_run = []
    for idx in range(2 * n):
        p = mainland[idx % n]
        if in_basin[idx % n]:
            cur_run.append(p)
            if len(cur_run) > len(best_run) and len(cur_run) <= n:
                best_run = list(cur_run)
        else:
            cur_run = []
    maracaibo_ring = best_run
    maracaibo_source = "Natural Earth 50m Admin-0 Coastline (Maracaibo Basin)"

maracaibo_pts = [proj(p[0], p[1]) for p in maracaibo_ring]
m_xs = [p[0] for p in maracaibo_pts]
m_ys = [p[1] for p in maracaibo_pts]
m_bbox = {
    "x": round(min(m_xs), 1),
    "y": round(min(m_ys), 1),
    "w": round(max(m_xs) - min(m_xs), 1),
    "h": round(max(m_ys) - min(m_ys), 1),
    "cx": round((min(m_xs) + max(m_xs)) / 2.0, 1),
    "cy": round((min(m_ys) + max(m_ys)) / 2.0, 1),
}

# Orinoco center for camera zoom target
ori_pts = [proj(p[0], p[1]) for item in orinoco_lines for p in item["coords"]]
o_xs = [p[0] for p in ori_pts]
o_ys = [p[1] for p in ori_pts]
o_bbox = {
    "cx": round((min(o_xs) + max(o_xs)) / 2.0, 1),
    "cy": round((min(o_ys) + max(o_ys)) / 2.0, 1),
}

data = {
    "source": "Natural Earth (Public Domain) — ne_50m_admin_0_countries, ne_10m_rivers_lake_centerlines, ne_10m_lakes",
    "maracaibo_source": maracaibo_source,
    "viewBox": f"0 0 {int(W)} {int(H)}",
    "width": int(W),
    "height": int(H),
    "venezuela_paths": [ring_to_path(r, close=True) for r in ve_rings],
    "orinoco_paths": orinoco_paths,
    "tributary_paths": trib_paths,
    "maracaibo_path": ring_to_path(maracaibo_ring, close=True),
    "maracaibo_bbox": m_bbox,
    "orinoco_bbox": o_bbox,
    "counts": {
        "ve_rings": len(ve_rings),
        "orinoco_segments": len(orinoco_paths),
        "tributaries": len(trib_paths),
        "maracaibo_vertices": len(maracaibo_ring),
    },
}

(OUT_DIR / "venezuela_orinoco_maracaibo.json").write_text(
    json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8"
)

# Also write a standalone preview SVG (reusable asset)
svg = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="{data['viewBox']}" width="{int(W)}" height="{int(H)}">
  <defs>
    <filter id="orinoco-glow" x="-20%" y="-20%" width="140%" height="140%">
      <feGaussianBlur stdDeviation="6" result="blur"/>
      <feComponentTransfer in="blur" result="soft">
        <feFuncA type="linear" slope="0.35"/>
      </feComponentTransfer>
      <feMerge>
        <feMergeNode in="soft"/>
        <feMergeNode in="SourceGraphic"/>
      </feMerge>
    </filter>
  </defs>
  <rect width="{int(W)}" height="{int(H)}" fill="#0D261F"/>
  <g id="venezuela">
    {"".join(f'<path d="{d}" fill="#14352B" stroke="#1E4438" stroke-width="1.5"/>' for d in data["venezuela_paths"])}
  </g>
  <g id="tributaries" opacity="0.4">
    {"".join(f'<path d="{d}" fill="none" stroke="#9BB3A8" stroke-width="1.5" stroke-linecap="round"/>' for d in data["tributary_paths"])}
  </g>
  <g id="orinoco" filter="url(#orinoco-glow)">
    {"".join(f'<path d="{d}" fill="none" stroke="#B8E62E" stroke-width="3.5" stroke-linecap="round" stroke-linejoin="round"/>' for d in data["orinoco_paths"])}
  </g>
  <g id="maracaibo">
    <path d="{data['maracaibo_path']}" fill="none" stroke="#F7F5EE" stroke-width="2.5"/>
  </g>
</svg>
"""
(OUT_DIR / "venezuela_orinoco_maracaibo.svg").write_text(svg, encoding="utf-8")
print(json.dumps(data["counts"], indent=2))
print("maracaibo_source:", maracaibo_source)
print("maracaibo_bbox:", m_bbox)
print("orinoco_bbox:", o_bbox)
