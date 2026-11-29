"""[동욱] 도면 이미지에서 치수 숫자를 읽는다."""

IS_STUB = True  # TODO: 동욱이 실제 PaddleOCR 코드를 넣으면 False로 바꾸기

# TODO(팀 합의 필요): 현재 스텁은 mm 단위(10000.0, 8000.0)를 반환하지만
# 기획서 촬영 안내는 블록 수(예: 12, 8)를 종이에 쓰라고 한다.
# coords.py의 / 1000 변환 공식도 단위에 따라 바뀌어야 함.
# 1번 담당자와 단위를 블록 수로 쓸지 mm로 쓸지 확정 필요.


def read_dimensions(image_path: str) -> list[dict]:
    """
    입력: 이미지 파일 경로
    출력: [{"value": 3600.0, "box": [x, y, w, h], "confidence": 0.97}, ...]
          value는 mm 단위 숫자, box는 숫자가 있는 픽셀 위치
    """
    # TODO(동욱): PaddleOCR 결과로 바꾸기
    return [
        {"value": 10000.0, "box": [300, 40, 80, 30], "confidence": 0.95},  # 위쪽 가로 10m
        {"value": 8000.0, "box": [20, 250, 30, 80], "confidence": 0.91},   # 왼쪽 세로 8m
    ]
