"""Dimension number recognition with PaddleOCR PP-OCRv6 (spec 4.3).

Model calls live in `PaddleOcrAdapter`; swap it for another engine by passing
any object with `.recognize(image) -> list[(text, score, bbox)]` to `run_ocr`.
"""
import re
import warnings
from functools import lru_cache
from typing import List, Optional, Protocol, Sequence, Tuple

import numpy as np

from blueprint import config
from blueprint.models import BBox, OcrResult

RawItem = Tuple[str, float, BBox]

# characters OCR often confuses with digits on hand-written dimensions
_DIGIT_LOOKALIKE = str.maketrans({"O": "0", "o": "0", "D": "0", "l": "1", "I": "1", "|": "1",
                                  "S": "5", "s": "5", "B": "8", "Z": "2", "z": "2"})
_NUMBER = re.compile(r"\d+")


class OcrEngine(Protocol):
    def recognize(self, image_bgr: np.ndarray) -> List[RawItem]: ...


class PaddleOcrAdapter:
    def __init__(self, det_model: str = config.OCR_DET_MODEL, rec_model: str = config.OCR_REC_MODEL):
        warnings.filterwarnings("ignore")
        from paddleocr import PaddleOCR

        self._ocr = PaddleOCR(
            text_detection_model_name=det_model,
            text_recognition_model_name=rec_model,
            use_doc_orientation_classify=False,
            use_doc_unwarping=False,
            use_textline_orientation=False,
        )

    def recognize(self, image_bgr: np.ndarray) -> List[RawItem]:
        res = self._ocr.predict(image_bgr)[0]
        return [
            (str(t), float(s), tuple(int(v) for v in b))
            for t, s, b in zip(res["rec_texts"], res["rec_scores"], res["rec_boxes"])
        ]


@lru_cache(maxsize=1)
def default_engine() -> PaddleOcrAdapter:
    return PaddleOcrAdapter()


def parse_number(text: str) -> Optional[int]:
    """'12' / '12m' / '12블록' / 'l2' -> 12. Text that is mostly letters -> None."""
    t = text.strip()
    if not t:
        return None
    fixed = t.translate(_DIGIT_LOOKALIKE) if any(c.isdigit() for c in t) else t
    nums = _NUMBER.findall(fixed)
    if len(nums) != 1:
        return None  # "3x4", "1 2" etc. are ambiguous
    digits = nums[0]
    if len(digits) < sum(c.isalpha() and c.isascii() for c in fixed):
        return None
    value = int(digits)
    return value if value > 0 else None


def to_results(raw: Sequence[RawItem]) -> List[OcrResult]:
    out = []
    for text, score, bbox in raw:
        if score < config.OCR_MIN_CONFIDENCE:
            continue
        value = parse_number(text)
        if value is None:
            continue
        out.append(OcrResult(text=text, value=value, bbox=tuple(bbox), confidence=float(score)))
    return out


def run_ocr(image_bgr: np.ndarray, engine: Optional[OcrEngine] = None) -> List[OcrResult]:
    engine = engine or default_engine()
    return to_results(engine.recognize(image_bgr))
