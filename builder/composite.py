"""Composite grid floor-plan validation, scaling, and block generation.

Supports rectangular, L-shaped / concave outer polygons, interior room walls,
and scaled doors (1-2 block vanilla doors or multi-block walkthrough openings).
"""
from __future__ import annotations

from collections import deque

if __package__:
    from .geometry import HEIGHT_RANGE
    from .materials import resolve_materials
else:
    from geometry import HEIGHT_RANGE
    from materials import resolve_materials

COMPOSITE_SIZE_RANGE = (3, 128)
DOOR_HEIGHT = 2
DOOR_STYLES = ("auto", "single", "double", "door", "open")
ROOF_TYPES = ("flat", "gable", "none")


def _is_int(value) -> bool:
    return type(value) is int


def _normalize_segment(seg: dict, label: str) -> tuple[str, int, int, int, int]:
    if not isinstance(seg, dict):
        raise ValueError(f"{label} 데이터가 올바르지 않습니다.")
    coords = [seg.get(k) for k in ("x1", "z1", "x2", "z2")]
    if not all(_is_int(v) for v in coords):
        raise ValueError(f"{label} 좌표(x1, z1, x2, z2)는 정수여야 합니다.")
    x1, z1, x2, z2 = coords
    if x1 == x2 and z1 == z2:
        raise ValueError(f"{label} 길이는 1칸 이상이어야 합니다.")
    if x1 != x2 and z1 != z2:
        raise ValueError(f"{label}은 수평 또는 수직 직선이어야 합니다.")
    if x1 > x2 or z1 > z2:
        x1, z1, x2, z2 = x2, z2, x1, z1
    orient = "H" if z1 == z2 else "V"
    return orient, x1, z1, x2, z2


def _unit_edges_of_segment(orient: str, x1: int, z1: int, x2: int, z2: int):
    if orient == "H":
        return [("H", gx, z1) for gx in range(x1, x2)]
    return [("V", x1, gz) for gz in range(z1, z2)]


def _segment_contains(wall_seg, door_seg) -> bool:
    wo, wx1, wz1, wx2, wz2 = wall_seg
    do, dx1, dz1, dx2, dz2 = door_seg
    if wo != do:
        return False
    if wo == "H":
        return wz1 == dz1 and wx1 <= dx1 < dx2 <= wx2
    return wx1 == dx1 and wz1 <= dz1 < dz2 <= wz2


def _double_door_hinges(facing: str) -> tuple[str, str]:
    """Return (first_hinge, second_hinge) along +X or +Z so doors mirror cleanly."""
    if facing in ("north", "east"):
        return ("left", "right")
    return ("right", "left")


