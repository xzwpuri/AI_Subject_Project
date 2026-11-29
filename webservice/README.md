# 설계도 → Minecraft 웹서비스 (백엔드)

도면 이미지를 올리면 → 치수·벽을 인식하고 → Minecraft `.schem` 파일을 돌려주는 FastAPI 서버.

## 실행

```bash
pip install -r requirements.txt
uvicorn app.main:app --reload
```
브라우저에서 http://127.0.0.1:8000/docs 를 열면 모든 API를 버튼으로 눌러볼 수 있다.
전체 흐름 테스트: `python test_api.py`

## 기능 4개

| 기능 | API | 하는 일 |
|---|---|---|
| 1. 업로드 | `POST /api/jobs` | 평면도(필수)·정면도·측면도(선택) + 옵션(벽 높이, 블록 종류)을 받아 작업 생성. 처리는 뒤에서 시작 |
| 2. 작업 상태 | `GET /api/jobs/{id}` | 지금 어느 단계인지, 몇 % 인지, 오류가 났는지 |
| | `GET /api/jobs` | 최근 작업 목록 |
| | `GET /api/jobs/{id}/images/{image_id}` | 올린 이미지 보기 |
| | `DELETE /api/jobs/{id}` | 작업과 파일 삭제 |
| 3. 인식 결과 확인/수정 | `GET /api/jobs/{id}/recognition` | OCR이 읽은 숫자(위치 포함)와 벽·문 선 |
| | `PUT /api/jobs/{id}/recognition` | 잘못 읽은 숫자를 고치고 다시 만들기 |
| 4. 다운로드 | `GET /api/jobs/{id}/download` | 완성된 `.schem` 파일 |
| | `GET /api/jobs/{id}/preview` | 웹에서 미리보기 그릴 블록 좌표 |

웹 화면은 "업로드 → 1초마다 상태 조회 → (확인 화면) → 다운로드 버튼" 순서로 만들면 된다.

## 작업 상태 흐름

```
queued ──► processing(ocr → lines) ──┬──► processing(coords → schem) ──► done
                                     │            ▲
                                     └─► review ──┘  (review_before_build=true 일 때
                                                       사용자가 숫자 확인 후 PUT)
            어느 단계에서든 오류 ──► failed (error 에 이유)
```

## 데이터 스키마 (DB 테이블, `app/models.py`)

```
Job (작업 1건)                    JobImage (올린 이미지)       Dimension (읽은 치수 1개)
─────────────────                ─────────────────────       ─────────────────────────
id            PK                 id        PK                id               PK
status        queued/…/done      job_id    FK → Job          job_id           FK → Job
step          ocr/lines/…        view      plan/front/side   view             plan/front/side
progress      0~100              filename  원래 이름          value            OCR 값 (mm)
error                            path      저장 경로          corrected_value  사용자가 고친 값
wall_height   벽 높이(블록)                                    confidence       0~1
wall_block / floor_block                                     x, y, w, h       숫자 위치(픽셀)
scale         1m 당 블록 수
review_before_build
lines_result  JSON (벽·문 선)
coords_result JSON (블록 좌표)
block_count, schem_path
created_at, updated_at
```
Job 1개에 JobImage 여러 개, Dimension 여러 개가 붙는다 (1:N).
API 요청/응답 모양은 `app/schemas.py` 에 따로 있다 (DB의 파일 경로 같은 내부 값은 밖으로 안 보냄).

## 팀원 함수 끼워 넣기 (`app/team/`)

지금은 가짜 결과를 돌려주는 함수가 들어 있다. **함수 이름·입력·출력 모양은 그대로 두고 안쪽만 바꾸면** 서버 코드는 손댈 필요 없다.

| 파일 | 담당 | 함수 | 출력 |
|---|---|---|---|
| `ocr.py` | 동욱 | `read_dimensions(image_path)` | `[{"value": 3600.0, "box": [x,y,w,h], "confidence": 0.97}]` |
| `lines.py` | 승준 | `analyze_lines(image_path)` | `{"walls": [[x1,y1,x2,y2]], "doors": [...]}` (픽셀) |
| `coords.py` | 승준 | `to_coords(dimensions, lines, scale)` | `{"width", "depth", "walls": [[x1,z1,x2,z2]], "doors": [...]}` (블록) |
| `schem.py` | 준민 | `build_schem(coords, out_path, wall_height, wall_block, floor_block)` | 놓은 블록 수 (파일은 out_path에 저장) |

순서는 `app/pipeline.py` 가 관리한다. 팀원 함수에서 오류가 나면 작업이 `failed` 가 되고 서버는 계속 돈다.

## 메모
- `.schem` 은 WorldEdit(Java Edition) 형식이다. 베드락을 쓴다면 바꿔야 한다.
- 정면도·측면도는 지금 저장만 하고 처리에는 평면도만 쓴다 (팀 기획서 파이프라인 기준).
- 데이터는 `data/` 폴더(SQLite `app.db`, 업로드, 결과)에 쌓인다. 지우면 초기화.
