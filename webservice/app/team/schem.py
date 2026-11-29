"""[준민] 블록 좌표 → .schem 파일 (WorldEdit용, Java Edition)."""
from pathlib import Path

IS_STUB = True  # TODO: 준민이 실제 건축물 생성 코드를 넣으면 False로 바꾸기


def _cells(seg):
    """[x1, z1, x2, z2] 선분 위의 모든 칸 (가로/세로 선만 가정)."""
    x1, z1, x2, z2 = seg
    if x1 == x2:
        return [(x1, z) for z in range(min(z1, z2), max(z1, z2) + 1)]
    if z1 == z2:
        return [(x, z1) for x in range(min(x1, x2), max(x1, x2) + 1)]
    n = max(abs(x2 - x1), abs(z2 - z1))  # 대각선이면 대충 점 찍기
    return [(round(x1 + (x2 - x1) * i / n), round(z1 + (z2 - z1) * i / n)) for i in range(n + 1)]


def build_schem(coords: dict, out_path: str, wall_height: int = 4,
                wall_block: str = "minecraft:stone_bricks",
                floor_block: str = "minecraft:oak_planks") -> int:
    """
    입력: to_coords()의 출력, 저장할 경로(확장자 없이 .schem 앞까지), 옵션
    출력: 놓은 블록 수
    """
    # TODO(준민): 지붕·창문 등 원하는 대로 바꾸기
    import mcschematic

    schem = mcschematic.MCSchematic()
    placed = set()
    for x in range(coords["width"] + 1):
        for z in range(coords["depth"] + 1):
            schem.setBlock((x, 0, z), floor_block)
            placed.add((x, 0, z))

    door_cells = {c for d in coords.get("doors", []) for c in _cells(d)}
    for wall in coords["walls"]:
        for x, z in _cells(wall):
            for y in range(1, wall_height + 1):
                if (x, z) in door_cells and y <= 2:   # 문 자리는 2칸 비우기
                    continue
                schem.setBlock((x, y, z), wall_block)
                placed.add((x, y, z))

    out = Path(out_path)
    schem.save(str(out.parent), out.stem, mcschematic.Version.JE_1_20_1)
    return len(placed)
