"""Dimension to wall matching (spec 4.5)."""
from blueprint.coordinate_converter import door_to_offset, estimate_missing, match_dimensions
from blueprint.models import DoorCandidate, OcrResult, OuterBounds

B = OuterBounds(left=150, top=150, right=750, bottom=550)


def ocr(v, cx, cy, conf=0.99):
    return OcrResult(str(v), v, (cx - 20, cy - 15, cx + 20, cy + 15), conf)


def test_top_is_width_left_is_depth():
    m = match_dimensions([ocr(12, 450, 100), ocr(8, 90, 350)], B)
    assert m.width.ocr.value == 12 and m.depth.ocr.value == 8
    assert not [w for w in m.warnings if "찾지" in w]


def test_numbers_inside_ignored_and_missing_reported():
    m = match_dimensions([ocr(5, 450, 350)], B)
    assert m.width is None and m.depth is None
    assert len(m.warnings) == 2


def test_prefers_top_over_bottom_and_flags_conflict():
    m = match_dimensions([ocr(20, 450, 600), ocr(12, 450, 100), ocr(8, 90, 350)], B)
    assert m.width.ocr.value == 12
    assert any("여러 개" in w for w in m.warnings)


def test_low_confidence_and_range_flagged():
    m = match_dimensions([ocr(40, 450, 100, conf=0.5), ocr(8, 90, 350)], B)
    assert any("신뢰도" in w for w in m.warnings)
    assert any("범위" in w for w in m.warnings)


def test_ratio_contradiction_warned():
    m = match_dimensions([ocr(4, 450, 100), ocr(30, 90, 350)], B)
    assert any("비율" in w for w in m.warnings)


def test_estimate_missing():
    assert estimate_missing(12, None, B) == (12, 8)
    assert estimate_missing(None, 8, B) == (12, 8)


def test_door_offset_kept_off_corners():
    mk = lambda wall, r: DoorCandidate(wall, r, 40, (0, 0))
    assert door_to_offset(mk("north", 0.5), 12, 8) == 6
    assert door_to_offset(mk("north", 0.0), 12, 8) == 1
    assert door_to_offset(mk("east", 0.99), 12, 8) == 6