def _merge_canonical_walls(
    structural_edges: set[tuple[str, int, int]],
    edge_roles: dict[tuple[str, int, int], tuple[str, str]],
    edge_preferred_id: dict[tuple[str, int, int], str],
) -> list[dict]:
    """Merge contiguous collinear unit edges (walls + doors) of the same role into straight walls."""
    merged: list[dict] = []
    used_ids: set[str] = set()
    auto_idx = 1

    def assign_id(edges_in_run):
        nonlocal auto_idx
        for e in edges_in_run:
            cand = edge_preferred_id.get(e)
            if cand and cand not in used_ids:
                used_ids.add(cand)
                return cand
        while f"W{auto_idx}" in used_ids:
            auto_idx += 1
        wid = f"W{auto_idx}"
        used_ids.add(wid)
        auto_idx += 1
        return wid

    # Horizontal runs grouped by gz
    h_by_z: dict[int, list[int]] = {}
    for orient, gx, gz in structural_edges:
        if orient == "H":
            h_by_z.setdefault(gz, []).append(gx)
    for gz in sorted(h_by_z):
        xs = sorted(set(h_by_z[gz]))
        run = [xs[0]]
        for gx in xs[1:]:
            prev = ("H", run[-1], gz)
            curr = ("H", gx, gz)
            if gx == run[-1] + 1 and edge_roles[prev] == edge_roles[curr]:
                run.append(gx)
            else:
                edges_in_run = [("H", x, gz) for x in run]
                role, normal = edge_roles[edges_in_run[0]]
                merged.append({
                    "id": assign_id(edges_in_run),
                    "orient": "H",
                    "kind": role,
                    "normal": normal,
                    "x1": run[0], "z1": gz,
                    "x2": run[-1] + 1, "z2": gz,
                    "grid_length": len(run),
                })
                run = [gx]
        edges_in_run = [("H", x, gz) for x in run]
        role, normal = edge_roles[edges_in_run[0]]
        merged.append({
            "id": assign_id(edges_in_run),
            "orient": "H",
            "kind": role,
            "normal": normal,
            "x1": run[0], "z1": gz,
            "x2": run[-1] + 1, "z2": gz,
            "grid_length": len(run),
        })

    # Vertical runs grouped by gx
    v_by_x: dict[int, list[int]] = {}
    for orient, gx, gz in structural_edges:
        if orient == "V":
            v_by_x.setdefault(gx, []).append(gz)
    for gx in sorted(v_by_x):
        zs = sorted(set(v_by_x[gx]))
        run = [zs[0]]
        for gz in zs[1:]:
            prev = ("V", gx, run[-1])
            curr = ("V", gx, gz)
            if gz == run[-1] + 1 and edge_roles[prev] == edge_roles[curr]:
                run.append(gz)
            else:
                edges_in_run = [("V", gx, z) for z in run]
                role, normal = edge_roles[edges_in_run[0]]
                merged.append({
                    "id": assign_id(edges_in_run),
                    "orient": "V",
                    "kind": role,
                    "normal": normal,
                    "x1": gx, "z1": run[0],
                    "x2": gx, "z2": run[-1] + 1,
                    "grid_length": len(run),
                })
                run = [gz]
        edges_in_run = [("V", gx, z) for z in run]
        role, normal = edge_roles[edges_in_run[0]]
        merged.append({
            "id": assign_id(edges_in_run),
            "orient": "V",
            "kind": role,
            "normal": normal,
            "x1": gx, "z1": run[0],
            "x2": gx, "z2": run[-1] + 1,
            "grid_length": len(run),
        })

    return merged


