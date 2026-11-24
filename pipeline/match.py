"""Link OCR numbers to walls, convert pixel layout to block FloorPlan."""
from typing import Dict, List

from builder.geometry import SIZE_RANGE, rectangle_walls
from contracts import FloorPlan, OcrItem

DEFAULT_HEIGHT = 4
MIN_SIZE, MAX_SIZE = SIZE_RANGE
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
                 height: int = DEFAULT_HEIGHT, *, review: bool = False) -> Dict:
    picked = assign_numbers(rect, items)
    px_w = rect["right"] - rect["left"]
    px_d = rect["bottom"] - rect["top"]

    width = picked["width"]["value"] if "width" in picked else None
    depth = picked["depth"]["value"] if "depth" in picked else None
    warnings = []
    if width is None and depth is None:
        message = "치수 숫자를 읽지 못했습니다. 벽 옆에 길이를 숫자로 적어주세요."
        if not review:
            raise ValueError(message)
        width, depth = 12, 8
        warnings.append("가로·세로 치수를 읽지 못했습니다. 임시값을 도면의 치수로 수정해주세요.")
    elif width is None:
        width = round(depth * px_w / px_d)
        warnings.append("가로 치수를 읽지 못해 도면 비율로 추정했습니다. 치수를 확인해주세요.")
    elif depth is None:
        depth = round(width * px_d / px_w)
        warnings.append("세로 치수를 읽지 못해 도면 비율로 추정했습니다. 치수를 확인해주세요.")
    for label, value in (("가로", width), ("세로", depth)):
        if not MIN_SIZE <= value <= MAX_SIZE:
            warnings.append(f"{label} 치수 {value}는 {MIN_SIZE}~{MAX_SIZE} 범위를 벗어납니다. 표시된 값을 확인해주세요.")
    width = min(max(width, MIN_SIZE), MAX_SIZE)
    depth = min(max(depth, MIN_SIZE), MAX_SIZE)

    doors = []
    occupied = set()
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
        if (x, z) in occupied:
            warnings.append("여러 문 후보가 같은 블록에 놓입니다. 문 위치를 확인해주세요.")
            continue
        occupied.add((x, z))
        doors.append({"x": x, "z": z, "facing": FACING[side]})

    plan: FloorPlan = {
        "width": width, "depth": depth, "height": height, "doors": doors,
        "walls": rectangle_walls(width, depth),
    }
    return {"plan": plan, "assigned": picked, "warnings": warnings}
