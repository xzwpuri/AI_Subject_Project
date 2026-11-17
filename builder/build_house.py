"""FloorPlan dict -> Minecraft .schem file (Java 1.20.1)."""
import json
import os
import sys

import mcschematic

FLOOR = "minecraft:stone_bricks"
WALL = "minecraft:oak_planks"
CORNER = "minecraft:oak_log"
ROOF = "minecraft:oak_slab[type=bottom]"


def build_blocks(plan: dict):
    """Yield ((x, y, z), block_state)."""
    w, d, h = plan["width"], plan["depth"], plan["height"]
    door_cells = {(dr["x"], dr["z"]): dr.get("facing", "north") for dr in plan.get("doors", [])}

    for x in range(w):
        for z in range(d):
            yield (x, 0, z), FLOOR
            yield (x, h + 1, z), ROOF
            if not (x in (0, w - 1) or z in (0, d - 1)):
                continue
            corner = x in (0, w - 1) and z in (0, d - 1)
            for y in range(1, h + 1):
                if (x, z) in door_cells and y <= 2:
                    half = "lower" if y == 1 else "upper"
                    yield (x, y, z), f"minecraft:oak_door[facing={door_cells[(x, z)]},half={half}]"
                else:
                    yield (x, y, z), CORNER if corner else WALL


def build_house(plan: dict, out_dir: str = "output", name: str = "house") -> str:
    os.makedirs(out_dir, exist_ok=True)
    schem = mcschematic.MCSchematic()
    for pos, block in build_blocks(plan):
        schem.setBlock(pos, block)
    schem.save(out_dir, name, mcschematic.Version.JE_1_20_1)
    return os.path.join(out_dir, f"{name}.schem")


if __name__ == "__main__":
    plan = (
        json.load(open(sys.argv[1]))
        if len(sys.argv) > 1
        else {"width": 12, "depth": 8, "height": 4,
              "doors": [{"x": 5, "z": 0, "facing": "north"}]}
    )
    print(build_house(plan))