def grid_to_block_plan(payload: dict) -> dict:
    """Validate an editor GridPlan payload, check closed exterior & integer scale,
    and convert it into a normalized composite block plan."""
    if not isinstance(payload, dict):
        raise ValueError("도면 데이터를 JSON 객체로 보내주세요.")

    grid = payload.get("grid_plan") if isinstance(payload.get("grid_plan"), dict) else payload
    raw_walls = grid.get("walls")
    raw_doors = grid.get("doors", [])
    if not isinstance(raw_walls, list) or not raw_walls:
        raise ValueError("먼저 격자 위에 외벽을 그려주세요.")
    if not isinstance(raw_doors, list):
        raise ValueError("문 목록 형식이 올바르지 않습니다.")

    height = payload.get("height", grid.get("height", 4))
    if not _is_int(height) or not HEIGHT_RANGE[0] <= height <= HEIGHT_RANGE[1]:
        raise ValueError(f"벽 높이는 {HEIGHT_RANGE[0]}~{HEIGHT_RANGE[1]} 블록 사이의 정수여야 합니다.")

    roof_type = payload.get("roof_type", grid.get("roof_type", "flat"))
    if roof_type not in ROOF_TYPES:
        raise ValueError("지붕 형태는 평지붕, 박공지붕, 지붕 없음 중 선택해주세요.")

    global_door_style = payload.get("door_style", grid.get("door_style", "auto"))
    if global_door_style not in DOOR_STYLES:
        raise ValueError("문 생성 방식이 올바르지 않습니다.")

    materials = payload.get("materials", grid.get("materials", {}))
    resolve_materials(materials)

    # 1. Collect structural unit edges from walls and confirmed doors.
    structural_edges: set[tuple[str, int, int]] = set()
    edge_preferred_id: dict[tuple[str, int, int], str] = {}
    input_walls_by_id: dict[str, tuple[str, int, int, int, int]] = {}

    for idx, raw_wall in enumerate(raw_walls, 1):
        orient, x1, z1, x2, z2 = _normalize_segment(raw_wall, f"벽 {idx}")
        wid = str(raw_wall.get("id") or f"W{idx}")
        input_walls_by_id[wid] = (orient, x1, z1, x2, z2)
        for e in _unit_edges_of_segment(orient, x1, z1, x2, z2):
            structural_edges.add(e)
            edge_preferred_id.setdefault(e, wid)

    raw_door_unit_specs: list[dict] = []
    door_unit_seen: set[tuple[str, int, int]] = set()
    unit_idx = 1
    for idx, raw_door in enumerate(raw_doors, 1):
        orient, dx1, dz1, dx2, dz2 = _normalize_segment(raw_door, f"문 {idx}")
        style = raw_door.get("style", global_door_style)
        if style not in DOOR_STYLES:
            style = global_door_style
        swing = raw_door.get("swing", "out")
        if swing not in ("out", "in"):
            swing = "out"
        for e in _unit_edges_of_segment(orient, dx1, dz1, dx2, dz2):
            if e in door_unit_seen:
                raise ValueError(f"문 {idx}의 위치가 다른 문과 겹칩니다.")
            door_unit_seen.add(e)
            structural_edges.add(e)
            if raw_door.get("wall_id"):
                edge_preferred_id.setdefault(e, str(raw_door["wall_id"]))
            eo, ex, ez = e
            raw_door_unit_specs.append({
                "id": f"D{unit_idx}",
                "orient": eo,
                "x1": ex,
                "z1": ez,
                "x2": ex + 1 if eo == "H" else ex,
                "z2": ez + 1 if eo == "V" else ez,
                "style": style,
                "swing": swing,
            })
            unit_idx += 1

    # 2. Closed exterior check via flood-fill from outside (treating outer doors as closed barriers).
    all_xs = [x for orient, x, z in structural_edges] + [
        x + 1 for orient, x, z in structural_edges if orient == "H"
    ]
    all_zs = [z for orient, x, z in structural_edges] + [
        z + 1 for orient, x, z in structural_edges if orient == "V"
    ]
    min_gx, max_gx = min(all_xs), max(all_xs)
    min_gz, max_gz = min(all_zs), max(all_zs)

    lo_x, hi_x = min_gx - 1, max_gx
    lo_z, hi_z = min_gz - 1, max_gz
    outside: set[tuple[int, int]] = {(lo_x, lo_z)}
    queue = deque([(lo_x, lo_z)])
    raw_voids = grid.get("void_cells", [])
    if isinstance(raw_voids, list):
        for item in raw_voids:
            if (
                isinstance(item, (list, tuple))
                and len(item) == 2
                and _is_int(item[0])
                and _is_int(item[1])
                and lo_x <= item[0] <= hi_x
                and lo_z <= item[1] <= hi_z
            ):
                pt = (item[0], item[1])
                if pt not in outside:
                    outside.add(pt)
                    queue.append(pt)
    while queue:
        cx, cz = queue.popleft()
        if cx - 1 >= lo_x and ("V", cx, cz) not in structural_edges and (cx - 1, cz) not in outside:
            outside.add((cx - 1, cz))
            queue.append((cx - 1, cz))
        if cx + 1 <= hi_x and ("V", cx + 1, cz) not in structural_edges and (cx + 1, cz) not in outside:
            outside.add((cx + 1, cz))
            queue.append((cx + 1, cz))
        if cz - 1 >= lo_z and ("H", cx, cz) not in structural_edges and (cx, cz - 1) not in outside:
            outside.add((cx, cz - 1))
            queue.append((cx, cz - 1))
        if cz + 1 <= hi_z and ("H", cx, cz + 1) not in structural_edges and (cx, cz + 1) not in outside:
            outside.add((cx, cz + 1))
            queue.append((cx, cz + 1))

    inside_cells = [
        (cx, cz)
        for cx in range(min_gx, max_gx)
        for cz in range(min_gz, max_gz)
        if (cx, cz) not in outside
    ]
    if not inside_cells:
        raise ValueError("외곽 벽이 닫혀 있지 않습니다. 끊어진 외벽을 연결하거나 문으로 지정해주세요.")
    inside_set = set(inside_cells)

    edge_roles: dict[tuple[str, int, int], tuple[str, str]] = {}
    for edge in structural_edges:
        orient, gx, gz = edge
        if orient == "H":
            north_in = (gx, gz - 1) in inside_set
            south_in = (gx, gz) in inside_set
            if not north_in and not south_in:
                raise ValueError("닫히지 않은 외벽 또는 확인되지 않은 틈이 있습니다. 외곽이 완전히 닫히도록 확인해주세요.")
            if north_in and south_in:
                edge_roles[edge] = ("inner", "south")
            elif south_in:
                edge_roles[edge] = ("outer", "north")
            else:
                edge_roles[edge] = ("outer", "south")
        else:
            west_in = (gx - 1, gz) in inside_set
            east_in = (gx, gz) in inside_set
            if not west_in and not east_in:
                raise ValueError("닫히지 않은 외벽 또는 확인되지 않은 틈이 있습니다. 외곽이 완전히 닫히도록 확인해주세요.")
            if west_in and east_in:
                edge_roles[edge] = ("inner", "east")
            elif east_in:
                edge_roles[edge] = ("outer", "west")
            else:
                edge_roles[edge] = ("outer", "east")

    # 3. Merge collinear contiguous edges into canonical straight walls (including doors in wall length!).
    canonical_walls = _merge_canonical_walls(structural_edges, edge_roles, edge_preferred_id)
    walls_by_id = {w["id"]: w for w in canonical_walls}

    # Link every unit door (1 grid cell each) to its enclosing canonical wall.
    parsed_doors: list[dict] = []
    for idx, dspec in enumerate(raw_door_unit_specs, 1):
        dseg = (dspec["orient"], dspec["x1"], dspec["z1"], dspec["x2"], dspec["z2"])
        parent = next(
            (
                w for w in canonical_walls
                if _segment_contains((w["orient"], w["x1"], w["z1"], w["x2"], w["z2"]), dseg)
            ),
            None,
        )
        if parent is None:
            raise ValueError(f"문 {idx}이(가) 하나의 직선 벽 구간 안에 놓여 있지 않습니다.")
        span = (dspec["x2"] - dspec["x1"]) if dspec["orient"] == "H" else (dspec["z2"] - dspec["z1"])
        offset = (dspec["x1"] - parent["x1"]) if dspec["orient"] == "H" else (dspec["z1"] - parent["z1"])
        parsed_doors.append({
            **dspec,
            "wall_id": parent["id"],
            "offset": offset,
            "span": span,
        })

    # 4. Validate reference wall & exact integer scale (no rounding!).
    scale_spec = grid.get("scale")
    if not isinstance(scale_spec, dict):
        raise ValueError("기준 벽과 실제 길이(축척)를 지정해주세요.")

    ref_wall_id = str(scale_spec.get("wall_id") or "")
    block_length = scale_spec.get("block_length")
    ref_wall = walls_by_id.get(ref_wall_id)
    if ref_wall is None and ref_wall_id in input_walls_by_id:
        in_seg = input_walls_by_id[ref_wall_id]
        ref_wall = next(
            (
                w for w in canonical_walls
                if _segment_contains((w["orient"], w["x1"], w["z1"], w["x2"], w["z2"]), in_seg)
            ),
            None,
        )

    if ref_wall is not None:
        grid_length = ref_wall["grid_length"]
        resolved_wall_id = ref_wall["id"]
    else:
        grid_length = scale_spec.get("grid_length")
        if not _is_int(grid_length) or grid_length <= 0:
            raise ValueError("유효한 기준 벽을 선택해주세요.")
        resolved_wall_id = ref_wall_id

    if not _is_int(block_length) or block_length <= 0:
        raise ValueError("기준 벽의 실제 길이는 1 이상의 정수 블록이어야 합니다.")
    if block_length % grid_length != 0:
        raise ValueError(
            f"기준 벽({grid_length}칸)에 {block_length}블록을 적용하면 1칸당 "
            f"{block_length / grid_length:.2f}블록이 되어 정수로 나누어떨어지지 않습니다. "
            f"자동 반올림하지 않으므로 {grid_length}의 배수로 숫자를 수정하거나 다른 기준 벽을 선택해주세요."
        )
    blocks_per_cell = block_length // grid_length

    # 5. Normalize origin & scale walls, doors, and enclosed cells.
    origin_gx = min(cx for cx, _ in inside_cells)
    origin_gz = min(cz for _, cz in inside_cells)
    grid_w = max(cx for cx, _ in inside_cells) - origin_gx + 1
    grid_d = max(cz for _, cz in inside_cells) - origin_gz + 1

    width = grid_w * blocks_per_cell
    depth = grid_d * blocks_per_cell
    lo_s, hi_s = COMPOSITE_SIZE_RANGE
    if not (lo_s <= width <= hi_s and lo_s <= depth <= hi_s):
        raise ValueError(
            f"축척 적용 후 전체 건축 크기({width}×{depth}블록)는 "
            f"가로·세로 각각 {lo_s}~{hi_s}블록 범위 안이어야 합니다."
        )

    is_rectangle = len(inside_cells) == grid_w * grid_d
    if roof_type == "gable" and not is_rectangle:
        raise ValueError("박공지붕은 직사각형 외곽 도면에서만 지원됩니다. ㄴ자 등 복합 도면은 평지붕 또는 지붕 없음을 선택해주세요.")

    norm_inside = sorted([cx - origin_gx, cz - origin_gz] for cx, cz in inside_cells)
    norm_inner_edges = [
        [orient, gx - origin_gx, gz - origin_gz]
        for (orient, gx, gz), (role, _) in sorted(edge_roles.items())
        if role == "inner"
    ]

    opposite = {"north": "south", "south": "north", "west": "east", "east": "west"}
    s = blocks_per_cell
    scaled_doors = []
    for door in parsed_doors:
        orient = door["orient"]
        nx1 = door["x1"] - origin_gx
        nz1 = door["z1"] - origin_gz
        role, normal = edge_roles[(orient, door["x1"], door["z1"])]
        facing = normal if door["swing"] == "out" else opposite[normal]
        door_w = door["span"] * s
        if orient == "H":
            bz = nz1 * s - 1 if (role == "outer" and normal == "south") else nz1 * s
            scaled_doors.append({
                "id": door["id"],
                "wall_id": door["wall_id"],
                "wall_kind": role,
                "orient": "H",
                "x": nx1 * s,
                "z": bz,
                "offset_blocks": door["offset"] * s,
                "width": door_w,
                "facing": facing,
                "style": door["style"],
            })
        else:
            bx = nx1 * s - 1 if (role == "outer" and normal == "east") else nx1 * s
            scaled_doors.append({
                "id": door["id"],
                "wall_id": door["wall_id"],
                "wall_kind": role,
                "orient": "V",
                "x": bx,
                "z": nz1 * s,
                "offset_blocks": door["offset"] * s,
                "width": door_w,
                "facing": facing,
                "style": door["style"],
            })

    scaled_walls = []
    for wall in canonical_walls:
        orient = wall["orient"]
        nx1, nz1 = wall["x1"] - origin_gx, wall["z1"] - origin_gz
        nx2, nz2 = wall["x2"] - origin_gx, wall["z2"] - origin_gz
        role, normal = wall["kind"], wall["normal"]
        if orient == "H":
            bz = nz1 * s - 1 if (role == "outer" and normal == "south") else nz1 * s
            scaled_walls.append({
                "id": wall["id"],
                "kind": role,
                "orient": "H",
                "x1": nx1 * s, "z1": bz,
                "x2": nx2 * s - 1, "z2": bz,
                "grid_length": wall["grid_length"],
                "block_length": (nx2 - nx1) * s,
            })
        else:
            bx = nx1 * s - 1 if (role == "outer" and normal == "east") else nx1 * s
            scaled_walls.append({
                "id": wall["id"],
                "kind": role,
                "orient": "V",
                "x1": bx, "z1": nz1 * s,
                "x2": bx, "z2": nz2 * s - 1,
                "grid_length": wall["grid_length"],
                "block_length": (nz2 - nz1) * s,
            })

    return {
        "composite": True,
        "is_rectangle": is_rectangle,
        "width": width,
        "depth": depth,
        "height": height,
        "roof_type": roof_type,
        "door_style": global_door_style,
        "materials": materials,
        "scale": {
            "wall_id": resolved_wall_id,
            "grid_length": grid_length,
            "block_length": block_length,
            "blocks_per_cell": blocks_per_cell,
        },
        "grid_size": [grid_w, grid_d],
        "inside_cells": norm_inside,
        "inner_edges": norm_inner_edges,
        "walls": scaled_walls,
        "doors": scaled_doors,
    }


