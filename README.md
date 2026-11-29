# 설계도 맡겨도

손으로 그린 건축 평면도 사진을 분석해 Minecraft 건축물(`.schem`)로 자동 변환하는 AI 웹 서비스.

인공지능과 미래사회 프로젝트 (5반)

## 주요 기능

1. 평면도 사진 업로드 (촬영/파일 선택)
2. AI 치수 숫자 인식 + 벽·문 검출
3. 인식 결과 확인 및 수정
4. 3D 미리보기
5. `.schem` 파일 다운로드 → Minecraft WorldEdit로 배치

## 기술 스택

| 영역 | 기술 |
|---|---|
| 백엔드 | FastAPI, SQLAlchemy, SQLite |
| 프론트엔드 | HTML + vanilla JS (단일 페이지), three.js (3D 미리보기) |
| 치수 숫자 인식 | PaddleOCR `PP-OCRv6_medium_det` / `PP-OCRv6_medium_rec` |
| 벽·문 분석 | OpenCV (Canny, HoughLinesP) |
| 좌표 변환 | Python, NumPy |
| 건축물 생성 | mcschematic (Minecraft Java 1.20.1, WorldEdit) |

## 실행

```bash
cd webservice
pip install -r requirements.txt
uvicorn app.main:app --reload
```

http://127.0.0.1:8000 에서 웹 화면 접속, http://127.0.0.1:8000/docs 에서 API 문서 확인.

```bash
python test_api.py  # 전체 흐름 테스트
```

## 프로젝트 구조

```
webservice/
├── app/
│   ├── main.py          # FastAPI 앱, 라우터
│   ├── models.py         # DB 모델 (Job, JobImage, Dimension)
│   ├── schemas.py        # API 요청/응답 스키마
│   ├── pipeline.py       # 처리 파이프라인 (팀원 함수 순서 호출)
│   ├── config.py         # 환경 변수 설정
│   ├── db.py             # DB 세션 관리
│   ├── exceptions.py     # RecognitionError 등
│   └── team/             # 팀원별 함수 (스텁 → 실제 코드로 교체)
│       ├── ocr.py        # 1번: 치수 숫자 인식
│       ├── lines.py      # 2번: 벽·문 검출
│       ├── coords.py     # 2번: 좌표 변환
│       └── schem.py      # 3번: .schem 생성
├── static/
│   └── index.html        # 웹 화면 (5단계 UI)
├── requirements.txt
└── test_api.py
```

## 브랜치

- `main`: 정리된 결과물
- `prototype`: Flask 기반 프로토타입
- `prototype2`: Streamlit 기반 프로토타입
- `prototype3`: FastAPI 기반 웹 서비스 (현재 개발 중)
