"""Shared data structures (spec 6.1). Modules talk to each other only through these."""
from dataclasses import dataclass, field
from typing import Dict, List, Literal, Optional, Tuple

import numpy as np

from blueprint import config

WallName = Literal["north", "south", "west", "east"]
BBox = Tuple[int, int, int, int]  # x1, y1, x2, y2 (pixels)


class BlueprintError(Exception):
    """Error with a message that can be shown to the user as is."""


@dataclass
class PreprocessResult:
    ocr_image: np.ndarray        # BGR, deskewed + resized, for OCR
    binary: np.ndarray           # uint8 0/255, ink = 255, for line detection
    scale: float                 # work image size / original size
    skew_deg: float              # rotation applied
    blur_score: float
    warnings: List[str] = field(default_factory=list)


@dataclass
class OcrResult:
    text: str                    # raw recognized string
    value: int                   # parsed number
    bbox: BBox
    confidence: float

    @property
    def center(self) -> Tuple[float, float]:
        x1, y1, x2, y2 = self.bbox
        return (x1 + x2) / 2, (y1 + y2) / 2

    @property
    def needs_check(self) -> bool:
        return self.confidence < config.OCR_LOW_CONFIDENCE


@dataclass
class Segment:
    orient: Literal["H", "V"]
    x1: float
    y1: float
    x2: float
    y2: float

    @property
    def length(self) -> float:
        return abs(self.x2 - self.x1) + abs(self.y2 - self.y1)


@dataclass
class OuterBounds:
    left: float
    top: float
    right: float
    bottom: float

    @property
    def width_px(self) -> float:
        return self.right - self.left

    @property
    def depth_px(self) -> float:
        return self.bottom - self.top


@dataclass
class DoorCandidate:
    wall: WallName
    ratio: float                 # 0..1 position of gap centre along the wall (W->E or N->S)
    width_px: int
    center: Tuple[float, float]  # pixel position, for drawing


@dataclass
class WallAnalysis:
    segments: List[Segment]
    outer_bounds: Optional[OuterBounds]
    door_candidates: List[DoorCandidate]
    success: bool
    error: Optional[str] = None


@dataclass
class DimensionCandidate:
    ocr: OcrResult
    side: Literal["top", "bottom", "left", "right"]
    score: float


@dataclass
class DimensionMatch:
    width: Optional[DimensionCandidate]
    depth: Optional[DimensionCandidate]
    width_candidates: List[DimensionCandidate]
    depth_candidates: List[DimensionCandidate]
    warnings: List[str] = field(default_factory=list)


@dataclass
class BuildSettings:
    width: int                   # X blocks
    depth: int                   # Z blocks
    height: int                  # wall height
    door_wall: WallName
    door_offset: int             # block index along wall (W->E for north/south, N->S for west/east)
    materials: Dict[str, str] = field(default_factory=lambda: dict(config.MATERIALS))

    def wall_length(self, wall: Optional[str] = None) -> int:
        wall = wall or self.door_wall
        return self.width if wall in ("north", "south") else self.depth

    def errors(self) -> List[str]:
        """Empty list = valid (spec 7.4)."""
        errs = []
        for name, label, (lo, hi) in (
            ("width", "가로 길이", config.WIDTH_RANGE),
            ("depth", "세로 길이", config.DEPTH_RANGE),
            ("height", "벽 높이", config.HEIGHT_RANGE),
        ):
            v = getattr(self, name)
            if not isinstance(v, int) or not lo <= v <= hi:
                errs.append(f"{label}는 {lo}~{hi} 블록이어야 합니다 (현재 {v}).")
        if self.door_wall not in config.WALLS:
            errs.append(f"문 위치 벽이 올바르지 않습니다: {self.door_wall}")
        elif not errs:
            n = self.wall_length()
            if not 1 <= self.door_offset <= n - 2:
                errs.append(f"문 위치는 모서리를 제외한 1~{n - 2} 사이여야 합니다 (현재 {self.door_offset}).")
        if self.height < config.DOOR_HEIGHT + 1:
            errs.append("벽 높이는 문 높이보다 커야 합니다.")
        return errs


@dataclass
class BuildResult:
    success: bool
    file_path: Optional[str] = None
    block_count: int = 0
    error: Optional[str] = None