def validate_composite_plan(plan: dict) -> dict:
    """Ensure plan is a validated composite block plan (converting grid_plan if needed)."""
    if not isinstance(plan, dict):
        raise ValueError("건축 설정을 JSON 객체로 보내주세요.")
    if "grid_plan" in plan or ("inside_cells" not in plan and "scale" in plan):
        return grid_to_block_plan(plan)

    for key, label, (lo, hi) in (
        ("width", "가로 길이", COMPOSITE_SIZE_RANGE),
        ("depth", "세로 길이", COMPOSITE_SIZE_RANGE),
        ("height", "벽 높이", HEIGHT_RANGE),
    ):
        val = plan.get(key)
        if not _is_int(val) or not lo <= val <= hi:
            raise ValueError(f"{label}는 {lo}~{hi} 사이의 정수여야 합니다.")

    roof_type = plan.get("roof_type", "flat")
    if roof_type not in ROOF_TYPES:
        raise ValueError("지붕 형태는 평지붕, 박공지붕, 지붕 없음 중 선택해주세요.")
    resolve_materials(plan.get("materials", {}))

    scale = plan.get("scale") or {}
    s = scale.get("blocks_per_cell", 1)
    if not _is_int(s) or s < 1:
        raise ValueError("축척(blocks_per_cell)은 1 이상의 정수여야 합니다.")

    inside_cells = plan.get("inside_cells")
    if not isinstance(inside_cells, list) or not inside_cells:
        raise ValueError("내부 바닥 영역(inside_cells) 정보가 비어 있습니다.")
    return plan


