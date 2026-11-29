"""Web service: upload floor plan image -> Minecraft .schem.

Run: .venv/bin/python app.py  ->  http://127.0.0.1:8000
Other port: PORT=8080 .venv/bin/python app.py
"""
import base64
import json
import os
import uuid
from collections import Counter
from pathlib import Path

import cv2
import numpy as np
from flask import Flask, abort, jsonify, render_template, request, send_from_directory

from builder.build_house import build_blocks, build_house
from builder.geometry import (
    DEFAULT_WINDOW_BOTTOM_Y,
    HEIGHT_RANGE,
    MIN_WINDOW_BOTTOM_Y,
    MIN_WINDOW_WALL_HEIGHT,
    SIZE_RANGE,
)
from builder.materials import (
    BLOCKS, DEFAULT_WINDOW_GLASS, GLASS_BLOCKS, GLASS_PANES, OPTIONS, PARTS, PRESETS, WINDOW_GLASS,
)
from pipeline.match import DEFAULT_HEIGHT
from pipeline.ocr import detector_directory, run_ocr
from pipeline.run import TOPVIEW_CELL, analyze, draw_topview, process

OUT_DIR = os.path.abspath("output")
app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 15 * 1024 * 1024


@app.get("/")
def index():
    example = Path(app.root_path) / "samples" / "floorplan_12x8.json"
    return render_template(
        "index.html", example=json.loads(example.read_text(encoding="utf-8")),
        size_range=SIZE_RANGE, height_range=HEIGHT_RANGE,
        topview_cell=TOPVIEW_CELL, min_window_height=MIN_WINDOW_WALL_HEIGHT,
        default_window_bottom_y=DEFAULT_WINDOW_BOTTOM_Y, min_window_bottom_y=MIN_WINDOW_BOTTOM_Y,
        window_glass=WINDOW_GLASS, default_window_glass=DEFAULT_WINDOW_GLASS,
        glass_groups={"유리 블록": GLASS_BLOCKS, "유리판": GLASS_PANES},
        blocks=BLOCKS, material_options=OPTIONS, material_parts=PARTS, presets=PRESETS,
    )


def uploaded_image():
    upload = request.files.get("image")
    if not upload:
        raise ValueError("이미지를 업로드해주세요.")
    data = np.frombuffer(upload.read(), np.uint8)
    image = cv2.imdecode(data, cv2.IMREAD_COLOR) if data.size else None
    if image is None:
        raise ValueError("이미지 파일을 읽을 수 없습니다.")
    return image


@app.post("/api/ocr/dimensions")
def dimension_ocr():
    try:
        image = uploaded_image()
    except ValueError as error:
        return jsonify(error=str(error)), 400
    try:
        items = run_ocr(image)
    except (ImportError, RuntimeError, ValueError):
        app.logger.exception("Dimension OCR failed")
        return jsonify(error="치수 OCR 모델을 실행할 수 없습니다. 모델 설치와 경로를 확인해주세요."), 503
    return jsonify(items=items, detector_source="configured" if detector_directory() else "pretrained")


@app.post("/api/analyze")
def analyze_upload():
    try:
        image = uploaded_image()
    except ValueError as error:
        return jsonify(error=str(error)), 400
    try:
        result = analyze(image, review=True)
    except ValueError as error:
        return jsonify(error=str(error)), 422
    except (ImportError, RuntimeError):
        app.logger.exception("Image recognition failed")
        return jsonify(error="인식 엔진을 실행할 수 없습니다. 설치 상태를 확인하거나 예제에서 직접 입력해주세요."), 503

    name = f"house_{uuid.uuid4().hex}"
    os.makedirs(OUT_DIR, exist_ok=True)
    cv2.imwrite(os.path.join(OUT_DIR, f"{name}_debug.png"), result["debug"])
    return jsonify(
        plan=result["plan"],
        warnings=result["warnings"],
        files={"debug": f"/files/{name}_debug.png"},
    )


@app.post("/api/preview")
def preview():
    plan = request.get_json(silent=True)
    try:
        placements = list(build_blocks(plan))
    except ValueError as error:
        return jsonify(error=str(error)), 422
    _, png = cv2.imencode(".png", draw_topview(plan, blocks=placements))
    top = base64.b64encode(png).decode("ascii")
    blocks = [[x, y, z, state] for (x, y, z), state in placements]
    counts = Counter(
        state.removeprefix("minecraft:").split("[", 1)[0]
        for _, state in placements if "half=upper" not in state
    )
    return jsonify(plan=plan, blocks=blocks, top=f"data:image/png;base64,{top}", material_counts=counts)


@app.post("/api/generate")
def generate():
    plan = request.get_json(silent=True)
    name = f"house_{uuid.uuid4().hex}"
    try:
        build_house(plan, OUT_DIR, name)
    except ValueError as error:
        return jsonify(error=str(error)), 422
    return jsonify(files={"schem": f"/files/{name}.schem"})


@app.post("/api/convert")
def convert():
    try:
        img = uploaded_image()
    except ValueError as error:
        return jsonify(error=str(error)), 400
    try:
        height = int(request.form.get("height") or DEFAULT_HEIGHT)
    except ValueError:
        height = DEFAULT_HEIGHT
    height = min(max(height, HEIGHT_RANGE[0]), HEIGHT_RANGE[1])

    name = "house_" + uuid.uuid4().hex
    try:
        res = process(img, out_dir=OUT_DIR, name=name, height=height)
    except ValueError as e:
        return jsonify(error=str(e)), 422

    blocks = [[x, y, z, b] for (x, y, z), b in build_blocks(res["plan"])]
    return jsonify(
        plan=res["plan"],
        ocr=[{"value": o["value"], "conf": round(o["conf"], 3)} for o in res["ocr"]],
        deskew_deg=round(res["deskew_deg"], 2),
        blocks=blocks,
        files={
            "schem": f"/files/{name}.schem",
            "debug": f"/files/{name}_debug.png",
            "top": f"/files/{name}_top.png",
        },
    )


@app.get("/files/<path:fname>")
def files(fname):
    if not fname.startswith("house_"):
        abort(404)
    return send_from_directory(OUT_DIR, fname, as_attachment=fname.endswith(".schem"))


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8000"))
    print(f"Open http://localhost:{port}")
    app.run(host="127.0.0.1", port=port, debug=False)
