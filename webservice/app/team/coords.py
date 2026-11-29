"""[승준] 치수 + 선 → 마인크래프트 블록 좌표로 바꾼다."""

IS_STUB = True  # TODO: 승준이 실제 숫자-벽 매칭 코드를 넣으면 False로 바꾸기


def to_coords(dimensions: list[dict], lines: dict, scale: float = 1.0) -> dict:
    """
    입력:
      dimensions: [{"value": 10000.0, "box": [x, y, w, h]}, ...]  (사용자가 고친 값 반영됨)
      lines:      analyze_lines()의 출력
      scale:      1m 당 블록 수
    출력 (블록 단위, X=가로, Z=세로. 높이 Y는 build_schem에서 처리):
      {"width": 10, "depth": 8,
       "walls": [[x1, z1, x2, z2], ...],
       "doors": [[x1, z1, x2, z2], ...]}
    """
    # TODO(승준): 숫자-벽 매칭으로 바꾸기. 지금은 '픽셀 → 블록' 비율을 한 번만 구해서 전부 곱한다.
    walls = lines["walls"]
    xs = [p for w in walls for p in (w[0], w[2])]
    ys = [p for w in walls for p in (w[1], w[3])]
    px_w, px_h = max(xs) - min(xs), max(ys) - min(ys)

    values = sorted((d["value"] for d in dimensions), reverse=True)
    real_w = values[0] / 1000 if values else px_w / 60          # m
    real_h = values[1] / 1000 if len(values) > 1 else real_w * px_h / max(px_w, 1)

    width = max(1, round(real_w * scale))
    depth = max(1, round(real_h * scale))
    fx, fz = width / max(px_w, 1), depth / max(px_h, 1)

    def conv(seg):
        x1, y1, x2, y2 = seg
        return [round((x1 - min(xs)) * fx), round((y1 - min(ys)) * fz),
                round((x2 - min(xs)) * fx), round((y2 - min(ys)) * fz)]

    return {"width": width, "depth": depth,
            "walls": [conv(w) for w in walls],
            "doors": [conv(d) for d in lines.get("doors", [])]}
