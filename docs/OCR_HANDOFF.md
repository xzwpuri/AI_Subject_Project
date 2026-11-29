# Prototype 치수 OCR 연결

브랜치를 체크아웃하면 저장소의 `models/det_inference/`에 추가 학습된 검출기가 포함되어 있습니다. `python -m pip install -r requirements.txt`로 의존성을 설치하고 `python app.py`로 서버를 시작합니다. 첫 실행 시 사전학습 숫자 인식기를 내려받기 위한 인터넷 연결이 필요할 수 있습니다.

```text
AI_Subject_Project/
  app.py
  models/
    det_inference/
      inference.yml
      inference.json
      inference.pdiparams
```

다른 위치에 설치했다면 서버 실행 전에 `PP_OCR_DET_MODEL_DIR`를 해당 폴더로 지정합니다. 두 위치 모두 설정되지 않으면 공식 사전학습 검출기를 사용합니다. 폴더가 불완전하면 오류를 반환합니다. 검출기는 [PaddleOCR](https://github.com/PaddlePaddle/PaddleOCR)의 PP-OCRv6_medium_det를 도면 치수 검출용으로 추가 학습한 결과입니다. [Apache 2.0 라이선스](../models/det_inference/LICENSE)를 함께 제공합니다.

## 웹에서 호출

`POST /api/ocr/dimensions`에 `multipart/form-data`의 `image` 필드로 PNG를 보냅니다. 웹 격자 화면에서는 벽과 손글씨를 같은 위치에 그린 흰 배경 PNG를 사용합니다. 화면의 옅은 격자선은 OCR용 PNG에서 제외하고, 벽과 문 데이터는 편집기가 따로 가지고 있습니다.

```powershell
curl.exe -F "image=@drawing.png" http://127.0.0.1:8000/api/ocr/dimensions
```

응답 예시

```json
{
  "detector_source": "configured",
  "items": [
    {"text": "20", "value": 20, "bbox": [250, 108, 382, 194], "conf": 0.99}
  ]
}
```

- `detector_source`가 `configured`면 서버에 지정된 파일을 사용했습니다. 기본 모델을 사용하면 `pretrained`입니다.
- `bbox`는 전송한 PNG 기준 `[x1, y1, x2, y2]` 픽셀 좌표입니다. 치수를 못 찾으면 `items`가 빈 배열입니다.
- 이미지가 없거나 읽을 수 없으면 HTTP 400, OCR 실행 오류는 HTTP 503입니다.
- Python 코드에서는 `from pipeline.ocr import run_ocr`로 같은 숫자 목록을 얻을 수 있습니다. BGR 이미지 배열을 전달합니다.

## 웹·생성기에서 이어서 처리

1. 웹에서 그린 외벽·내부 벽·문의 격자 좌표를 유지합니다. 표시한 문 틈과 지우개로 생긴 열린 외벽을 구분합니다.
2. 사용자가 기준 벽 옆에 써 둔 숫자를 읽습니다. 숫자가 가리키는 벽과 실제 길이를 미리 보여주고 수정할 수 있게 합니다.
3. 기준 길이를 기준 벽의 격자 칸 수로 나누어 축척을 정합니다. 예를 들어 5칸 벽의 길이가 20블록이면 격자당 4블록입니다. 첫 버전에서는 나누어떨어지는 값만 적용합니다.
4. 저장한 벽과 문 좌표에 같은 축척을 적용하고 높이를 받아 `.schem`을 생성합니다. ㄴ자 바닥과 내부 벽은 복합 도면을 지원하는 생성기로 넘겨야 합니다.

팀원 모델은 `PP-OCRv6_medium_det`의 추가 학습 결과입니다. 숫자 문자열은 기존 사전학습 `PP-OCRv6_medium_rec`이 읽습니다. 학습 자료 22,303장, 검증 3,716장, 합성 테스트 3,696장으로 검출기를 네 번 학습했습니다. 합성 도면 숫자 완전 일치는 61/3,696장에서 3,366/3,696장(91.1%)으로 개선됐습니다. 실제 사용자 도면 및 건축물 전체의 성공률은 팀이 최종 흐름에서 따로 평가해야 합니다.
