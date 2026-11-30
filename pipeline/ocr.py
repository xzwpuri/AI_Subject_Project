"""Dimension number detection + recognition with PaddleOCR PP-OCRv6."""
import os
import re
import warnings
from functools import lru_cache
from pathlib import Path
from threading import Lock
from typing import List

import numpy as np

from contracts import OcrItem

warnings.filterwarnings("ignore")

DET_MODEL = "PP-OCRv6_medium_det"
REC_MODEL = "PP-OCRv6_medium_rec"
MIN_CONF = 0.5
DEFAULT_MODEL_DIR = Path(__file__).resolve().parents[1] / "models" / "det_inference"
_PREDICT_LOCK = Lock()


def detector_directory(model_dir=None):
    configured = os.environ.get("PP_OCR_DET_MODEL_DIR") or model_dir
    if configured:
        return str(Path(configured).expanduser().resolve())
    return str(DEFAULT_MODEL_DIR) if DEFAULT_MODEL_DIR.exists() else None


@lru_cache(maxsize=1)
def _load_engine(det_model_dir):
    if det_model_dir:
        folder = Path(det_model_dir)
        if not all((folder / name).is_file() for name in ("inference.yml", "inference.pdiparams")) or not any(
            (folder / name).is_file() for name in ("inference.json", "inference.pdmodel")
        ):
            raise RuntimeError(f"완전한 OCR 추론 모델 폴더를 찾지 못했습니다: {det_model_dir}")
    from paddleocr import PaddleOCR

    return PaddleOCR(
        text_detection_model_name=None if det_model_dir else DET_MODEL,
        text_detection_model_dir=det_model_dir,
        text_recognition_model_name=REC_MODEL,
        # PaddlePaddle 3.3.1's Windows CPU oneDNN path fails on PP-OCRv6
        # PIR array attributes; the regular CPU predictor handles these models.
        enable_mkldnn=False,
        use_doc_orientation_classify=False,
        use_doc_unwarping=False,
        use_textline_orientation=False,
    )


def _engine(model_dir=None):
    return _load_engine(detector_directory(model_dir))


def run_ocr(image_bgr: np.ndarray, *, model_dir=None) -> List[OcrItem]:
    """Return only items that parse as positive integers."""
    try:
        with _PREDICT_LOCK:
            res = _engine(model_dir).predict(image_bgr)[0]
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
    except Exception as error:
        raise RuntimeError("PaddleOCR 치수 인식 엔진을 초기화하거나 실행하지 못했습니다.") from error
