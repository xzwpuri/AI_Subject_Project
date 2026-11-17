"""Glue for the analysis half: image -> suggested BuildSettings values.

Used by app.py and the CLI. Each step can still be called on its own.
CLI: python -m blueprint.pipeline samples/plan_12x8.png
"""
import sys
from dataclasses import dataclass, field
from typing import List, Optional

import cv2
import numpy as np

from blueprint import config
from blueprint.coordinate_converter import default_door, door_to_offset, estimate_missing, match_dimensions
from blueprint.models import (BuildSettings, DimensionMatch, OcrResult, PreprocessResult, WallAnalysis,
                              WallName)
from blueprint.ocr_service import OcrEngine, run_ocr
from blueprint.preprocess import preprocess
from blueprint.wall_detector import analyze_walls


@dataclass
class Analysis:
    pre: PreprocessResult
    ocr: List[OcrResult]
    walls: WallAnalysis
    match: Optional[DimensionMatch]
    width: Optional[int]          # model output (None = not found)
    depth: Optional[int]
    width_estimated: bool = False  # True if guessed from aspect ratio, not OCR
    depth_estimated: bool = False
    door_wall: WallName = "south"
    door_offset: Optional[int] = None
    door_detected: bool = False
    messages: List[str] = field(default_factory=list)

    def settings(self, height: int = config.DEFAULT_HEIGHT) -> Optional[BuildSettings]:
        if not (self.width and self.depth):
            return None
        off = self.door_offset if self.door_offset is not None else default_door(self.width)[1]
        return BuildSettings(self.width, self.depth, height, self.door_wall, off)


def analyze(image_bgr: np.ndarray, engine: Optional[OcrEngine] = None) -> Analysis:
    pre = preprocess(image_bgr)
    ocr = run_ocr(pre.ocr_image, engine)
    walls = analyze_walls(pre.binary, [o.bbox for o in ocr])
    msgs = list(pre.warnings)

    if not walls.success:
        msgs.append(walls.error)
        return Analysis(pre, ocr, walls, None, None, None, messages=msgs)

    match = match_dimensions(ocr, walls.outer_bounds)
    msgs += match.warnings
    w = match.width.ocr.value if match.width else None
    d = match.depth.ocr.value if match.depth else None
    w2, d2 = estimate_missing(w, d, walls.outer_bounds)
    a = Analysis(pre, ocr, walls, match, w2, d2, width_estimated=w is None and w2 is not None,
                 depth_estimated=d is None and d2 is not None, messages=msgs)
    if a.width_estimated or a.depth_estimated:
        msgs.append("빠진 치수를 도면 비율로 추정했습니다. 반드시 확인해주세요.")

    if walls.door_candidates:
        if len(walls.door_candidates) > 1:
            msgs.append(f"문 후보가 {len(walls.door_candidates)}개 발견되었습니다. 사용할 문을 선택해주세요.")
        if a.width and a.depth:
            first = walls.door_candidates[0]
            a.door_wall, a.door_offset = first.wall, door_to_offset(first, a.width, a.depth)
            a.door_detected = True
    else:
        msgs.append("문(벽의 빈틈)을 찾지 못했습니다. 문 위치를 직접 지정해주세요.")
    return a


if __name__ == "__main__":
    img = cv2.imread(sys.argv[1])
    res = analyze(img)
    print(f"width={res.width} depth={res.depth} door={res.door_wall}:{res.door_offset} "
          f"skew={res.pre.skew_deg:.2f} ocr={[(o.value, round(o.confidence, 2)) for o in res.ocr]}")
    for m in res.messages:
        print(" -", m)
