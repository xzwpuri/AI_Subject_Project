import pytest

from builder.build_house import build_blocks


@pytest.mark.parametrize("width", [5, 6])
def test_gable(width):
    plan = {"width": width, "depth": 5, "height": 4, "roof_type": "gable"}
    blocks = list(build_blocks(plan))
    cells = dict(blocks)
    assert len(cells) == len(blocks)
    for x in range(width):
        y = 5 + min(x, width - 1 - x)
        state = cells[x, y, 2]
        assert ("_slab" if x * 2 == width - 1 else "_stairs") in state
        assert all((x, level, 0) in cells for level in range(5, y))


def test_no_roof_and_legacy_default():
    plan = {"width": 5, "depth": 5, "height": 4}
    assert list(build_blocks(plan)) == list(build_blocks(dict(plan, roof_type="flat")))
    assert max(y for (_, y, _), _ in build_blocks(dict(plan, roof_type="none"))) == 4
    with pytest.raises(ValueError):
        list(build_blocks(dict(plan, roof_type="invalid")))


@pytest.mark.parametrize("slab", [
    "oak_slab", "spruce_slab", "stone_brick_slab", "smooth_quartz_slab",
])
def test_gable_material_states_and_counts(slab):
    plan = {"width": 6, "depth": 5, "height": 4, "materials": {"roof": slab}}
    open_build = dict(build_blocks(dict(plan, roof_type="none")))
    gable = dict(build_blocks(dict(plan, roof_type="gable")))
    additions = gable.keys() - open_build.keys()
    assert len(additions) == 6 * 5 + 2 * (0 + 1 + 2 + 2 + 1 + 0)
    assert all(gable[pos] == state for pos, state in open_build.items())
    stairs = slab.removesuffix("_slab") + "_stairs"
    for x in range(3):
        for z in range(5):
            assert gable[x, 5 + x, z] == (
                f"minecraft:{stairs}[facing=east,half=bottom,shape=straight,waterlogged=false]"
            )
            assert gable[5 - x, 5 + x, z] == (
                f"minecraft:{stairs}[facing=west,half=bottom,shape=straight,waterlogged=false]"
            )