def build_composite_blocks(plan: dict):
    """Yield ((x, y, z), block_state) for a validated composite FloorPlan."""
    resolved = validate_composite_plan(plan)
    materials = resolve_materials(resolved.get("materials", {}))
    floor_mat, wall_mat, corner_mat, roof_mat, door_mat = (
        f"minecraft:{materials[part]}" for part in ("floor", "wall", "corner", "roof", "door")
    )
    roof_type = resolved.get("roof_type", "flat")
    slab = roof_mat + "[type=bottom]"
    stairs = roof_mat.removesuffix("_slab") + "_stairs"

    w, d, h = resolved["width"], resolved["depth"], resolved["height"]
    s = resolved["scale"]["blocks_per_cell"]

    # 1. Expand enclosed grid cells into block floor footprint F.
    floor_set: set[tuple[int, int]] = set()
    for cx, cz in resolved["inside_cells"]:
        for bx in range(cx * s, (cx + 1) * s):
            for bz in range(cz * s, (cz + 1) * s):
                floor_set.add((bx, bz))

    is_rectangle = len(floor_set) == w * d
    if roof_type == "gable" and not is_rectangle:
        raise ValueError("박공지붕은 직사각형 외곽 도면에서만 지원됩니다.")

    # 2. Exterior wall cells: 8-neighborhood boundary inside floor_set (seals concave corners!).
    outer_wall_cells: set[tuple[int, int]] = set()
    corner_cells: set[tuple[int, int]] = set()
    for bx, bz in floor_set:
        card_x_out = (bx - 1, bz) not in floor_set or (bx + 1, bz) not in floor_set
        card_z_out = (bx, bz - 1) not in floor_set or (bx, bz + 1) not in floor_set
        diag_out = any(
            (bx + dx, bz + dz) not in floor_set
            for dx in (-1, 1) for dz in (-1, 1)
        )
        if card_x_out or card_z_out or diag_out:
            outer_wall_cells.add((bx, bz))
            if (card_x_out and card_z_out) or (diag_out and not card_x_out and not card_z_out):
                corner_cells.add((bx, bz))

    # 3. Interior wall cells + perpendicular interior corner bridges.
    inner_edge_set = {(orient, gx, gz) for orient, gx, gz in resolved.get("inner_edges", [])}
    inner_wall_cells: set[tuple[int, int]] = set()
    for orient, gx, gz in inner_edge_set:
        if orient == "H":
            bz = gz * s
            for bx in range(gx * s, (gx + 1) * s):
                if (bx, bz) in floor_set:
                    inner_wall_cells.add((bx, bz))
        else:
            bx = gx * s
            for bz in range(gz * s, (gz + 1) * s):
                if (bx, bz) in floor_set:
                    inner_wall_cells.add((bx, bz))

    candidate_vertices = {
        (gx + 1, gz) for orient, gx, gz in inner_edge_set if orient == "H"
    }
    for vx, vz in candidate_vertices:
        if ("H", vx - 1, vz) in inner_edge_set and ("V", vx, vz - 1) in inner_edge_set:
            pt = (vx * s, vz * s)
            if pt in floor_set:
                inner_wall_cells.add(pt)

    all_wall_cells = outer_wall_cells | inner_wall_cells

    # 4. Compute door placements (centered single/double vanilla doors, or open passage if requested).
    open_air_cells: set[tuple[int, int]] = set()
    door_block_states: dict[tuple[int, int], tuple[str, str]] = {}

    for door in resolved.get("doors", []):
        orient = door["orient"]
        span_blocks = door.get("width", 1)
        facing = door["facing"]
        style = door.get("style", resolved.get("door_style", "auto"))

        if orient == "H":
            cells = [(door["x"] + i, door["z"]) for i in range(span_blocks)]
        else:
            cells = [(door["x"], door["z"] + i) for i in range(span_blocks)]

        if len(cells) > 1:
            trimmed = [c for c in cells if c not in corner_cells]
            if trimmed:
                cells = trimmed

        n = len(cells)
        if style == "open":
            open_air_cells.update(cells)
        elif n == 1 or style == "single":
            mid = (n - 1) // 2
            door_block_states[cells[mid]] = (facing, "left")
        elif style == "double" or n % 2 == 0:
            mid = (n - 2) // 2
            h1, h2 = _double_door_hinges(facing)
            door_block_states[cells[mid]] = (facing, h1)
            door_block_states[cells[mid + 1]] = (facing, h2)
        else:
            mid = (n - 1) // 2
            door_block_states[cells[mid]] = (facing, "left")

    # When scale == 1, pair adjacent 1-block doors along the same wall into mirrored double doors.
    if s == 1 and resolved.get("door_style", "auto") != "single":
        paired: set[tuple[int, int]] = set()
        for bx, bz in sorted(door_block_states):
            if (bx, bz) in paired:
                continue
            d_facing, _ = door_block_states[(bx, bz)]
            neighbor = (bx + 1, bz) if d_facing in ("north", "south") else (bx, bz + 1)
            if neighbor in door_block_states and neighbor not in paired and door_block_states[neighbor][0] == d_facing:
                h1, h2 = _double_door_hinges(d_facing)
                door_block_states[(bx, bz)] = (d_facing, h1)
                door_block_states[neighbor] = (d_facing, h2)
                paired.add((bx, bz))
                paired.add(neighbor)

    # 5. Yield floor, roof, walls, and doors in deterministic order.
    for bx, bz in sorted(floor_set):
        yield (bx, 0, bz), floor_mat

        if roof_type == "flat":
            yield (bx, h + 1, bz), slab
        elif roof_type == "gable":
            rise = min(bx, w - 1 - bx)
            r_facing = "east" if bx * 2 < w - 1 else "west"
            state = slab if bx * 2 == w - 1 else (
                f"{stairs}[facing={r_facing},half=bottom,shape=straight,waterlogged=false]"
            )
            yield (bx, h + 1 + rise, bz), state
            if bz in (0, d - 1):
                for y in range(h + 1, h + 1 + rise):
                    yield (bx, y, bz), wall_mat

        if (bx, bz) not in all_wall_cells:
            continue

        is_corner = (bx, bz) in corner_cells and (bx, bz) not in door_block_states and (bx, bz) not in open_air_cells
        for y in range(1, h + 1):
            if (bx, bz) in open_air_cells and y <= DOOR_HEIGHT:
                continue
            if (bx, bz) in door_block_states and y <= DOOR_HEIGHT:
                d_facing, hinge = door_block_states[(bx, bz)]
                half = "lower" if y == 1 else "upper"
                yield (bx, y, bz), (
                    f"{door_mat}[facing={d_facing},half={half},"
                    f"hinge={hinge},open=false,powered=false]"
                )
            else:
                yield (bx, y, bz), corner_mat if is_corner else wall_mat
