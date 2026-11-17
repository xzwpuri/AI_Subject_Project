"""Web service: upload floor plan image -> Minecraft .schem.

Run: .venv/bin/python app.py  ->  http://127.0.0.1:8000
Other port: PORT=8080 .venv/bin/python app.py
"""
import os
import uuid

import cv2
import numpy as np
from flask import Flask, abort, jsonify, render_template, request, send_from_directory

from builder.build_house import build_blocks
from pipeline.match import DEFAULT_HEIGHT
from pipeline.run import process

OUT_DIR = os.path.abspath("output")
app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 15 * 1024 * 1024


@app.get("/")
def index():
    return render_template("index.html")


@app.post("/api/convert")
def convert():
    f = request.files.get("image")
    if not f:
        return jsonify(error="이미지를 업로드해주세요."), 400
    data = np.frombuffer(f.read(), np.uint8)
    img = cv2.imdecode(data, cv2.IMREAD_COLOR)
    if img is None:
        return jsonify(error="이미지 파일을 읽을 수 없습니다."), 400
    try:
        height = int(request.form.get("height") or DEFAULT_HEIGHT)
    except ValueError:
        height = DEFAULT_HEIGHT
    height = min(max(height, 2), 20)

    name = "house_" + uuid.uuid4().hex[:8]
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
    print("Loading OCR models...")
    from pipeline.ocr import _engine
    _engine()
    port = int(os.environ.get("PORT", "8000"))
    print(f"Open http://localhost:{port}")
    app.run(host="127.0.0.1", port=port, debug=False)
