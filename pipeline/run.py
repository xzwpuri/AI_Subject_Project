"""End-to-end: image -> OCR + walls -> FloorPlan -> .schem (+ debug images).

CLI: python -m pipeline.run samples/plan_12x8.png [height]
"""
import json
import os
import sys
import time

import cv2
import numpy as np

from builder.build_house import build_blocks, build_house
from builder.materials import WINDOW_GLASS
from pipeline.match import DEFAULT_HEIGHT, to_floorplan
from pipeline.ocr import run_ocr
from pipeline.walls import deskew, find_rectangle, preprocess


def draw_debug(image, ocr_items, info, assigned):
    vis = image.copy()
    for o, c, a, b in info["segments"]:
        p1, p2 = ((int(a), int(c)), (int(b), int(c))) if o == "H" else ((int(c), int(a)), (int(c), int(b)))
        cv2.line(vis, p1, p2, (200, 200, 0), 1)
    r = info["rect"]
    cv2.rectangle(vis, (int(r["left"]), int(r["top"])), (int(r["right"]), int(r["bottom"])), (0, 180, 0), 2)
    for d in info["doors"]:
        side, t = d["side"], d["pos_ratio"]
        if side in ("top", "bottom"):
            x = r["left"] + t * (r["right"] - r["left"])
            y = r[side]
        else:
            y = r["top"] + t * (r["bottom"] - r["top"])
            x = r[side]
        cv2.circle(vis, (int(x), int(y)), 14, (0, 0, 255), 3)
    for it in ocr_items:
        x1, y1, x2, y2 = it["bbox"]
        cv2.rectangle(vis, (x1, y1), (x2, y2), (255, 0, 0), 2)
    for axis, it in assigned.items():
        x1, y1, x2, y2 = it["bbox"]
        cv2.putText(vis, f"{axis}={it['value']}", (x1, max(15, y1 - 8)),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 0, 0), 2)
    return vis


TOPVIEW_CELL = 24


def draw_topview(plan, cell=TOPVIEW_CELL, *, blocks=None):
    w, d = plan["width"], plan["depth"]
    img = np.full((d * cell + 2, w * cell + 2, 3), 245, np.uint8)
    ground_wall = {}
    floor_cells = set()
    lintel_cells = set()
    windows = set()
    glass_states = {f"minecraft:{block}" for block in WINDOW_GLASS}
    if blocks is None:
        blocks = list(build_blocks(plan))
    else:
        blocks = list(blocks)
    for (x, y, z), state in blocks:
        if y == 0:
            floor_cells.add((x, z))
        elif y == 1:
            ground_wall[x, z] = state
        elif y > 2:
            lintel_cells.add((x, z))
        if state.partition("[")[0] in glass_states:
            windows.add((x, z))
    is_composite = bool(plan.get("composite"))
    open_door_cells = set()
    if is_composite:
        for dr in plan.get("doors", []):
            span = dr.get("width", 1)
            if dr.get("orient") == "H":
                open_door_cells.update((dr["x"] + i, dr["z"]) for i in range(span))
            else:
                open_door_cells.update((dr["x"], dr["z"] + i) for i in range(span))
    directions = {"north": (0, -1), "south": (0, 1), "west": (-1, 0), "east": (1, 0)}
    for x in range(w):
        for z in range(d):
            if is_composite and (x, z) not in floor_cells:
                cv2.rectangle(img, (x * cell + 1, z * cell + 1), ((x + 1) * cell, (z + 1) * cell), (38, 38, 38), -1)
                cv2.rectangle(img, (x * cell + 1, z * cell + 1), ((x + 1) * cell, (z + 1) * cell), (55, 55, 55), 1)
                continue
            state = ground_wall.get((x, z), "")
            door = "_door[" in state
            open_passage = is_composite and not state and ((x, z) in open_door_cells or (x, z) in lintel_cells)
            color = (40, 60, 200) if (door or open_passage) else (60, 110, 160) if state else (170, 170, 170)
            if (x, z) in windows:
                color = (225, 150, 50)
            cv2.rectangle(img, (x * cell + 1, z * cell + 1), ((x + 1) * cell, (z + 1) * cell), color, -1)
            cv2.rectangle(img, (x * cell + 1, z * cell + 1), ((x + 1) * cell, (z + 1) * cell), (90, 90, 90), 1)
            if door:
                facing = state.split("facing=", 1)[1].split(",", 1)[0]
                dx, dz = directions[facing]
                cx, cz = x * cell + cell // 2, z * cell + cell // 2
                reach = cell // 3
                cv2.arrowedLine(img, (cx - dx * reach, cz - dz * reach),
                                (cx + dx * reach, cz + dz * reach), (255, 255, 255), 2, tipLength=0.35)
    return img


def analyze(image_bgr, height=DEFAULT_HEIGHT, *, review=False):
    """Recognize a floor plan without creating files."""
    if image_bgr is None or image_bgr.size == 0:
        raise ValueError("이미지 파일을 읽을 수 없습니다.")
    image_bgr, angle = deskew(image_bgr)
    ocr_items = run_ocr(image_bgr)
    binary = preprocess(image_bgr, ocr_items)
    info = find_rectangle(binary)
    fp = to_floorplan(info["rect"], info["doors"], ocr_items, height=height, review=review)
    return {
        "plan": fp["plan"],
        "warnings": fp["warnings"],
        "ocr": ocr_items,
        "doors_px": info["doors"],
        "deskew_deg": angle,
        "debug": draw_debug(image_bgr, ocr_items, info, fp["assigned"]),
        "binary": binary,
    }


def process(image_bgr, out_dir="output", name=None, height=DEFAULT_HEIGHT):
    name = name or f"house_{int(time.time())}"
    result = analyze(image_bgr, height)
    plan = result["plan"]
    schem_path = build_house(plan, out_dir, name)
    cv2.imwrite(os.path.join(out_dir, f"{name}_debug.png"), result["debug"])
    cv2.imwrite(os.path.join(out_dir, f"{name}_binary.png"), result["binary"])
    cv2.imwrite(os.path.join(out_dir, f"{name}_top.png"), draw_topview(plan))
    with open(os.path.join(out_dir, f"{name}.json"), "w") as f:
        json.dump(plan, f, indent=2)

    return {
        key: result[key] for key in ("plan", "ocr", "doors_px", "deskew_deg")
    } | {"name": name, "schem": schem_path}


if __name__ == "__main__":
    path = sys.argv[1]
    h = int(sys.argv[2]) if len(sys.argv) > 2 else DEFAULT_HEIGHT
    img = cv2.imread(path)
    stem = os.path.splitext(os.path.basename(path))[0]
    res = process(img, name=stem, height=h)
    p = res["plan"]
    print(f"{path}: {p['width']}x{p['depth']}x{p['height']}, doors={p['doors']} -> {res['schem']}")
