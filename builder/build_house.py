"""FloorPlan dict -> Minecraft .schem file (Java 1.20.1)."""
import json
import os
import sys

import mcschematic

if __package__:
    from .composite import build_composite_blocks
    from .geometry import validate_plan
    from .materials import resolve_materials
else:
    from composite import build_composite_blocks
    from geometry import validate_plan
    from materials import resolve_materials


DOOR_HEIGHT = 2


def _pane_state(glass, x, y, z, along_x, door_cells):
    """Connect along the wall wherever a door does not interrupt the neighboring face."""
    sides = {
        "east": along_x and (y > DOOR_HEIGHT or (x + 1, z) not in door_cells),
        "north": not along_x and (y > DOOR_HEIGHT or (x, z - 1) not in door_cells),
        "south": not along_x and (y > DOOR_HEIGHT or (x, z + 1) not in door_cells),
        "waterlogged": False,
        "west": along_x and (y > DOOR_HEIGHT or (x - 1, z) not in door_cells),
    }
    properties = ",".join(f"{side}={str(connected).lower()}" for side, connected in sides.items())
    return f"{glass}[{properties}]"


def build_blocks(plan: dict):
    """Yield ((x, y, z), block_state)."""
    if isinstance(plan, dict) and (
        plan.get("composite") or "grid_plan" in plan or "scale" in plan
    ):
        yield from build_composite_blocks(plan)
        return
    window_cells = validate_plan(plan)
    materials = resolve_materials(plan.get("materials", {}))
    floor, wall, corner_block, roof, door = (
        f"minecraft:{materials[part]}" for part in ("floor", "wall", "corner", "roof", "door")
    )
    roof_type = plan.get("roof_type", "flat")
    if roof_type not in ("flat", "gable", "none"):
        raise ValueError("지붕 형태는 평지붕, 박공지붕, 지붕 없음 중 선택해주세요.")
    slab = roof + "[type=bottom]"
    stairs = roof.removesuffix("_slab") + "_stairs"
    w, d, h = plan["width"], plan["depth"], plan["height"]
    door_cells = {(dr["x"], dr["z"]): dr["facing"] for dr in plan.get("doors", [])}

    for x in range(w):
        for z in range(d):
            yield (x, 0, z), floor
            if roof_type == "flat":
                yield (x, h + 1, z), slab
            elif roof_type == "gable":
                rise = min(x, w - 1 - x)
                facing = "east" if x * 2 < w - 1 else "west"
                state = slab if x * 2 == w - 1 else (
                    f"{stairs}[facing={facing},half=bottom,shape=straight,waterlogged=false]"
                )
                yield (x, h + 1 + rise, z), state
                if z in (0, d - 1):
                    for y in range(h + 1, h + 1 + rise):
                        yield (x, y, z), wall
            if not (x in (0, w - 1) or z in (0, d - 1)):
                continue
            corner = x in (0, w - 1) and z in (0, d - 1)
            window_levels, glass = window_cells.get((x, z), ((), ""))
            pane = glass.endswith("_pane")
            for y in range(1, h + 1):
                if (x, z) in door_cells and y <= DOOR_HEIGHT:
                    half = "lower" if y == 1 else "upper"
                    facing = door_cells[(x, z)]
                    yield (x, y, z), (
                        f"{door}[facing={facing},half={half},"
                        "hinge=left,open=false,powered=false]"
                    )
                elif y in window_levels:
                    state = _pane_state(glass, x, y, z, z in (0, d - 1), door_cells) if pane else glass
                    yield (x, y, z), state
                else:
                    yield (x, y, z), corner_block if corner else wall


def build_house(plan: dict, out_dir: str = "output", name: str = "house") -> str:
    schem = mcschematic.MCSchematic()
    for pos, block in build_blocks(plan):
        schem.setBlock(pos, block)
    os.makedirs(out_dir, exist_ok=True)
    schem.save(out_dir, name, mcschematic.Version.JE_1_20_1)
    return os.path.join(out_dir, f"{name}.schem")


if __name__ == "__main__":
    try:
        if len(sys.argv) > 1:
            with open(sys.argv[1], encoding="utf-8") as source:
                plan = json.load(source)
        else:
            plan = {"width": 12, "depth": 8, "height": 4,
                    "doors": [{"x": 5, "z": 0, "facing": "north"}]}
        print(build_house(plan))
    except (OSError, ValueError) as error:
        sys.exit(str(error))
