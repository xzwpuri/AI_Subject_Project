"""Outer wall + door detection with OpenCV (spec 4.4).

1. Canny + HoughLinesP -> raw segments
2. keep near-horizontal / near-vertical, group by position, join collinear pieces
3. drop lines much thinner than the walls (dimension lines)
4. try every (top, bottom, left, right) combination of strong lines; score by area,
   ink coverage along its four sides and stroke thickness -> best rectangle
5. walk along each side; long runs without ink = door candidates
"""
from dataclasses import dataclass
from itertools import combinations
from typing import Iterable, List, Optional, Tuple

import cv2
import numpy as np

from blueprint import config
from blueprint.models import BBox, DoorCandidate, OuterBounds, Segment, WallAnalysis
from blueprint.preprocess import mask_regions

MAX_LINES_PER_AXIS = 14


@dataclass
class _Line:
    """Merged wall line: fixed coordinate + covered intervals along the other axis."""
    orient: str
    pos: float
    spans: List[Tuple[float, float]]

    @property
    def length(self) -> float:
        return sum(b - a for a, b in self.spans)


def detect_segments(binary: np.ndarray) -> List[Segment]:
    h, w = binary.shape
    edges = cv2.Canny(binary, 50, 150)
    lines = cv2.HoughLinesP(edges, 1, np.pi / 180, threshold=40,
                            minLineLength=int(min(h, w) * 0.04), maxLineGap=8)
    out: List[Segment] = []
    if lines is None:
        return out
    tol = config.ANGLE_TOL_DEG
    for x1, y1, x2, y2 in lines[:, 0].astype(float):
        ang = abs(np.degrees(np.arctan2(y2 - y1, x2 - x1))) % 180
        if ang < tol or ang > 180 - tol:
            y = (y1 + y2) / 2
            out.append(Segment("H", min(x1, x2), y, max(x1, x2), y))
        elif abs(ang - 90) < tol:
            x = (x1 + x2) / 2
            out.append(Segment("V", x, min(y1, y2), x, max(y1, y2)))
    return out


def _merge_spans(spans: List[Tuple[float, float]], gap: float) -> List[Tuple[float, float]]:
    spans = sorted(spans)
    merged = [list(spans[0])]
    for a, b in spans[1:]:
        if a - merged[-1][1] <= gap:
            merged[-1][1] = max(merged[-1][1], b)
        else:
            merged.append([a, b])
    return [tuple(s) for s in merged]


def merge_segments(segments: List[Segment], size: int) -> List[_Line]:
    """Group segments of one orientation whose fixed coordinates are close."""
    tol = max(6.0, size * config.GROUP_TOL_RATIO)
    gap = max(4.0, size * config.MERGE_GAP_RATIO)
    lines: List[_Line] = []
    for orient in ("H", "V"):
        items = []
        for s in segments:
            if s.orient != orient:
                continue
            pos, a, b = (s.y1, s.x1, s.x2) if orient == "H" else (s.x1, s.y1, s.y2)
            items.append((pos, a, b))
        items.sort()
        groups: List[list] = []
        for it in items:
            if groups and it[0] - groups[-1][-1][0] <= tol:
                groups[-1].append(it)
            else:
                groups.append([it])
        for g in groups:
            weights = np.array([b - a for _, a, b in g]) + 1e-6
            pos = float(np.average([p for p, _, _ in g], weights=weights))
            lines.append(_Line(orient, pos, _merge_spans([(a, b) for _, a, b in g], gap)))
    return lines


def _ink_profile(binary: np.ndarray, line: _Line, band: int) -> np.ndarray:
    """1-D bool array: is there ink near this line at each pixel along it?"""
    c = int(round(line.pos))
    if line.orient == "H":
        return binary[max(0, c - band):c + band + 1, :].any(axis=0)
    return binary[:, max(0, c - band):c + band + 1].any(axis=1)


def _coverage(prefix: np.ndarray, a: float, b: float) -> float:
    a, b = int(round(a)), int(round(b))
    if b <= a:
        return 0.0
    return float(prefix[b] - prefix[a]) / (b - a)


