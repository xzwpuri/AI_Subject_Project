"""Shared data contracts between modules. Do not change without team agreement.

Pipeline:
  image -> [OCR: dongwook] list[OcrItem]
        -> [vision: seungjun] list[Wall], list[Door]
        -> [matching: seungjun] FloorPlan
        -> [builder: junmin] .schem
"""
from typing import List, Literal, TypedDict


class OcrItem(TypedDict):
    """One recognized number. Pixel coordinates."""
    text: str          # raw recognized string, e.g. "12"
    value: int         # parsed integer, e.g. 12
    bbox: List[int]    # [x1, y1, x2, y2]
    conf: float        # 0.0 ~ 1.0


class Wall(TypedDict):
    """Merged straight wall segment. Pixel coordinates."""
    id: int
    orient: Literal["H", "V"]
    x1: int
    y1: int
    x2: int
    y2: int


class Door(TypedDict):
    """Door on a wall. Pixel based."""
    wall_id: int
    pos_ratio: float   # 0.0 ~ 1.0 position along the wall
    width_px: int


class BlockWall(TypedDict):
    """Wall segment in block coordinates (inclusive ends)."""
    x1: int
    z1: int
    x2: int
    z2: int


class BlockDoor(TypedDict):
    x: int
    z: int
    facing: Literal["north", "south", "east", "west"]


class FloorPlan(TypedDict):
    """Final output of analysis, input of builder. Block units.

    Axes: X = width, Y = height, Z = depth.
    Origin (0, 0) is the north-west corner of the building.
    """
    width: int         # blocks along X
    depth: int         # blocks along Z
    height: int        # wall height in blocks
    doors: List[BlockDoor]
    walls: List[BlockWall]  # optional for now; builder uses outer rectangle


class GridWall(TypedDict, total=False):
    """Straight wall segment on the editor vertex grid."""
    id: str
    kind: Literal["outer", "inner"]
    orient: Literal["H", "V"]
    x1: int
    z1: int
    x2: int
    z2: int
    grid_length: int


class GridDoor(TypedDict, total=False):
    """Confirmed door gap along a GridWall in editor grid coordinates."""
    id: str
    wall_id: str
    x1: int
    z1: int
    x2: int
    z2: int
    offset: int
    span: int
    swing: Literal["out", "in"]
    style: Literal["auto", "single", "double", "door", "open"]


class GridScale(TypedDict):
    """Uniform integer block-per-cell scale derived from a reference wall."""
    wall_id: str
    grid_length: int
    block_length: int
    blocks_per_cell: int


class GridPlan(TypedDict, total=False):
    """Editor-to-builder payload before block scaling."""
    grid_cols: int
    grid_rows: int
    walls: List[GridWall]
    doors: List[GridDoor]
    void_cells: List[List[int]]
    scale: GridScale
    height: int
    roof_type: Literal["flat", "gable", "none"]
    door_style: Literal["auto", "single", "double", "door", "open"]
    materials: dict
