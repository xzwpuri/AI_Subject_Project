"""Upload validation + OpenCV preprocessing (spec 4.1, 4.2)."""
import io
import os
from typing import Iterable, Optional, Tuple

import cv2
import numpy as np
from PIL import Image, UnidentifiedImageError

from blueprint import config
from blueprint.models import BBox, BlueprintError, PreprocessResult


def load_upload(filename: str, data: bytes) -> np.ndarray:
    """Validate format/size and decode to a BGR array."""
    ext = os.path.splitext(filename)[1].lower().lstrip(".")
    if ext not in config.ALLOWED_EXTENSIONS:
        raise BlueprintError(f"지원하지 않는 형식입니다 ({ext or '확장자 없음'}). PNG, JPG, JPEG만 가능합니다.")
    if len(data) > config.MAX_FILE_BYTES:
        raise BlueprintError(f"파일이 너무 큽니다 ({len(data) / 1e6:.1f}MB). 최대 10MB입니다.")
    try:
        with Image.open(io.BytesIO(data)) as im:
            im.verify()
        with Image.open(io.BytesIO(data)) as im:
            if im.format not in ("PNG", "JPEG"):
                raise BlueprintError(f"파일 내용이 PNG/JPEG가 아닙니다 ({im.format}).")
            rgb = np.array(im.convert("RGB"))
    except (UnidentifiedImageError, OSError, SyntaxError):
        raise BlueprintError("이미지를 읽을 수 없습니다. 파일이 손상되었는지 확인해주세요.")
    if min(rgb.shape[:2]) < config.MIN_IMAGE_SIDE:
        raise BlueprintError(f"이미지가 너무 작습니다. 짧은 변이 {config.MIN_IMAGE_SIDE}px 이상이어야 합니다.")
    return cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)


def _resize(image: np.ndarray) -> Tuple[np.ndarray, float]:
    h, w = image.shape[:2]
    s = config.WORK_MAX_SIDE / max(h, w)
    if s >= 1:
        return image, 1.0
    return cv2.resize(image, (round(w * s), round(h * s)), interpolation=cv2.INTER_AREA), s


def binarize(gray: np.ndarray) -> np.ndarray:
    """Dark ink -> 255. Block size scales with image so thick pen lines stay solid."""
    blur = cv2.GaussianBlur(gray, (5, 5), 0)
    block = max(31, (max(gray.shape) // 20) | 1)
    binary = cv2.adaptiveThreshold(blur, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
                                   cv2.THRESH_BINARY_INV, block, 15)
    return cv2.morphologyEx(binary, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))


def estimate_skew(binary: np.ndarray) -> Optional[float]:
    """Median deviation of long lines from the nearest axis. None if no lines."""
    h, w = binary.shape
    lines = cv2.HoughLinesP(binary, 1, np.pi / 360, threshold=80,
                            minLineLength=int(min(h, w) * 0.2), maxLineGap=10)
    if lines is None:
        return None
    devs = []
    for x1, y1, x2, y2 in lines[:, 0]:
        ang = np.degrees(np.arctan2(y2 - y1, x2 - x1))
        devs.append((ang + 45) % 90 - 45)
    return float(np.median(devs))


def rotate(image: np.ndarray, angle: float) -> np.ndarray:
    h, w = image.shape[:2]
    m = cv2.getRotationMatrix2D((w / 2, h / 2), angle, 1.0)
    border = (255, 255, 255) if image.ndim == 3 else 0
    return cv2.warpAffine(image, m, (w, h), borderValue=border)


def preprocess(image_bgr: np.ndarray) -> PreprocessResult:
    image, scale = _resize(image_bgr)
    warnings = []

    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    blur_score = float(cv2.Laplacian(gray, cv2.CV_64F).var())
    if blur_score < config.BLUR_MIN_VARIANCE:
        warnings.append("이미지가 흐립니다. 인식이 부정확하면 더 선명하게 다시 촬영해주세요.")

    skew = estimate_skew(binarize(gray))
    if skew is None:
        skew = 0.0
        warnings.append("직선을 거의 찾지 못했습니다. 검은 펜으로 굵게 그렸는지 확인해주세요.")
    if abs(skew) > config.MAX_SKEW_DEG:
        raise BlueprintError(f"도면이 {skew:.1f}° 기울어져 있습니다. 도면을 반듯하게 놓고 다시 촬영해주세요.")
    if abs(skew) >= config.MIN_SKEW_FIX_DEG:
        image = rotate(image, skew)
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    else:
        skew = 0.0

    denoised = cv2.fastNlMeansDenoising(gray, None, h=7)
    return PreprocessResult(
        ocr_image=image,
        binary=binarize(denoised),
        scale=scale,
        skew_deg=skew,
        blur_score=blur_score,
        warnings=warnings,
    )


def mask_regions(binary: np.ndarray, boxes: Iterable[BBox], pad: int = config.OCR_MASK_PAD) -> np.ndarray:
    """Erase text boxes so digits are not detected as walls."""
    out = binary.copy()
    for x1, y1, x2, y2 in boxes:
        out[max(0, y1 - pad):y2 + pad, max(0, x1 - pad):x2 + pad] = 0
    return out
