#!/usr/bin/env python3
"""Download Esri World Imagery tiles and project Natural Earth (CC0) vectors.

Writes satellite JPEGs to public/maps/ (gitignored) and pixel-aligned paths to
src/data/satellite_maps.json. Attribution stays on screen: Satélite: Esri World Imagery.
"""
from __future__ import annotations

import json
import math
import urllib.request
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageEnhance

ROOT = Path(__file__).resolve().parents[1]
OUT_IMG_DIR = ROOT / "public" / "maps"
OUT_DATA = ROOT / "src" / "data" / "satellite_maps.json"
NE_DIR = ROOT / "cache" / "ne"
NE_BASE = "https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson"
NE_FILES = (
    "ne_50m_admin_0_countries.geojson",
    "ne_10m_rivers_lake_centerlines.geojson",
    "ne_10m_lakes.geojson",
)

OUT_IMG_DIR.mkdir(parents=True, exist_ok=True)
OUT_DATA.parent.mkdir(parents=True, exist_ok=True)
NE_DIR.mkdir(parents=True, exist_ok=True)


def download_natural_earth() -> None:
    for name in NE_FILES:
        dest = NE_DIR / name
        if dest.exists() and dest.stat().st_size > 1000:
            continue
        url = f"{NE_BASE}/{name}"
        req = urllib.request.Request(url, headers={"User-Agent": "IrovionDocuStudio/1.0"})
        with urllib.request.urlopen(req, timeout=60) as resp:
            dest.write_bytes(resp.read())
        print(f"NE_OK {name}")


def lonlat_to_tile_float(lon: float, lat: float, z: int) -> tuple[float, float]:
    n = 2.0**z
    x = (lon + 180.0) / 360.0 * n
    lat_rad = math.radians(lat)
    y = (1.0 - math.asinh(math.tan(lat_rad)) / math.pi) / 2.0 * n
    return x, y


def fetch_stitched_esri(lon_min: float, lat_min: float, lon_max: float, lat_max: float, z: int, out_path: Path) -> dict:
    x0f, y0f = lonlat_to_tile_float(lon_min, lat_max, z)
    x1f, y1f = lonlat_to_tile_float(lon_max, lat_min, z)
    tx0, tx1 = int(math.floor(x0f)), int(math.floor(x1f))
    ty0, ty1 = int(math.floor(y0f)), int(math.floor(y1f))
    w_tiles = tx1 - tx0 + 1
    h_tiles = ty1 - ty0 + 1
    canvas = Image.new("RGB", (w_tiles * 256, h_tiles * 256))
    for tx in range(tx0, tx1 + 1):
        for ty in range(ty0, ty1 + 1):
            url = f"https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{ty}/{tx}"
            req = urllib.request.Request(url, headers={"User-Agent": "IrovionDocuStudio/1.0"})
            with urllib.request.urlopen(req, timeout=15) as resp:
                tile = Image.open(BytesIO(resp.read())).convert("RGB")
            canvas.paste(tile, ((tx - tx0) * 256, (ty - ty0) * 256))
    canvas = ImageEnhance.Contrast(canvas).enhance(1.18)
    canvas = ImageEnhance.Brightness(canvas).enhance(0.84)
    canvas.save(out_path, quality=92)
    return {
        "z": z,
        "tx0": tx0,
        "ty0": ty0,
        "width": w_tiles * 256,
        "height": h_tiles * 256,
    }


def project_pt(lon: float, lat: float, meta: dict) -> tuple[float, float]:
    xf, yf = lonlat_to_tile_float(lon, lat, meta["z"])
    return round((xf - meta["tx0"]) * 256.0, 1), round((yf - meta["ty0"]) * 256.0, 1)


def ring_to_path(ring, meta: dict) -> str:
    pts = [project_pt(lon, lat, meta) for lon, lat in ring]
    if len(pts) < 2:
        return ""
    return "M " + " L ".join(f"{x} {y}" for x, y in pts) + " Z"


def line_to_path(coords, meta: dict) -> str:
    pts = [project_pt(lon, lat, meta) for lon, lat in coords]
    if len(pts) < 2:
        return ""
    return "M " + " L ".join(f"{x} {y}" for x, y in pts)


