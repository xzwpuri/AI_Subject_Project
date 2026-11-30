"""Tests for composite web-grid floor plans, scaling, centered doors, L-shapes, and interior walls."""
import pytest

from builder.composite import build_composite_blocks, grid_to_block_plan


def _rect_5x3_payload(block_length=20, door_style="auto", height=4, include_door=True):
    walls = [
        {"id": "W_top_left", "x1": 3, "z1": 3, "x2": 5, "z2": 3},
        {"id": "W_top_right", "x1": 6, "z1": 3, "x2": 8, "z2": 3},
        {"id": "W_bottom", "x1": 3, "z1": 6, "x2": 8, "z2": 6},
        {"id": "W_left", "x1": 3, "z1": 3, "x2": 3, "z2": 6},
        {"id": "W_right", "x1": 8, "z1": 3, "x2": 8, "z2": 6},
    ]
    doors = [{"id": "D1", "x1": 5, "z1": 3, "x2": 6, "z2": 3}] if include_door else []
    return {
        "grid_plan": {
            "grid_cols": 12,
            "grid_rows": 10,
            "walls": walls,
            "doors": doors,
            "scale": {
                "wall_id": "W_top_left",
                "block_length": block_length,
            },
        },
        "height": height,
        "roof_type": "flat",
        "door_style": door_style,
    }


def test_five_cells_to_twenty_blocks_places_centered_double_door_framed_by_walls():
    resolved = grid_to_block_plan(_rect_5x3_payload(block_length=20))
    assert resolved["scale"]["grid_length"] == 5
    assert resolved["scale"]["blocks_per_cell"] == 4
    assert (resolved["width"], resolved["depth"], resolved["height"]) == (20, 12, 4)

    wall_lengths = sorted(w["block_length"] for w in resolved["walls"])
    assert wall_lengths == [12, 12, 20, 20]

    door = resolved["doors"][0]
    assert door["offset_blocks"] == 8
    assert door["width"] == 4
    assert (door["x"], door["z"]) == (8, 0)

    blocks = dict(build_composite_blocks(resolved))
    # 4-block door zone (x=8..11): x=8 and x=11 are wall frames, x=9 and x=10 are mirrored double doors!
    assert blocks[(8, 1, 0)] == "minecraft:oak_planks"
    assert blocks[(11, 1, 0)] == "minecraft:oak_planks"
    assert "oak_door[facing=north,half=lower,hinge=left" in blocks[(9, 1, 0)]
    assert "oak_door[facing=north,half=upper,hinge=left" in blocks[(9, 2, 0)]
    assert "oak_door[facing=north,half=lower,hinge=right" in blocks[(10, 1, 0)]
    assert "oak_door[facing=north,half=upper,hinge=right" in blocks[(10, 2, 0)]
    for bx in range(8, 12):
        assert blocks[(bx, 3, 0)] == "minecraft:oak_planks"


def test_door_styles_auto_odd_single_double_and_open():
    # Odd width (scale=3 -> width=3 at x=6..8): auto places centered single door at x=7, walls at x=6,8!
    plan_odd = grid_to_block_plan(_rect_5x3_payload(block_length=15, door_style="auto"))
    blocks_odd = dict(build_composite_blocks(plan_odd))
    assert blocks_odd[(6, 1, 0)] == "minecraft:oak_planks"
    assert "oak_door[facing=north,half=lower,hinge=left" in blocks_odd[(7, 1, 0)]
    assert blocks_odd[(8, 1, 0)] == "minecraft:oak_planks"

    # Explicit "single" on 4-block zone places 1 single door at x=9 and walls at x=8,10,11
    plan_single = grid_to_block_plan(_rect_5x3_payload(block_length=20, door_style="single"))
    blocks_single = dict(build_composite_blocks(plan_single))
    assert "oak_door[" in blocks_single[(9, 1, 0)]
    assert blocks_single[(8, 1, 0)] == "minecraft:oak_planks"
    assert blocks_single[(10, 1, 0)] == "minecraft:oak_planks"
    assert blocks_single[(11, 1, 0)] == "minecraft:oak_planks"

    # Explicit "double" on 3-block zone places 2 doors at x=6,7 and wall at x=8
    plan_double = grid_to_block_plan(_rect_5x3_payload(block_length=15, door_style="double"))
    blocks_double = dict(build_composite_blocks(plan_double))
    assert "oak_door[" in blocks_double[(6, 1, 0)]
    assert "oak_door[" in blocks_double[(7, 1, 0)]
    assert blocks_double[(8, 1, 0)] == "minecraft:oak_planks"

    # Explicit "open" leaves full 4-block walkthrough air gap
    plan_open = grid_to_block_plan(_rect_5x3_payload(block_length=20, door_style="open"))
    blocks_open = dict(build_composite_blocks(plan_open))
    for bx in range(8, 12):
        assert (bx, 1, 0) not in blocks_open
        assert (bx, 2, 0) not in blocks_open


