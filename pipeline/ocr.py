"""Dimension number detection + recognition with PaddleOCR PP-OCRv6."""
import re
import warnings
from functools import lru_cache
from typing import List

import numpy as np

from contracts import OcrItem

warnings.filterwarnings("ignore")

DET_MODEL = "PP-OCRv6_medium_det"
REC_MODEL = "PP-OCRv6_medium_rec"
MIN_CONF = 0.5


@lru_cache(maxsize=1)
def _engine():
    from paddleocr import PaddleOCR

    return PaddleOCR(
        text_detection_model_name=DET_MODEL,
        text_recognition_model_name=REC_MODEL,
        use_doc_orientation_classify=False,
        use_doc_unwarping=False,
        use_textline_orientation=False,
    )


def run_ocr(image_bgr: np.ndarray) -> List[OcrItem]:
    """Return only items that parse as positive integers."""
    res = _engine().predict(image_bgr)[0]
    items: List[OcrItem] = []
    for text, score, box in zip(res["rec_texts"], res["rec_scores"], res["rec_boxes"]):
        digits = re.sub(r"[^0-9]", "", text)
        if not digits or score < MIN_CONF:
            continue
        value = int(digits)
        if value <= 0:
            continue
        items.append(
            {"text": text, "value": value, "bbox": [int(v) for v in box], "conf": float(score)}
        )
    return items
