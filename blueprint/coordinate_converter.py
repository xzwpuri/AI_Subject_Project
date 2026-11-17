"""Dimension-to-wall matching and block coordinate calculation (spec 4.5, 4.6).

Axes: X = width (W->E), Y = height, Z = depth (N->S). Origin (0,0,0) = north-west floor corner.
Floor at Y=0, walls Y=1..height, door Y=1..2.
"""
from typing import Dict, Iterator, List, Optional, Tuple

from blueprint import config
from blueprint.models import (BuildSettings, DimensionCandidate, DimensionMatch, DoorCandidate,
                              OcrResult, OuterBounds, WallName)

Block = Tuple[Tuple[int, int, int], str]

# preferred side per axis first, opposite side as fallback (spec: top = width, left = depth)
_SIDE_PRIORITY = {"top": 1.0, "left": 1.0, "bottom": 0.6, "right": 0.6}
_REACH = 0.15        # numbers may sit this fraction beyond the wall's ends
_RATIO_WARN = 1.8    # OCR ratio vs drawn ratio differs more than this -> warn

# door: which way the player faces when walking in from outside
DOOR_FACING = {"north": "south", "south": "north", "west": "east", "east": "west"}


def classify_side(ocr: OcrResult, b: OuterBounds) -> Optional[Tuple[str, float]]:
    """Return (side, normalized distance to that wall) for numbers outside the rectangle."""
    cx, cy = ocr.center
    ex, ez = b.width_px * _REACH, b.depth_px * _REACH
    within_x = b.left - ex <= cx <= b.right + ex
    within_z = b.top - ez <= cy <= b.bottom + ez
    options = []
    if within_x and cy < b.top:
        options.append(("top", (b.top - cy) / b.depth_px))
    if within_x and cy > b.bottom:
        options.append(("bottom", (cy - b.bottom) / b.depth_px))
    if within_z and cx < b.left:
        options.append(("left", (b.left - cx) / b.width_px))
    if within_z and cx > b.right:
        options.append(("right", (cx - b.right) / b.width_px))
    return min(options, key=lambda o: o[1]) if options else None


def match_dimensions(ocr_results: List[OcrResult], bounds: OuterBounds) -> DimensionMatch:
    width_c: List[DimensionCandidate] = []
    depth_c: List[DimensionCandidate] = []
    for o in ocr_results:
        hit = classify_side(o, bounds)
        if hit is None:
            continue  # inside the building or far away
        side, dist = hit
        cx, cy = o.center
        if side in ("top", "bottom"):
            off_centre = abs(cx - (bounds.left + bounds.right) / 2) / bounds.width_px
        else:
            off_centre = abs(cy - (bounds.top + bounds.bottom) / 2) / bounds.depth_px
        score = _SIDE_PRIORITY[side] * o.confidence - 0.3 * dist - 0.3 * off_centre
        cand = DimensionCandidate(o, side, score)
        (width_c if side in ("top", "bottom") else depth_c).append(cand)
    width_c.sort(key=lambda c: -c.score)
    depth_c.sort(key=lambda c: -c.score)

    warnings = []
    for label, cands, lo_hi in (("가로", width_c, config.WIDTH_RANGE), ("세로", depth_c, config.DEPTH_RANGE)):
        if not cands:
            warnings.append(f"{label} 치수 숫자를 찾지 못했습니다. 직접 입력해주세요.")
            continue
        if len({c.ocr.value for c in cands}) > 1:
            vals = ", ".join(str(c.ocr.value) for c in cands)
            warnings.append(f"{label} 치수 후보가 여러 개입니다 ({vals}). {cands[0].ocr.value}을(를) 선택했으니 확인해주세요.")
        top = cands[0].ocr
        if top.needs_check:
            warnings.append(f"{label} 치수 '{top.text}'의 신뢰도가 낮습니다 ({top.confidence:.2f}). 확인이 필요합니다.")
        if not lo_hi[0] <= top.value <= lo_hi[1]:
            warnings.append(f"{label} 치수 {top.value}이(가) 지원 범위 {lo_hi[0]}~{lo_hi[1]}를 벗어납니다.")

    width = width_c[0] if width_c else None
    depth = depth_c[0] if depth_c else None
    if width and depth:
        drawn = bounds.width_px / bounds.depth_px
        written = width.ocr.value / depth.ocr.value
        if max(drawn, written) / min(drawn, written) > _RATIO_WARN:
            warnings.append(
                f"도면 비율({drawn:.2f})과 치수 비율({written:.2f})이 크게 다릅니다. 숫자를 확인해주세요."
            )
    return DimensionMatch(width, depth, width_c, depth_c, warnings)


def estimate_missing(width: Optional[int], depth: Optional[int], bounds: OuterBounds) -> Tuple[Optional[int], Optional[int]]:
    """If one dimension is missing, guess it from the drawn aspect ratio (user must confirm)."""
    if width and not depth:
        depth = round(width * bounds.depth_px / bounds.width_px)
    elif depth and not width:
        width = round(depth * bounds.width_px / bounds.depth_px)
    return width, depth


def door_to_offset(door: DoorCandidate, width: int, depth: int) -> int:
    """Gap centre ratio -> block index along the wall, kept off the corners."""
    n = width if door.wall in ("north", "south") else depth
    return min(max(int(door.ratio * n), 1), n - 2)


def door_position(s: BuildSettings) -> Tuple[int, int]:
    """(x, z) of the door column."""
    k = s.door_offset
    return {
        "north": (k, 0),
        "south": (k, s.depth - 1),
        "west": (0, k),
        "east": (s.width - 1, k),
    }[s.door_wall]


def default_door(width: int) -> Tuple[WallName, int]:
    return "south", width // 2


def iter_blocks(s: BuildSettings) -> Iterator[Block]:
    """Every block of the building, including interior air (so //paste clears the inside)."""
    m = s.materials
    dx, dz = door_position(s)
    facing = DOOR_FACING[s.door_wall]
    for x in range(s.width):
        for z in range(s.depth):
            yield (x, 0, z), m["floor"]
            edge = x in (0, s.width - 1) or z in (0, s.depth - 1)
            for y in range(1, s.height + 1):
                if (x, z) == (dx, dz) and y <= config.DOOR_HEIGHT:
                    half = "lower" if y == 1 else "upper"
                    yield (x, y, z), f"{m['door']}[facing={facing},half={half},hinge=left,open=false,powered=false]"
                elif edge:
                    yield (x, y, z), m["wall"]
                else:
                    yield (x, y, z), m["interior"]


def block_summary(s: BuildSettings) -> Dict[str, int]:
    counts: Dict[str, int] = {}
    for _, block in iter_blocks(s):
        name = block.split("[")[0]
        counts[name] = counts.get(name, 0) + 1
    return counts
