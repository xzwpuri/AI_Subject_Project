"""Wall + door detection with OpenCV (Canny + HoughLinesP).

Prototype assumption: building is one rectangle of outer walls.
A door is a gap in one of the four walls.
"""
from typing import Dict, List, Tuple

import cv2
import numpy as np

from contracts import OcrItem

ANGLE_TOL_DEG = 10      # how far from horizontal/vertical a segment may be
CLUSTER_TOL_RATIO = 0.04  # lines within this fraction of image size = same wall
MIN_GAP_RATIO = 0.04    # gap longer than this fraction of the wall = door


def preprocess(image_bgr: np.ndarray, ocr_items: List[OcrItem]) -> np.ndarray:
    """Grayscale, denoise, binarize; erase text boxes so digits aren't read as walls."""
    gray = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2GRAY)
    gray = cv2.GaussianBlur(gray, (5, 5), 0)
    binary = cv2.adaptiveThreshold(
        gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY_INV, 31, 15
    )
    for it in ocr_items:
        x1, y1, x2, y2 = it["bbox"]
        pad = 6
        binary[max(0, y1 - pad):y2 + pad, max(0, x1 - pad):x2 + pad] = 0
    # remove specks
    binary = cv2.morphologyEx(binary, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    return binary


def deskew(image_bgr: np.ndarray) -> Tuple[np.ndarray, float]:
    """Rotate so walls become axis-aligned. Returns (image, angle_deg)."""
    gray = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2GRAY)
    binary = cv2.adaptiveThreshold(
        cv2.GaussianBlur(gray, (5, 5), 0), 255,
        cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY_INV, 31, 15,
    )
    h, w = gray.shape
    lines = cv2.HoughLinesP(binary, 1, np.pi / 360, threshold=80,
                            minLineLength=int(min(h, w) * 0.2), maxLineGap=10)
    if lines is None:
        return image_bgr, 0.0
    devs = []
    for x1, y1, x2, y2 in lines.reshape(-1, 4):
        ang = np.degrees(np.arctan2(y2 - y1, x2 - x1))
        dev = (ang + 45) % 90 - 45  # deviation from nearest axis
        if abs(dev) < ANGLE_TOL_DEG:
            devs.append(dev)
    if not devs:
        return image_bgr, 0.0
    angle = float(np.median(devs))
    if abs(angle) < 0.2:
        return image_bgr, 0.0
    m = cv2.getRotationMatrix2D((w / 2, h / 2), angle, 1.0)
    out = cv2.warpAffine(image_bgr, m, (w, h), borderValue=(255, 255, 255))
    return out, angle


def detect_segments(binary: np.ndarray) -> List[Tuple[str, float, float, float]]:
    """Return snapped segments: (orient, fixed_coord, start, end)."""
    edges = cv2.Canny(binary, 50, 150)
    h, w = binary.shape
    lines = cv2.HoughLinesP(
        edges, 1, np.pi / 180, threshold=40,
        minLineLength=int(min(h, w) * 0.05), maxLineGap=10,
    )
    out = []
    if lines is None:
        return out
    for x1, y1, x2, y2 in lines.reshape(-1, 4):
        ang = abs(np.degrees(np.arctan2(y2 - y1, x2 - x1))) % 180
        if ang < ANGLE_TOL_DEG or ang > 180 - ANGLE_TOL_DEG:
            out.append(("H", (y1 + y2) / 2, min(x1, x2), max(x1, x2)))
        elif abs(ang - 90) < ANGLE_TOL_DEG:
            out.append(("V", (x1 + x2) / 2, min(y1, y2), max(y1, y2)))
    return out


def _cluster(segs, tol):
    """Group segments with similar fixed coordinate (Canny gives 2 edges per stroke)."""
    segs = sorted(segs, key=lambda s: s[1])
    groups: List[list] = []
    for s in segs:
        if groups and abs(s[1] - np.mean([g[1] for g in groups[-1]])) <= tol:
            groups[-1].append(s)
        else:
            groups.append([s])
    return groups


def find_rectangle(binary: np.ndarray) -> Dict:
    """Find outer wall rectangle and door gaps (pixel coords)."""
    h, w = binary.shape
    segs = detect_segments(binary)
    tol = max(h, w) * CLUSTER_TOL_RATIO
    hs = _cluster([s for s in segs if s[0] == "H"], tol)
    vs = _cluster([s for s in segs if s[0] == "V"], tol)

    def total_len(g):
        return sum(s[3] - s[2] for s in g)

    # keep strong groups only, then take outermost ones
    hs = [g for g in hs if total_len(g) > w * 0.1]
    vs = [g for g in vs if total_len(g) > h * 0.1]
    if len(hs) < 2 or len(vs) < 2:
        raise ValueError(
            f"벽을 찾지 못했습니다 (수평 {len(hs)}개, 수직 {len(vs)}개). "
            "흰 종이에 검은 직선으로 직사각형을 그려주세요."
        )

    top, bottom = hs[0], hs[-1]
    left, right = vs[0], vs[-1]
    rect = {
        "top": float(np.mean([s[1] for s in top])),
        "bottom": float(np.mean([s[1] for s in bottom])),
        "left": float(np.mean([s[1] for s in left])),
        "right": float(np.mean([s[1] for s in right])),
    }

    doors = scan_doors(binary, rect)
    return {"rect": rect, "doors": doors, "segments": segs}


def scan_doors(binary: np.ndarray, rect: Dict) -> List[Dict]:
    """Walk along each wall; long runs without ink = door."""
    h, w = binary.shape
    band = max(4, int(max(h, w) * 0.012))
    doors = []
    for side in ("top", "bottom", "left", "right"):
        horiz = side in ("top", "bottom")
        lo, hi = (rect["left"], rect["right"]) if horiz else (rect["top"], rect["bottom"])
        c = int(round(rect[side]))
        lo_i, hi_i = int(lo) + band, int(hi) - band  # skip corners
        if hi_i <= lo_i:
            continue
        if horiz:
            strip = binary[max(0, c - band):c + band + 1, lo_i:hi_i]
            ink = strip.any(axis=0)
        else:
            strip = binary[lo_i:hi_i, max(0, c - band):c + band + 1]
            ink = strip.any(axis=1)
        length = hi - lo
        run_start = None
        for i, v in enumerate(list(ink) + [True]):
            if not v and run_start is None:
                run_start = i
            elif v and run_start is not None:
                gap = i - run_start
                if gap > length * MIN_GAP_RATIO:
                    center = lo_i + (run_start + i) / 2
                    doors.append({
                        "side": side,
                        "pos_ratio": float((center - lo) / length),
                        "width_px": int(gap),
                    })
                run_start = None
    return doors
