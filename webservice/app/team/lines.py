"""[승준] 도면 이미지에서 벽·문 선을 찾는다."""

IS_STUB = True  # TODO: 승준이 실제 Canny + HoughLinesP 코드를 넣으면 False로 바꾸기


def analyze_lines(image_path: str) -> dict:
    """
    입력: 이미지 파일 경로
    출력: {"walls": [[x1, y1, x2, y2], ...], "doors": [[x1, y1, x2, y2], ...]}  (픽셀)
    """
    # TODO(승준): Canny + HoughLinesP 결과로 바꾸기
    return {
        "walls": [[60, 80, 660, 80], [660, 80, 660, 560], [660, 560, 60, 560], [60, 560, 60, 80]],
        "doors": [[320, 560, 400, 560]],
    }
