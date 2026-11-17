# 설계도 맡겨도

손으로 그린 평면도 사진을 Minecraft 1.20.1 건축물(`.schem`)로 변환하는 프로토타입.

## 실행

**처음이면 [docs/RUN_GUIDE.md](docs/RUN_GUIDE.md) 참고** (설치, 윈도우 명령어, Minecraft 적용, 문제 해결).

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python app.py          # http://localhost:8000
```

CLI: `.venv/bin/python -m pipeline.run samples/plan_12x8.png [높이]`
테스트 이미지 생성: `.venv/bin/python tools/make_sample.py`

## 그리는 규칙

1. 흰 종이에 검은 펜으로 외벽 직사각형
2. 문 = 벽을 끊어 비운 구간
3. 위쪽 벽 바깥에 가로 길이, 왼쪽 벽 바깥에 세로 길이 숫자(블록 수)

## 처리 단계

| 단계 | 파일 | 기술 |
|---|---|---|
| 기울기 보정 | `pipeline/walls.py` `deskew` | OpenCV HoughLinesP 각도 중앙값 |
| 숫자 검출·인식 | `pipeline/ocr.py` | PaddleOCR `PP-OCRv6_medium_det` / `_rec` |
| 전처리·벽 검출 | `pipeline/walls.py` | 이진화, Canny, HoughLinesP, 군집화 |
| 문 검출 | `pipeline/walls.py` `scan_doors` | 벽을 따라 픽셀 스캔, 빈 구간 |
| 숫자-벽 연결 | `pipeline/match.py` | 최근접 벽, 위·아래=가로, 좌·우=세로 |
| 건축물 생성 | `builder/build_house.py` | mcschematic |
| 웹 | `app.py`, `templates/index.html` | Flask, three.js 미리보기 |

## Minecraft 적용

`.schem` 파일을 `config/worldedit/schematics/`에 넣고 `//schem load <이름>`, `//paste`.

## 현재 한계

- 외곽 직사각형 1개만 지원 (내부 벽, L자 건물 미지원)
- 문 위치는 끊긴 구간 기준. 기호 인식 없음
- 실제 손그림·촬영 사진 테스트 아직 안 함
