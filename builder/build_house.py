"""FloorPlan dict -> Minecraft .schem file.

FloorPlan (block units):
  {"width": 12, "depth": 8, "height": 4,
   "doors": [{"x": 5, "z": 0}]}
Outer rectangle walls only for now.
"""
import json
import sys

import mcschematic

FLOOR = "minecraft:stone_bricks"
WALL = "minecraft:oak_planks"
ROOF = "minecraft:oak_slab"
DOOR_LOWER = "minecraft:oak_door[half=lower]"
DOOR_UPPER = "minecraft:oak_door[half=upper]"


def build_house(plan: dict, out_dir: str = "output", name: str = "house") -> str:
    w, d, h = plan["width"], plan["depth"], plan["height"]
    schem = mcschematic.MCSchematic()

    for x in range(w):
        for z in range(d):
            schem.setBlock((x, 0, z), FLOOR)
            on_edge = x in (0, w - 1) or z in (0, d - 1)
            if on_edge:
                for y in range(1, h + 1):
                    schem.setBlock((x, y, z), WALL)
            schem.setBlock((x, h + 1, z), ROOF)

    for door in plan.get("doors", []):
        x, z = door["x"], door["z"]
        schem.setBlock((x, 1, z), DOOR_LOWER)
        schem.setBlock((x, 2, z), DOOR_UPPER)

    schem.save(out_dir, name, mcschematic.Version.JE_1_20_1)
    return f"{out_dir}/{name}.schem"


if __name__ == "__main__":
    plan = (
        json.load(open(sys.argv[1]))
        if len(sys.argv) > 1
        else {"width": 12, "depth": 8, "height": 4, "doors": [{"x": 5, "z": 0}]}
    )
    print(build_house(plan))
