# 설계도 맡겨도

손으로 그린 건축 평면도 사진을 분석해 Minecraft 건축물(`.schem`)로 자동 변환하는 AI 서비스.

인공지능과 미래사회 프로젝트 (5반)

## 구성

- 치수 숫자 인식: PaddleOCR `PP-OCRv6_medium_det` / `PP-OCRv6_medium_rec`
- 벽·문 분석: OpenCV (Canny, HoughLinesP)
- 좌표 변환: Python, NumPy
- 건축물 생성: mcschematic (Minecraft Java 1.20.1, WorldEdit)
- 웹: Flask

## 브랜치

- `main`: 정리된 결과물
- `prototype`: 전체 동작 프로토타입
