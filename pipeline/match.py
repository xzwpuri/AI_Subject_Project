"""Link OCR numbers to walls, convert pixel layout to block FloorPlan."""
from typing import Dict, List

from contracts import FloorPlan, OcrItem

DEFAULT_HEIGHT = 4
MIN_SIZE, MAX_SIZE = 3, 64
FACING = {"top": "north", "bottom": "south", "left": "west", "right": "east"}


def assign_numbers(rect: Dict, items: List[OcrItem]) -> Dict[str, OcrItem]:
    """Nearest wall side for each number. top/bottom = width, left/right = depth."""
    picked: Dict[str, OcrItem] = {}
    for it in items:
        x1, y1, x2, y2 = it["bbox"]
        cx, cy = (x1 + x2) / 2, (y1 + y2) / 2
        inside_x = rect["left"] <= cx <= rect["right"]
        inside_y = rect["top"] <= cy <= rect["bottom"]
        dist = {
            "top": abs(cy - rect["top"]) if inside_x else 1e9,
            "bottom": abs(cy - rect["bottom"]) if inside_x else 1e9,
            "left": abs(cx - rect["left"]) if inside_y else 1e9,
            "right": abs(cx - rect["right"]) if inside_y else 1e9,
        }
        side = min(dist, key=dist.get)
        if dist[side] >= 1e9:
            continue
        axis = "width" if side in ("top", "bottom") else "depth"
        # if several numbers claim one axis, keep the most confident
        if axis not in picked or it["conf"] > picked[axis]["conf"]:
            picked[axis] = {**it, "side": side}
    return picked


def to_floorplan(rect: Dict, doors_px: List[Dict], items: List[OcrItem],
                 height: int = DEFAULT_HEIGHT) -> Dict:
    picked = assign_numbers(rect, items)
    px_w = rect["right"] - rect["left"]
    px_d = rect["bottom"] - rect["top"]

    width = picked["width"]["value"] if "width" in picked else None
    depth = picked["depth"]["value"] if "depth" in picked else None
    # fallback: one number missing -> keep drawn aspect ratio
    if width is None and depth is None:
        raise ValueError("치수 숫자를 읽지 못했습니다. 벽 옆에 길이를 숫자로 적어주세요.")
    if width is None:
        width = max(MIN_SIZE, round(depth * px_w / px_d))
    if depth is None:
        depth = max(MIN_SIZE, round(width * px_d / px_w))
    width = min(max(width, MIN_SIZE), MAX_SIZE)
    depth = min(max(depth, MIN_SIZE), MAX_SIZE)

    doors = []
    for d in doors_px:
        side = d["side"]
        n = width if side in ("top", "bottom") else depth
        # keep doors off the corners
        k = min(max(round(d["pos_ratio"] * (n - 1)), 1), n - 2)
        if side == "top":
            x, z = k, 0
        elif side == "bottom":
            x, z = k, depth - 1
        elif side == "left":
            x, z = 0, k
        else:
            x, z = width - 1, k
        doors.append({"x": x, "z": z, "facing": FACING[side]})

    plan: FloorPlan = {
        "width": width, "depth": depth, "height": height, "doors": doors,
        "walls": [
            {"x1": 0, "z1": 0, "x2": width - 1, "z2": 0},
            {"x1": 0, "z1": depth - 1, "x2": width - 1, "z2": depth - 1},
            {"x1": 0, "z1": 0, "x2": 0, "z2": depth - 1},
            {"x1": width - 1, "z1": 0, "x2": width - 1, "z2": depth - 1},
        ],
    }
    return {"plan": plan, "assigned": picked}