def main() -> None:
    download_natural_earth()
    ve_meta = fetch_stitched_esri(-74.2, 0.4, -59.2, 12.6, 7, OUT_IMG_DIR / "venezuela_sat.jpg")
    lm_meta = fetch_stitched_esri(-72.5, 8.9, -70.6, 11.1, 9, OUT_IMG_DIR / "maracaibo_sat.jpg")

    countries = json.loads((NE_DIR / "ne_50m_admin_0_countries.geojson").read_text(encoding="utf-8"))
    rivers = json.loads((NE_DIR / "ne_10m_rivers_lake_centerlines.geojson").read_text(encoding="utf-8"))
    lakes = json.loads((NE_DIR / "ne_10m_lakes.geojson").read_text(encoding="utf-8"))

    ve_border_paths = []
    for feat in countries["features"]:
        name = (feat.get("properties", {}).get("ADMIN") or feat.get("properties", {}).get("NAME") or "").lower()
        if "venezuela" in name:
            geom = feat["geometry"]
            polys = geom["coordinates"] if geom["type"] == "MultiPolygon" else [geom["coordinates"]]
            for poly in polys:
                path = ring_to_path(poly[0], ve_meta)
                if path:
                    ve_border_paths.append(path)

    orinoco_paths_ve = []
    tributary_paths_ve = []
    for feat in rivers["features"]:
        props = feat.get("properties", {})
        name = (props.get("name") or props.get("name_en") or "").lower()
        geom = feat["geometry"]
        lines = geom["coordinates"] if geom["type"] == "MultiLineString" else [geom["coordinates"]]
        if "orinoco" in name:
            for ln in lines:
                path = line_to_path(ln, ve_meta)
                if path:
                    orinoco_paths_ve.append(path)
        elif any(t in name for t in ["apure", "caron", "meta", "caura", "arauca"]):
            for ln in lines:
                if any(-74 <= c[0] <= -59 and 0 <= c[1] <= 12 for c in ln):
                    path = line_to_path(ln, ve_meta)
                    if path:
                        tributary_paths_ve.append(path)

    maracaibo_ring = None
    for feat in lakes["features"]:
        name = (feat.get("properties", {}).get("name") or "").lower()
        if "maracaibo" in name:
            geom = feat["geometry"]
            polys = geom["coordinates"] if geom["type"] == "MultiPolygon" else [geom["coordinates"]]
            maracaibo_ring = polys[0][0]
            break

    if not maracaibo_ring:
        for feat in countries["features"]:
            name = (feat.get("properties", {}).get("ADMIN") or "").lower()
            if "venezuela" in name:
                geom = feat["geometry"]
                polys = geom["coordinates"] if geom["type"] == "MultiPolygon" else [geom["coordinates"]]
                main_ring = max((p[0] for p in polys), key=len)
                best_run: list = []
                cur_run: list = []
                for lon, lat in main_ring:
                    if -72.35 <= lon <= -70.85 and 8.90 <= lat <= 10.68:
                        cur_run.append((lon, lat))
                    else:
                        if len(cur_run) > len(best_run):
                            best_run = cur_run
                        cur_run = []
                if len(cur_run) > len(best_run):
                    best_run = cur_run
                if len(best_run) >= 10:
                    maracaibo_ring = best_run

    maracaibo_path_ve = ring_to_path(maracaibo_ring, ve_meta) if maracaibo_ring else ""
    maracaibo_path_lm = ring_to_path(maracaibo_ring, lm_meta) if maracaibo_ring else ""
    lm_pts = [project_pt(lon, lat, lm_meta) for lon, lat in (maracaibo_ring or [])]
    lm_bbox = {
        "minX": min(p[0] for p in lm_pts) if lm_pts else 0,
        "maxX": max(p[0] for p in lm_pts) if lm_pts else lm_meta["width"],
        "minY": min(p[1] for p in lm_pts) if lm_pts else 0,
        "maxY": max(p[1] for p in lm_pts) if lm_pts else lm_meta["height"],
    }
    landmarks_ve = {
        "maracaibo_lake": project_pt(-71.56, 9.82, ve_meta),
        "orinoco_source": project_pt(-63.36, 2.32, ve_meta),
        "ciudad_bolivar": project_pt(-63.55, 8.13, ve_meta),
        "orinoco_delta": project_pt(-61.50, 9.05, ve_meta),
        "caracas": project_pt(-66.90, 10.48, ve_meta),
        "catatumbo": project_pt(-71.70, 9.35, ve_meta),
    }
    out = {
        "attribution": "Satélite: Esri World Imagery · Vector: Natural Earth (CC0)",
        "venezuela": {
            **ve_meta,
            "borderPaths": ve_border_paths,
            "orinocoPaths": orinoco_paths_ve,
            "tributaryPaths": tributary_paths_ve,
            "maracaiboPath": maracaibo_path_ve,
            "landmarks": landmarks_ve,
        },
        "maracaibo": {
            **lm_meta,
            "lakePath": maracaibo_path_lm,
            "lakeBbox": lm_bbox,
            "center": project_pt(-71.56, 9.82, lm_meta),
            "cityPin": project_pt(-71.64, 10.65, lm_meta),
            "catatumboPin": project_pt(-71.72, 9.35, lm_meta),
        },
    }
    OUT_DATA.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    print(
        f"MAPS_OK ve={ve_meta['width']}x{ve_meta['height']} lm={lm_meta['width']}x{lm_meta['height']} "
        f"orinoco_segs={len(orinoco_paths_ve)} lm_pts={len(lm_pts)}"
    )


if __name__ == "__main__":
    main()
