"""End-to-end: image -> OCR + walls -> FloorPlan -> .schem (+ debug images).

CLI: python -m pipeline.run samples/plan_12x8.png [height]
"""
import json
import os
import sys
import time

import cv2
import numpy as np

from builder.build_house import build_house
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


def draw_topview(plan, cell=24):
    w, d = plan["width"], plan["depth"]
    img = np.full((d * cell + 2, w * cell + 2, 3), 245, np.uint8)
    doors = {(dr["x"], dr["z"]) for dr in plan["doors"]}
    for x in range(w):
        for z in range(d):
            edge = x in (0, w - 1) or z in (0, d - 1)
            color = (60, 110, 160) if edge else (170, 170, 170)
            if (x, z) in doors:
                color = (40, 60, 200)
            cv2.rectangle(img, (x * cell + 1, z * cell + 1), ((x + 1) * cell, (z + 1) * cell), color, -1)
            cv2.rectangle(img, (x * cell + 1, z * cell + 1), ((x + 1) * cell, (z + 1) * cell), (90, 90, 90), 1)
    return img


def process(image_bgr, out_dir="output", name=None, height=DEFAULT_HEIGHT):
    name = name or f"house_{int(time.time())}"
    os.makedirs(out_dir, exist_ok=True)

    image_bgr, angle = deskew(image_bgr)
    ocr_items = run_ocr(image_bgr)
    binary = preprocess(image_bgr, ocr_items)
    info = find_rectangle(binary)
    fp = to_floorplan(info["rect"], info["doors"], ocr_items, height=height)
    plan = fp["plan"]

    schem_path = build_house(plan, out_dir, name)
    cv2.imwrite(os.path.join(out_dir, f"{name}_debug.png"), draw_debug(image_bgr, ocr_items, info, fp["assigned"]))
    cv2.imwrite(os.path.join(out_dir, f"{name}_binary.png"), binary)
    cv2.imwrite(os.path.join(out_dir, f"{name}_top.png"), draw_topview(plan))
    with open(os.path.join(out_dir, f"{name}.json"), "w") as f:
        json.dump(plan, f, indent=2)

    return {
        "name": name,
        "plan": plan,
        "ocr": ocr_items,
        "doors_px": info["doors"],
        "schem": schem_path,
        "deskew_deg": angle,
    }


if __name__ == "__main__":
    path = sys.argv[1]
    h = int(sys.argv[2]) if len(sys.argv) > 2 else DEFAULT_HEIGHT
    img = cv2.imread(path)
    stem = os.path.splitext(os.path.basename(path))[0]
    res = process(img, name=stem, height=h)
    p = res["plan"]
    print(f"{path}: {p['width']}x{p['depth']}x{p['height']}, doors={p['doors']} -> {res['schem']}")
