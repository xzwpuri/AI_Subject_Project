"""Images for the UI: analysis overlay and 2D block grid (spec 5.3). Returns RGB arrays."""
from typing import List, Optional

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from blueprint.coordinate_converter import door_position
from blueprint.models import BuildSettings, DimensionMatch, OcrResult, WallAnalysis

FLOOR = (222, 184, 135)
WALL = (128, 128, 128)
DOOR = (180, 60, 40)
GRID = (60, 60, 60)


def _font(size: int):
    for name in ("AppleSDGothicNeo.ttc", "NanumGothic.ttf", "DejaVuSans.ttf", "Arial.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def analysis_overlay(image_bgr: np.ndarray, walls: WallAnalysis, ocr: List[OcrResult],
                     match: Optional[DimensionMatch]) -> np.ndarray:
    vis = image_bgr.copy()
    for s in walls.segments:
        cv2.line(vis, (int(s.x1), int(s.y1)), (int(s.x2), int(s.y2)), (230, 200, 0), 1)
    b = walls.outer_bounds
    if b:
        cv2.rectangle(vis, (int(b.left), int(b.top)), (int(b.right), int(b.bottom)), (0, 170, 0), 3)
    for i, d in enumerate(walls.door_candidates):
        cv2.circle(vis, (int(d.center[0]), int(d.center[1])), 16, (0, 0, 230), 3)
        cv2.putText(vis, f"D{i + 1}", (int(d.center[0]) + 18, int(d.center[1]) - 10),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 230), 2)
    chosen = {}
    if match:
        if match.width:
            chosen[id(match.width.ocr)] = "W"
        if match.depth:
            chosen[id(match.depth.ocr)] = "D"
    for o in ocr:
        x1, y1, x2, y2 = o.bbox
        tag = chosen.get(id(o))
        color = (200, 0, 0) if tag else (160, 160, 160)
        cv2.rectangle(vis, (x1, y1), (x2, y2), color, 2)
        label = f"{tag}={o.value}" if tag else str(o.value)
        cv2.putText(vis, f"{label} ({o.confidence:.2f})", (x1, max(16, y1 - 8)),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2)
    return cv2.cvtColor(vis, cv2.COLOR_BGR2RGB)


def plan_grid(s: BuildSettings, cell: int = 28) -> np.ndarray:
    """Top-down block grid: floor, walls, door, and size labels."""
    margin = 44
    W, D = s.width * cell, s.depth * cell
    img = Image.new("RGB", (W + margin * 2, D + margin * 2), (250, 250, 250))
    dr = ImageDraw.Draw(img)
    door = door_position(s)
    for x in range(s.width):
        for z in range(s.depth):
            edge = x in (0, s.width - 1) or z in (0, s.depth - 1)
            color = DOOR if (x, z) == door else WALL if edge else FLOOR
            x0, z0 = margin + x * cell, margin + z * cell
            dr.rectangle([x0, z0, x0 + cell - 1, z0 + cell - 1], fill=color, outline=GRID)
    f = _font(16)
    dr.text((margin + W / 2, margin / 2), f"X = {s.width}", fill=(0, 0, 0), font=f, anchor="mm")
    dr.text((margin / 2, margin + D / 2), f"Z={s.depth}", fill=(0, 0, 0), font=f, anchor="mm")
    dr.text((margin, D + margin + 8), "N ↑  (0,0) = 좌상단", fill=(90, 90, 90), font=_font(13))
    return np.array(img)