def test_non_integer_scale_rejected_without_rounding_then_succeeds_after_edit():
    bad = _rect_5x3_payload(block_length=17)
    with pytest.raises(ValueError, match="정수로 나누어떨어지지 않습니다"):
        grid_to_block_plan(bad)

    fixed = _rect_5x3_payload(block_length=15)
    resolved = grid_to_block_plan(fixed)
    assert resolved["scale"]["blocks_per_cell"] == 3
    assert (resolved["width"], resolved["depth"]) == (15, 9)


def test_unconfirmed_gap_fails_closed_check_until_confirmed_as_door():
    unclosed = _rect_5x3_payload(block_length=20, include_door=False)
    with pytest.raises(ValueError, match="외곽"):
        grid_to_block_plan(unclosed)


def test_l_shape_with_interior_wall_and_doors_preserves_concavity_and_shared_corners():
    payload = {
        "grid_plan": {
            "grid_cols": 16,
            "grid_rows": 12,
            "walls": [
                {"id": "W_top", "x1": 3, "z1": 2, "x2": 9, "z2": 2},
                {"id": "W_rt", "x1": 9, "z1": 2, "x2": 9, "z2": 5},
                {"id": "W_step_h", "x1": 6, "z1": 5, "x2": 9, "z2": 5},
                {"id": "W_step_v1", "x1": 6, "z1": 5, "x2": 6, "z2": 6},
                {"id": "W_step_v2", "x1": 6, "z1": 7, "x2": 6, "z2": 8},
                {"id": "W_bot", "x1": 3, "z1": 8, "x2": 6, "z2": 8},
                {"id": "W_left", "x1": 3, "z1": 2, "x2": 3, "z2": 8},
                {"id": "W_in1", "x1": 3, "z1": 5, "x2": 4, "z2": 5},
                {"id": "W_in2", "x1": 5, "z1": 5, "x2": 6, "z2": 5},
            ],
            "doors": [
                {"id": "D_outer", "x1": 6, "z1": 6, "x2": 6, "z2": 7},
                {"id": "D_inner", "x1": 4, "z1": 5, "x2": 5, "z2": 5},
            ],
            "scale": {"wall_id": "W_top", "block_length": 24},
        },
        "height": 4,
        "roof_type": "flat",
    }

    resolved = grid_to_block_plan(payload)
    assert not resolved["is_rectangle"]
    assert (resolved["width"], resolved["depth"]) == (24, 24)
    assert any(w["kind"] == "inner" and w["block_length"] == 12 for w in resolved["walls"])

    blocks = dict(build_composite_blocks(resolved))
    assert not any(bx >= 12 and bz >= 12 for (bx, _, bz) in blocks)
    assert blocks[(11, 1, 11)] == "minecraft:oak_log"

    # Interior wall at z=12 has centered double door at x=5,6 and wall frames at x=4,7!
    assert blocks[(4, 1, 12)] == "minecraft:oak_planks"
    assert "oak_door[" in blocks[(5, 1, 12)]
    assert "oak_door[" in blocks[(6, 1, 12)]
    assert blocks[(7, 1, 12)] == "minecraft:oak_planks"


