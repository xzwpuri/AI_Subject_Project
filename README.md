# 설계도 맡겨도

손으로 그린 평면도 사진이나 웹에서 직접 그린 도면을 Minecraft Java 1.20.1 건축물(`.schem`)로 변환하는 서비스.

인공지능과 미래사회 프로젝트 (5반)

## 실행

**처음이면 [docs/RUN_GUIDE.md](docs/RUN_GUIDE.md) 참고** (설치, 윈도우 명령어, Minecraft 적용, 문제 해결).

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python app.py          # http://localhost:8000
```

CLI: `.venv/bin/python -m pipeline.run samples/plan_12x8.png [높이]`
테스트 이미지 생성: `.venv/bin/python tools/make_sample.py`

화면에서 **분석 → 인식 결과 수정 → 미리보기 → .schem 생성** 순서로 진행한다.
**예제 불러오기**로 도면 이미지와 OCR 모델 없이 같은 과정을 확인할 수 있다.

기본 참나무 집, 가문비 오두막, 벽돌 주택, 화이트 모던 테마가 있다. 테마를 고른 뒤
바닥·외벽·모서리·지붕·문 재료를 개별적으로 바꿀 수 있다. 미리보기는 완성품에 들어가는 재료 수량을
표시한다. 예를 들어 문은 위·아래 블록을 합쳐 아이템 하나로 센다.

2D 평면에서 **문 추가** 또는 **창문 추가·크기 조절**을 선택하고 외벽 칸을 누르면 배치된다.
창문 모드에서 같은 외벽을 따라 드래그하면 여러 칸짜리 창문이 생긴다.
기존 창문의 끝 칸을 드래그하면 반대쪽 끝을 기준으로 너비가 바뀐다. 창문을 누르면 높이, 바닥 기준 시작 위치, 유리를 고를 수 있다.
**이동**은 기존 문이나 창문과 새 칸을 차례로 누르고, **삭제**는 지울 칸을 누른다.
유리는 창문마다 투명 유리·색유리·차광 유리 블록 또는 투명 유리판·색유리판을 선택할 수 있다. 3D 미리보기는 유리판의 연결 형태를 보여주며 색상은 근사값이다.
창문은 벽 높이 3블록 이상에서 추가할 수 있다. 창문 위에는 벽 한 칸 이상을 남긴다. 바닥은 Y=0이며, 시작 위치를 1로 설정하면 바닥 바로 위에 창문이 놓인다.

```bash
.venv/bin/python -m builder.build_house samples/floorplan_12x8.json
.venv/bin/python -m pip install pytest
.venv/bin/python -m pytest -q
```

테스트는 예시 좌표의 `.schem` NBT를 읽고, HTTP 미리보기와 수정 후 파일의 블록 배치가 일치하는지 확인한다.
이미지 분석 테스트는 예시 이미지에 OpenCV를 실행하고 OCR 응답을 대체한다.

## 격자 편집기

격자에서 공간을 합치거나 깎아 ㄴ자 외곽과 중정을 만들고, 내부 벽과 문을 배치할 수 있다. 깎은 공간에는 바닥과 지붕이 생성되지 않는다.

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

## AI 인식 결과 연결

생성기는 [contracts.py](contracts.py)의 `FloorPlan`을 입력으로 받는다.
AI 쪽에서 [예시 JSON](samples/floorplan_12x8.json)과 같은 구조를 전달하면 Python의 `build_house(plan)` 또는 Flask의 `POST /api/preview`, `POST /api/generate`에서 사용할 수 있다.

| 필드 | 값 |
|---|---|
| `width`, `depth`, `height` | X(서→동), Z(북→남), 벽 높이 Y. 가로·세로 3~64, 벽 높이 2~20, 모두 정수 |
| `walls` | `{x1,z1,x2,z2}`로 표현한 직사각형의 외벽 네 개. 양 끝 포함, 순서와 시작·끝 방향 자유. 빈 목록 또는 생략 시 치수로 외벽 계산 |
| `doors` | `{x,z,facing}` 목록. 문마다 모서리를 제외한 서로 다른 외벽 좌표. 빈 목록 또는 생략 시 문 없이 생성 |
| `doors[].facing` | Minecraft 문의 블록 상태. 북·남쪽 벽은 `north` 또는 `south`, 서·동쪽 벽은 `west` 또는 `east`. 기존 인식 파이프라인은 바깥쪽 방향을 기본값으로 사용 |

원점은 북서쪽 바닥 `(0,0,0)`이다. 북쪽 벽은 `z=0`, 남쪽은 `z=depth-1`, 서쪽은 `x=0`, 동쪽은 `x=width-1`에 놓인다.
화면에서 문 위치를 수정할 때 북·남쪽 벽은 X, 서·동쪽 벽은 Z의 블록 인덱스를 입력한다.
바닥은 Y=0, 외벽과 모서리는 Y=1~height, 문 하단·상단은 Y=1·2, 반 블록 지붕은 Y=height+1에 놓인다.
재료를 지정하려면 생성 요청에 선택 필드 `materials`를 추가한다. 예를 들어 `"materials": {"wall": "bricks", "door": "spruce_door"}`로 외벽과 문만 변경할 수 있다.
지원 블록은 [재료 목록](builder/materials.py)의 부위별 목록을 따르며, 생략한 부위는 기본 참나무 집 재료를 사용한다.
창문은 생성 요청에 선택 필드 `"windows": [{"x": 4, "z": 0, "width": 3, "height": 2, "bottom_y": 3, "glass": "cyan_stained_glass_pane"}]`으로 전달할 수 있다.
`(x,z)`는 창문의 시작 칸이며, 너비는 북·남쪽 외벽에서 +X 방향, 서·동쪽 외벽에서 +Z 방향으로 센다.
`width`와 `height`를 생략하면 각각 1블록이다. `bottom_y`는 유리의 시작 Y 좌표이며, 기본값은 2다. `glass`는 유리 블록 또는 유리판 ID이며, 기본값은 `glass`다. 유리판을 선택하면 외벽 방향에 맞춰 연결 상태를 저장한다. 모서리를 포함하거나 다른 문·창문과 겹치는 범위는 허용하지 않는다.
AI 인식 결과의 `FloorPlan`에는 재료나 창문 필드가 필요하지 않다.

팀에서 합의할 부분은 AI가 픽셀의 문 후보를 블록 좌표로 환산하는 시점, 문 방향의 기본값, 외벽 목록의 생략 여부다.
`FloorPlan` 필드 구조는 유지했고, 기존에 무시하던 잘못된 외벽이나 문은 이제 생성 전에 오류를 반환한다. 기존 웹 높이 범위 2~20을 Python 생성기와 CLI에도 적용했다.

## Minecraft 적용

[게임 검증 절차](docs/RUN_GUIDE.md#5-minecraft에서-확인)에서 WorldEdit 불러오기, 붙여넣기, 문 동작 확인 순서를 확인한다.

## 현재 한계

- 사진 자동 인식은 직사각형 외벽을 대상으로 한다. 기본 편집기는 직사각형 외벽 한 겹, 한 블록 너비의 문과 직사각형 창문을 지원한다. 내부 벽, L자 건물, 창문·문 기호 자동 인식은 미지원이다. 복잡한 도면을 올리면 인식기가 외곽을 직사각형으로 추정할 수 있다.
- 실제 손그림과 촬영 사진의 인식 품질, Minecraft/WorldEdit에서의 배치 및 문 동작은 별도 검증이 필요하다.
