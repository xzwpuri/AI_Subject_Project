"""Defaults and limits. Change values here, not inside modules."""
import os

# ---- upload ----
ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg"}
MAX_FILE_BYTES = 10 * 1024 * 1024
MIN_IMAGE_SIDE = 300          # smaller images are rejected
WORK_MAX_SIDE = 1600          # larger images are downscaled before analysis

# ---- preprocessing ----
MAX_SKEW_DEG = 15.0           # tilt beyond this -> ask user to retake photo
MIN_SKEW_FIX_DEG = 0.2        # tilt below this is ignored
BLUR_MIN_VARIANCE = 30.0      # Laplacian variance below this -> "too blurry"

# ---- OCR (PaddleOCR PP-OCRv6) ----
OCR_DET_MODEL = "PP-OCRv6_medium_det"
OCR_REC_MODEL = "PP-OCRv6_medium_rec"
OCR_MIN_CONFIDENCE = 0.3      # drop results below this entirely
OCR_LOW_CONFIDENCE = 0.8      # results below this are marked "확인 필요"
OCR_MASK_PAD = 6              # px padding when masking text from the line image

# ---- wall detection ----
ANGLE_TOL_DEG = 8.0           # segment counts as H/V within this angle
GROUP_TOL_RATIO = 0.015       # same wall if fixed coords differ by < ratio * max side
MERGE_GAP_RATIO = 0.01        # join collinear pieces separated by < ratio * max side
MIN_WALL_RATIO = 0.15         # wall must span at least this fraction of the image
MIN_SIDE_COVERAGE = 0.55      # ink fraction required along each side of the rectangle
CORNER_WINDOW_RATIO = 0.04    # end windows of each side that must contain ink
MIN_THICKNESS_RATIO = 0.5     # lines thinner than this x wall thickness are ignored
MIN_DOOR_GAP_RATIO = 0.04     # gap longer than this fraction of the side = door

# ---- build settings ----
WIDTH_RANGE = (4, 32)
DEPTH_RANGE = (4, 32)
HEIGHT_RANGE = (3, 8)
DEFAULT_HEIGHT = 4
DOOR_HEIGHT = 2
DOOR_COUNT = 1

MATERIALS = {
    "floor": "minecraft:oak_planks",
    "wall": "minecraft:stone_bricks",
    "door": "minecraft:oak_door",
    "interior": "minecraft:air",
}

# wall name -> label shown in UI. North = top of the drawing (Z = 0).
WALLS = {
    "north": "위쪽 벽 (북, Z=0)",
    "south": "아래쪽 벽 (남·앞, Z=끝)",
    "west": "왼쪽 벽 (서, X=0)",
    "east": "오른쪽 벽 (동, X=끝)",
}

# ---- output ----
MC_VERSION = "JE_1_20_1"
OUTPUT_DIR = os.path.abspath(os.environ.get("BLUEPRINT_OUTPUT", "output"))
