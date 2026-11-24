"""Validate the rectangular subset of the shared FloorPlan contract."""
from __future__ import annotations

from typing import TYPE_CHECKING

if __package__:
    from .materials import DEFAULT_WINDOW_GLASS, WINDOW_GLASS
else:
    from materials import DEFAULT_WINDOW_GLASS, WINDOW_GLASS

if TYPE_CHECKING:
    from contracts import BlockWall

SIZE_RANGE = (3, 64)
HEIGHT_RANGE = (2, 20)
DEFAULT_WINDOW_BOTTOM_Y = 2
MIN_WINDOW_BOTTOM_Y = 1
MIN_WINDOW_WALL_HEIGHT = 3


def rectangle_walls(width: int, depth: int) -> list[BlockWall]:
    return [
        {"x1": 0, "z1": 0, "x2": width - 1, "z2": 0},
        {"x1": 0, "z1": depth - 1, "x2": width - 1, "z2": depth - 1},
        {"x1": 0, "z1": 0, "x2": 0, "z2": depth - 1},
        {"x1": width - 1, "z1": 0, "x2": width - 1, "z2": depth - 1},
    ]


def _wall_endpoints(wall):
    keys = ("x1", "z1", "x2", "z2")
    if not isinstance(wall, dict) or any(type(wall.get(key)) is not int for key in keys):
        raise ValueError("벽 좌표 x1, z1, x2, z2는 정수여야 합니다.")
    return tuple(sorted(((wall["x1"], wall["z1"]), (wall["x2"], wall["z2"]))))


def _opening_position(opening, width, depth, label):
    if not isinstance(opening, dict):
        raise ValueError(f"{label}의 좌표를 지정해주세요.")
    x, z = opening.get("x"), opening.get("z")
    if type(x) is not int or type(z) is not int or not (0 <= x < width and 0 <= z < depth):
        raise ValueError(f"{label}의 좌표는 건축 범위 안의 정수여야 합니다.")
    x_edge = x in (0, width - 1)
    z_edge = z in (0, depth - 1)
    if x_edge and z_edge:
        raise ValueError(f"{label}를 모서리에 놓을 수 없습니다.")
    if not (x_edge or z_edge):
        raise ValueError(f"{label}는 외벽에 놓아야 합니다.")
    return x, z


def validate_plan(plan):
    """Validate the plan and return the window Y ranges and glass by wall cell."""
    if not isinstance(plan, dict):
        raise ValueError("건축 설정을 JSON 객체로 보내주세요.")
    for key, label, (lo, hi) in (
        ("width", "가로 길이", SIZE_RANGE),
        ("depth", "세로 길이", SIZE_RANGE),
        ("height", "벽 높이", HEIGHT_RANGE),
    ):
        value = plan.get(key)
        if type(value) is not int or not lo <= value <= hi:
            raise ValueError(f"{label}는 {lo}~{hi} 사이의 정수여야 합니다.")

    width, depth = plan["width"], plan["depth"]
    walls = plan.get("walls", [])
    if not isinstance(walls, list):
        raise ValueError("walls는 외벽 목록이어야 합니다.")
    if walls:
        expected = {_wall_endpoints(wall) for wall in rectangle_walls(width, depth)}
        if len(walls) != 4 or {_wall_endpoints(wall) for wall in walls} != expected:
            raise ValueError("walls는 비워두거나 건축 치수에 맞는 직사각형 외벽 네 개를 지정해주세요.")

    doors = plan.get("doors", [])
    if not isinstance(doors, list):
        raise ValueError("doors는 문 목록이어야 합니다.")
    seen = set()
    for index, door in enumerate(doors, 1):
        label = f"문 {index}"
        x, z = _opening_position(door, width, depth, label)
        allowed = ("east", "west") if x in (0, width - 1) else ("north", "south")
        if door.get("facing") not in allowed:
            raise ValueError(f"{label}의 방향은 해당 외벽에 수직인 {' 또는 '.join(allowed)}여야 합니다.")
        if (x, z) in seen:
            raise ValueError(f"{label}의 위치가 다른 문과 중복됩니다.")
        seen.add((x, z))

    windows = plan.get("windows", [])
    if not isinstance(windows, list):
        raise ValueError("windows는 창문 목록이어야 합니다.")
    if windows and plan["height"] < MIN_WINDOW_WALL_HEIGHT:
        raise ValueError(f"창문을 놓으려면 벽 높이가 {MIN_WINDOW_WALL_HEIGHT} 블록 이상이어야 합니다.")
    window_cells = {}
    for index, window in enumerate(windows, 1):
        label = f"창문 {index}"
        x, z = _opening_position(window, width, depth, label)
        span = window.get("width", 1)
        if type(span) is not int or span < 1:
            raise ValueError(f"{label}의 너비는 1 이상인 정수여야 합니다.")
        bottom_y = window.get("bottom_y", DEFAULT_WINDOW_BOTTOM_Y)
        wall_height = plan["height"]
        if type(bottom_y) is not int or not MIN_WINDOW_BOTTOM_Y <= bottom_y < wall_height:
            raise ValueError(f"{label}의 시작 높이는 {MIN_WINDOW_BOTTOM_Y}~{wall_height - 1} 블록 사이의 정수여야 합니다.")
        max_window_height = wall_height - bottom_y
        height = window.get("height", 1)
        if type(height) is not int or not 1 <= height <= max_window_height:
            raise ValueError(f"{label}의 높이는 1~{max_window_height} 블록 사이의 정수여야 합니다.")
        glass = window.get("glass", DEFAULT_WINDOW_GLASS)
        if not isinstance(glass, str) or glass not in WINDOW_GLASS:
            raise ValueError(f"{label}의 유리 종류를 목록에서 선택해주세요.")
        along_x = z in (0, depth - 1)
        start, wall_length = (x, width) if along_x else (z, depth)
        if start + span > wall_length - 1:
            raise ValueError(f"{label}의 너비가 모서리를 넘어갑니다.")
        window_blocks = (range(bottom_y, bottom_y + height), f"minecraft:{glass}")
        for offset in range(span):
            position = (x + offset, z) if along_x else (x, z + offset)
            if position in seen or position in window_cells:
                raise ValueError(f"{label}의 위치가 문 또는 다른 창문과 중복됩니다.")
            window_cells[position] = window_blocks
    return window_cells
