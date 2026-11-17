"""Test C: outer wall + door candidates (OpenCV only, OCR boxes faked)."""
import cv2
import pytest
from make_sample import make_sample

from blueprint.preprocess import preprocess
from blueprint.wall_detector import analyze_walls

CASES = [
    dict(width=12, depth=8, doors=(("top", 0.5),), seed=0),
    dict(width=10, depth=10, doors=(("bottom", 0.3),), seed=1),
    dict(width=9, depth=6, doors=(("right", 0.4),), seed=3),
    dict(width=14, depth=9, doors=(("bottom", 0.6),), seed=7, dim_lines=True, shade=True, thickness=10, skew=4.0),
    dict(width=12, depth=8, doors=(("left", 0.5),), seed=5, dim_lines=True, thickness=8),
]
SIDE = {"top": "north", "bottom": "south", "left": "west", "right": "east"}


@pytest.mark.parametrize("case", CASES)
def test_rectangle_and_door(tmp_path, case):
    path = make_sample(str(tmp_path / "p.png"), **case)
    pre = preprocess(cv2.imread(path))
    res = analyze_walls(pre.binary)
    assert res.success, res.error
    b = res.outer_bounds
    # synthetic walls start at (150, 150) and are ~600 x ~400 px (before small rotation)
    assert abs(b.left - 150) < 15 and abs(b.top - 150) < 15
    assert 520 < b.width_px < 680 and 320 < b.depth_px < 480
    side, ratio = case["doors"][0]
    assert res.door_candidates, "door gap not found"
    assert {d.wall for d in res.door_candidates} == {SIDE[s] for s, _ in case["doors"]}
    d = next(d for d in res.door_candidates if d.wall == SIDE[side])
    assert abs(d.ratio - ratio) < 0.05


def test_two_doors_reported(tmp_path):
    path = make_sample(str(tmp_path / "p.png"), 15, 7, (("left", 0.5), ("top", 0.7)), seed=2)
    res = analyze_walls(preprocess(cv2.imread(path)).binary)
    assert sorted(d.wall for d in res.door_candidates) == ["north", "west"]


def test_no_rectangle(tmp_path):
    import numpy as np
    img = np.full((600, 800, 3), 255, np.uint8)
    cv2.line(img, (100, 100), (700, 100), (0, 0, 0), 6)
    cv2.circle(img, (400, 350), 150, (0, 0, 0), 6)
    res = analyze_walls(preprocess(img).binary)
    assert not res.success and "직사각형" in res.error