def test_multiple_doors_placed_on_site_stay_multiple_doors_at_any_scale():
    # User places 3 adjacent door cells on a 6-cell top wall: (4,3)->(5,3), (5,3)->(6,3), (6,3)->(7,3)
    def multi_door_payload(block_length, door_style="auto"):
        return {
            "grid_plan": {
                "grid_cols": 12,
                "grid_rows": 10,
                "walls": [
                    {"id": "W_top_l", "x1": 2, "z1": 3, "x2": 4, "z2": 3},
                    {"id": "W_top_r", "x1": 7, "z1": 3, "x2": 8, "z2": 3},
                    {"id": "W_bot", "x1": 2, "z1": 6, "x2": 8, "z2": 6},
                    {"id": "W_left", "x1": 2, "z1": 3, "x2": 2, "z2": 6},
                    {"id": "W_right", "x1": 8, "z1": 3, "x2": 8, "z2": 6},
                ],
                "doors": [{"id": "D_span3", "x1": 4, "z1": 3, "x2": 7, "z2": 3}],
                "scale": {"wall_id": "W_top_l", "block_length": block_length},
            },
            "height": 4,
            "door_style": door_style,
        }

    # Case 1: Scale = 1 (6칸 -> 6블록): ALL 3 placed door cells (x=2, 3, 4) become real doors!
    res_s1 = grid_to_block_plan(multi_door_payload(6))
    assert len(res_s1["doors"]) == 3
    blocks_s1 = dict(build_composite_blocks(res_s1))
    assert "oak_door[facing=north,half=lower,hinge=left" in blocks_s1[(2, 1, 0)]
    assert "oak_door[facing=north,half=lower,hinge=right" in blocks_s1[(3, 1, 0)]
    assert "oak_door[" in blocks_s1[(4, 1, 0)]

    # Case 2: Scale = 4 (6칸 -> 24블록): Each of the 3 door cells (x=8..11, 12..15, 16..19) gets its OWN centered door + wall frames!
    res_s4 = grid_to_block_plan(multi_door_payload(24, door_style="single"))
    assert len(res_s4["doors"]) == 3
    blocks_s4 = dict(build_composite_blocks(res_s4))
    for base_x in (8, 12, 16):
        assert blocks_s4[(base_x, 1, 0)] == "minecraft:oak_planks"
        assert "oak_door[" in blocks_s4[(base_x + 1, 1, 0)]
        assert blocks_s4[(base_x + 2, 1, 0)] == "minecraft:oak_planks"
        assert blocks_s4[(base_x + 3, 1, 0)] == "minecraft:oak_planks"


def test_carved_interior_courtyard_void_has_no_floor_or_roof():
    # 6x6 outer ring (0,0)->(6,6) with a 2x2 carved courtyard hole (2,2)->(4,4) in the center!
    payload = {
        "grid_plan": {
            "grid_cols": 10,
            "grid_rows": 10,
            "walls": [
                {"id": "W1", "x1": 0, "z1": 0, "x2": 6, "z2": 0},
                {"id": "W2", "x1": 0, "z1": 6, "x2": 6, "z2": 6},
                {"id": "W3", "x1": 0, "z1": 0, "x2": 0, "z2": 6},
                {"id": "W4", "x1": 6, "z1": 0, "x2": 6, "z2": 6},
                {"id": "WC1", "x1": 2, "z1": 2, "x2": 4, "z2": 2},
                {"id": "WC2", "x1": 2, "z1": 4, "x2": 4, "z2": 4},
                {"id": "WC3", "x1": 2, "z1": 2, "x2": 2, "z2": 4},
                {"id": "WC4", "x1": 4, "z1": 2, "x2": 4, "z2": 4},
            ],
            "doors": [],
            "void_cells": [[2, 2], [2, 3], [3, 2], [3, 3]],
            "scale": {"wall_id": "W1", "block_length": 12},  # s = 2 -> 12x12 with 4x4 empty hole at 4..7!
        },
        "height": 4,
        "roof_type": "flat",
    }
    resolved = grid_to_block_plan(payload)
    assert not resolved["is_rectangle"]
    blocks = dict(build_composite_blocks(resolved))
    # Inside the carved courtyard (bx in 4..7, bz in 4..7), there must be ZERO blocks (no floor, no wall, no roof)!
    for bx in range(4, 8):
        for bz in range(4, 8):
            assert not any((bx, y, bz) in blocks for y in range(0, 7)), f"Expected empty void at {(bx, bz)}"
    # Surrounding courtyard walls at bx=3 / bx=8 exist and have floor & roof
    assert blocks[(3, 0, 5)] == "minecraft:stone_bricks"
    assert blocks[(3, 1, 5)] == "minecraft:oak_planks"
