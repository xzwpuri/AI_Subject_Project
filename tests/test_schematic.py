"""Test A: manual dimensions -> .schem (no image, no OCR)."""
import gzip

import nbtlib
import pytest

from blueprint.coordinate_converter import block_summary, door_position, iter_blocks
from blueprint.models import BuildSettings
from blueprint.schematic_generator import generate


def test_12x8x4_front_door(tmp_path):
    s = BuildSettings(12, 8, 4, "south", 6)
    res = generate(s, out_dir=str(tmp_path))
    assert res.success, res.error
    assert res.file_path.endswith("minecraft_house_12x8.schem")

    counts = block_summary(s)
    assert counts["minecraft:oak_planks"] == 12 * 8
    perimeter = 2 * 12 + 2 * 8 - 4
    assert counts["minecraft:stone_bricks"] == perimeter * 4 - 2
    assert counts["minecraft:oak_door"] == 2
    assert res.block_count == 12 * 8 + perimeter * 4

    nbt = nbtlib.File.parse(gzip.open(res.file_path))
    root = nbt.get("Schematic", nbt)
    assert (int(root["Width"]), int(root["Height"]), int(root["Length"])) == (12, 5, 8)
    palette = list(root["Blocks"]["Palette"].keys()) if "Blocks" in root else list(root["Palette"].keys())
    assert any("oak_door" in p and "half=lower" in p for p in palette)
    assert any("oak_door" in p and "half=upper" in p for p in palette)


def test_door_blocks_replace_wall():
    s = BuildSettings(12, 8, 4, "south", 6)
    blocks = dict(iter_blocks(s))
    assert door_position(s) == (6, 7)
    assert blocks[(6, 1, 7)].startswith("minecraft:oak_door[") and "half=lower" in blocks[(6, 1, 7)]
    assert "half=upper" in blocks[(6, 2, 7)]
    assert blocks[(6, 3, 7)] == "minecraft:stone_bricks"
    assert blocks[(5, 5 - 1, 3)] == "minecraft:air"
    assert all(y >= 0 for (_, y, _) in blocks)
    xs = {x for x, _, _ in blocks}
    zs = {z for _, _, z in blocks}
    assert xs == set(range(12)) and zs == set(range(8))


@pytest.mark.parametrize("w,d,h,wall,off", [
    (3, 8, 4, "south", 1), (12, 33, 4, "south", 6), (12, 8, 9, "south", 6),
    (12, 8, 4, "south", 0), (12, 8, 4, "south", 11), (12, 8, 4, "west", 7), (12, 8, 4, "roof", 3),
])
def test_invalid_settings_rejected(tmp_path, w, d, h, wall, off):
    res = generate(BuildSettings(w, d, h, wall, off), out_dir=str(tmp_path))
    assert not res.success and res.error and res.file_path is None
    assert not list(tmp_path.iterdir())