def stroke_width(binary: np.ndarray, line: _Line, band: int, samples: int = 40) -> float:
    """Median ink thickness across the line (walls are drawn thicker than dimension lines)."""
    c = int(round(line.pos))
    pts = np.concatenate([np.linspace(a, b, max(2, samples * int(b - a) // max(1, int(line.length))))
                          for a, b in line.spans]).astype(int)
    lo = max(0, c - 2 * band)
    widths = []
    for p in pts:
        cut = binary[lo:c + 2 * band + 1, p] if line.orient == "H" else binary[p, lo:c + 2 * band + 1]
        widths.append(np.count_nonzero(cut))
    return float(np.median(widths)) if widths else 0.0


def _strong(lines: List[_Line], limit: float) -> List[_Line]:
    return sorted((l for l in lines if l.length >= limit), key=lambda l: -l.length)[:MAX_LINES_PER_AXIS]


def find_outer_bounds(binary: np.ndarray, lines: List[_Line], band: int) -> Optional[OuterBounds]:
    h, w = binary.shape
    hs = _strong([l for l in lines if l.orient == "H"], w * config.MIN_WALL_RATIO)
    vs = _strong([l for l in lines if l.orient == "V"], h * config.MIN_WALL_RATIO)
    if len(hs) < 2 or len(vs) < 2:
        return None
    # drop lines much thinner than the walls (dimension lines, guide lines)
    thick = {id(l): stroke_width(binary, l, band) for l in hs + vs}
    wall_w = sorted(thick.values())[-4] if len(thick) >= 4 else max(thick.values())
    hs = [l for l in hs if thick[id(l)] >= wall_w * config.MIN_THICKNESS_RATIO]
    vs = [l for l in vs if thick[id(l)] >= wall_w * config.MIN_THICKNESS_RATIO]
    if len(hs) < 2 or len(vs) < 2:
        return None

    prefix = {}
    for l in hs + vs:
        prof = _ink_profile(binary, l, band)
        prefix[id(l)] = np.concatenate([[0], np.cumsum(prof)])

    best, best_score = None, 0.0
    for t, b in combinations(sorted(hs, key=lambda l: l.pos), 2):
        if b.pos - t.pos < h * config.MIN_WALL_RATIO:
            continue
        for l, r in combinations(sorted(vs, key=lambda l: l.pos), 2):
            if r.pos - l.pos < w * config.MIN_WALL_RATIO:
                continue
            sides = ((t, l.pos, r.pos), (b, l.pos, r.pos), (l, t.pos, b.pos), (r, t.pos, b.pos))
            covs, corners_ok = [], True
            for line, a, z in sides:
                p = prefix[id(line)]
                covs.append(_coverage(p, a, z))
                win = max(band, (z - a) * config.CORNER_WINDOW_RATIO)
                # both ends must have ink, otherwise a side "overshoots" (e.g. a dimension line)
                if _coverage(p, a, a + win) < 0.5 or _coverage(p, z - win, z) < 0.5:
                    corners_ok = False
                    break
            if not corners_ok or min(covs) < config.MIN_SIDE_COVERAGE:
                continue
            # thicker, better covered, bigger = more wall-like
            stroke = min(thick[id(t)], thick[id(b)], thick[id(l)], thick[id(r)])
            score = (b.pos - t.pos) * (r.pos - l.pos) * float(np.mean(covs)) * stroke
            if score > best_score:
                best_score = score
                best = OuterBounds(left=l.pos, top=t.pos, right=r.pos, bottom=b.pos)
    return best


def find_doors(binary: np.ndarray, bounds: OuterBounds, band: int) -> List[DoorCandidate]:
    doors: List[DoorCandidate] = []
    walls = (
        ("north", "H", bounds.top, bounds.left, bounds.right),
        ("south", "H", bounds.bottom, bounds.left, bounds.right),
        ("west", "V", bounds.left, bounds.top, bounds.bottom),
        ("east", "V", bounds.right, bounds.top, bounds.bottom),
    )
    for name, orient, pos, lo, hi in walls:
        prof = _ink_profile(binary, _Line(orient, pos, []), band)
        length = hi - lo
        skip = int(band * 1.5)                       # corners are always "inked" by the other wall
        a, z = int(lo) + skip, int(hi) - skip
        if z <= a:
            continue
        seg = list(prof[a:z]) + [True]
        min_gap = max(2.5 * band, length * config.MIN_DOOR_GAP_RATIO)
        start = None
        for i, ink in enumerate(seg):
            if not ink and start is None:
                start = i
            elif ink and start is not None:
                gap = i - start
                if gap >= min_gap:
                    c = a + (start + i) / 2
                    center = (c, pos) if orient == "H" else (pos, c)
                    doors.append(DoorCandidate(name, float((c - lo) / length), int(gap), center))
                start = None
    doors.sort(key=lambda d: -d.width_px)
    return doors


def analyze_walls(binary: np.ndarray, text_boxes: Iterable[BBox] = ()) -> WallAnalysis:
    """`text_boxes` (OCR bboxes) are masked before line detection only;
    door scanning uses the unmasked image so text touching a wall can't fake a door."""
    h, w = binary.shape
    size = max(h, w)
    band = max(4, int(size * 0.008))
    masked = mask_regions(binary, list(text_boxes))

    segments = detect_segments(masked)
    if not segments:
        return WallAnalysis([], None, [], False, "직선을 찾지 못했습니다. 흰 종이에 검은 펜으로 굵게 그려주세요.")
    lines = merge_segments(segments, size)
    bounds = find_outer_bounds(masked, lines, band)
    if bounds is None:
        nh = sum(l.orient == "H" for l in lines)
        nv = sum(l.orient == "V" for l in lines)
        return WallAnalysis(
            segments, None, [], False,
            f"직사각형 외벽을 찾지 못했습니다 (수평선 {nh}개, 수직선 {nv}개). "
            "하나의 직사각형 외벽만 지원합니다. 네 변이 모서리에서 만나도록 그려주세요.",
        )
    doors = find_doors(binary, bounds, band)
    return WallAnalysis(segments, bounds, doors, True)
