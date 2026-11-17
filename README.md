# 설계도 맡겨도 (prototype2)

손으로 그린 평면도 이미지를 Minecraft Java 1.20.1 건축물(`.schem`)로 변환하는 MVP v0.1.
명세서의 모듈 구조(Streamlit + 독립 모듈)를 따름.

## 실행

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/streamlit run app.py              # http://localhost:8501
```

- 분석만 (CLI): `.venv/bin/python -m blueprint.pipeline samples/plan_12x8.png`
- 생성만 (CLI): `.venv/bin/python -m blueprint.schematic_generator 12 8 4 south 6`
- 테스트: `.venv/bin/python -m pytest` (OCR 모델 없이: `--skip-ocr`)
- 테스트 도면 생성: `.venv/bin/python tools/make_sample.py`

## 그리는 규칙

1. 흰 종이에 검은 펜으로 굵게 직사각형 외벽 1개
2. 문 1개 = 벽 한 곳을 끊어 비운 구간
3. 위쪽 벽 바깥에 가로 길이, 왼쪽 벽 바깥에 세로 길이 (블록 수, 4~32)
4. 숫자는 벽에 닿지 않게. 치수선(가는 선)은 그려도 됨

## 모듈

| 모듈 | 역할 | 담당 |
|---|---|---|
| `app.py` | Streamlit UI, 전체 연결 | 이규빈 |
| `blueprint/preprocess.py` | 업로드 검증, 리사이즈, 흐림 검사, 기울기 보정, 노이즈 제거, 이진화, OCR 영역 마스킹 | 이승준 |
| `blueprint/ocr_service.py` | PaddleOCR PP-OCRv6 어댑터, 숫자 파싱 | 이동욱 |
| `blueprint/wall_detector.py` | Canny, HoughLinesP, 선 병합, 외벽 직사각형 선택, 문 빈틈 탐지 | 이승준 |
| `blueprint/coordinate_converter.py` | 숫자-벽 연결, 문 위치 변환, 블록 좌표 계산 | 이승준 |
| `blueprint/schematic_generator.py` | MCSchematic으로 `.schem` 저장 | 오준민 |
| `blueprint/preview.py` | 분석 오버레이, 2D 블록 그리드 | 이규빈 |
| `blueprint/pipeline.py` | 분석 단계 묶음 (UI·CLI·테스트 공용) | |
| `blueprint/models.py` | 공통 데이터 구조 | 전원 |
| `blueprint/config.py` | 기본값, 제한값, 재료 | 전원 |

의존 방향: `schematic_generator`는 `BuildSettings`만 받음 (이미지·OCR 모름). OCR과 외벽 분석은 서로 독립.

## 외벽 파서 (prototype 대비 변경점)

1. 긴 직선의 각도 중앙값으로 기울기 보정. 15° 넘으면 재촬영 요청
2. Canny + HoughLinesP, 수평·수직만 남김. 같은 위치 선분끼리 묶고 짧은 틈은 이어 붙임
3. **선 굵기 측정**. 벽 굵기의 절반 미만인 선(치수선 등) 제외
4. **후보 직사각형 전수 평가**: (위, 아래, 왼, 오른) 조합마다 네 변을 따라 실제 잉크 비율 계산.
   각 변 55% 이상 + 네 모서리에 잉크 있어야 통과. 점수 = 넓이 × 평균 잉크 비율 × 최소 선 굵기
5. 각 변을 따라 잉크 없는 구간 탐색 = 문 후보. 마스킹 안 한 이미지로 스캔해 숫자 마스킹이 가짜 문을 만들지 않음

숫자 연결: 외벽 바깥 숫자만 사용. 위=가로, 왼쪽=세로 우선 (아래·오른쪽은 대체).
여러 후보·낮은 신뢰도(<0.8)·범위 초과·도면 비율과 크게 다름 → 경고 후 사용자 확인.

## 좌표

X = 가로(서→동), Y = 높이, Z = 세로(북→남). 원점 = 북서쪽 바닥 모서리.
바닥 Y=0 `oak_planks`, 외벽 Y=1..높이 `stone_bricks`, 문 Y=1..2 `oak_door`(lower/upper, 안쪽 방향), 내부 `air`.
결과 파일: `output/<작업ID>/minecraft_house_<가로>x<세로>.schem`

## Minecraft 적용

`.schem` 파일을 `config/worldedit/schematics/`에 넣고 `//schem load <이름>`, `//paste`.

## 테스트 현황

| 명세 테스트 | 파일 |
|---|---|
| A 수동 치수 건축 | `tests/test_schematic.py` |
| B OCR 인식 | `tests/test_pipeline.py`, `tests/test_ocr_parse.py` |
| C 외벽 검출 | `tests/test_walls.py` (치수선·불균일 조명·4° 기울기 포함) |
| D 전체 자동 생성 | `tests/test_pipeline.py` |
| E 오류 복구 | `tests/test_pipeline.py::test_user_correction_is_used`, UI에 "모델 출력 → 사용자 수정" 표시 |

미검증: 실제 손그림·촬영 사진, WorldEdit 실제 배치.
