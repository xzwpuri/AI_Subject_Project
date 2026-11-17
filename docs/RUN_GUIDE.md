# 실행 가이드

`prototype` 브랜치 기준. 처음 실행하는 팀원용으로 순서대로 따라 하면 된다.

## 0. 준비물

| 항목 | 버전 | 확인 명령 |
|---|---|---|
| Git | 아무 버전 | `git --version` |
| Python | 3.9 ~ 3.12 (3.9에서 테스트함) | 맥 `python3 --version` / 윈도우 `python --version` |
| 인터넷 | 첫 실행 때 OCR 모델 약 130MB 다운로드 | |
| Minecraft Java | 1.20.1 + WorldEdit (결과 확인용, 선택) | |

윈도우에서 Python 설치 시 **"Add python.exe to PATH"** 체크.

## 1. 코드 받기

```bash
git clone https://github.com/xzwpuri/AI_Subject_Project
cd AI_Subject_Project
git switch prototype
```

이미 clone 했다면:

```bash
git fetch origin
git switch prototype
git reset --hard origin/prototype
```

> `reset --hard`는 내 로컬 변경을 지운다. 내가 수정한 게 있으면 먼저 백업.

## 2. 가상환경 만들고 라이브러리 설치

### 맥 / 리눅스

```bash
python3 -m venv .venv
.venv/bin/pip install -U pip
.venv/bin/pip install -r requirements.txt
```

### 윈도우 (PowerShell)

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -U pip
.venv\Scripts\pip install -r requirements.txt
```

설치는 몇 분 걸린다 (paddlepaddle이 큼).

## 3. 웹 서비스 실행

```bash
# 맥
.venv/bin/python app.py

# 윈도우
.venv\Scripts\python app.py
```

터미널에 `Open http://localhost:8000` 이 뜨면 브라우저에서 접속.

- 첫 실행: OCR 모델 다운로드 때문에 1~2분 걸림. 다음부터는 빠름.
- 종료: 터미널에서 `Ctrl + C`

### 사용법

1. 설계도 이미지 선택 (테스트용은 `samples/` 폴더)
2. 벽 높이 입력 (기본 4)
3. **변환** 클릭
4. 결과: 3D 미리보기, 인식 결과 이미지, 블록 평면, `.schem 다운로드` 버튼

## 4. 설계도 그리는 규칙

1. 흰 종이에 검은 펜으로 집 외벽을 **직사각형**으로 그린다.
2. 문 자리는 벽을 **끊어서 비워** 둔다.
3. **위쪽 벽 바깥**에 가로 길이, **왼쪽 벽 바깥**에 세로 길이를 숫자로 적는다 (단위: 블록).
4. 사진은 종이 전체가 나오게, 그림자 없이 위에서 찍는다.

지원 안 함: 안쪽 벽, ㄱ자 건물, 창문, 문 기호.

## 5. Minecraft에서 확인

1. Minecraft Java **1.20.1** + Fabric(또는 Forge) + **WorldEdit 1.20.1** 설치
2. 다운받은 `.schem` 파일을 아래 폴더에 복사
   - 맥: `~/Library/Application Support/minecraft/config/worldedit/schematics/`
   - 윈도우: `%APPDATA%\.minecraft\config\worldedit\schematics\`
   - 폴더가 없으면 직접 만든다.
3. 게임 안에서 (치트 허용 월드):
   ```
   //schem load 파일이름
   //paste
   ```
   파일이름은 `.schem` 확장자 빼고 입력. 내가 서 있는 위치 기준으로 붙여넣어진다.

## 6. 웹 없이 명령어로 실행 (CLI)

```bash
# 맥
.venv/bin/python -m pipeline.run samples/plan_12x8.png        # 높이 기본 4
.venv/bin/python -m pipeline.run samples/plan_12x8.png 6      # 높이 6

# 윈도우
.venv\Scripts\python -m pipeline.run samples\plan_12x8.png
```

결과는 `output/` 폴더에 생성:

| 파일 | 내용 |
|---|---|
| `이름.schem` | Minecraft 건축 파일 |
| `이름.json` | 분석 결과 (가로, 세로, 높이, 문 위치) |
| `이름_debug.png` | 인식 결과 (파란 박스=숫자, 초록=벽, 빨간 원=문) |
| `이름_binary.png` | 전처리된 흑백 이미지 |
| `이름_top.png` | 블록 평면도 |

테스트 이미지 다시 만들기: `.venv/bin/python tools/make_sample.py`

## 7. 문제 해결

| 증상 | 원인 / 해결 |
|---|---|
| 맥에서 `localhost:5000` 접속 시 403 | AirPlay 수신기가 5000 포트 사용. 이 프로젝트는 8000 사용 |
| `Address already in use` | 포트 충돌. 다른 포트로 실행: 맥 `PORT=8080 .venv/bin/python app.py`, 윈도우 `$env:PORT=8080; .venv\Scripts\python app.py` |
| `python3: command not found` (윈도우) | 윈도우는 `python` 사용 |
| `pip install` 중 paddlepaddle 오류 | Python 버전 확인 (3.9~3.12). 3.13 이상이면 3.12로 가상환경 다시 생성 |
| `NotOpenSSLWarning` 경고 | 무시해도 됨 |
| "벽을 찾지 못했습니다" | 선이 너무 흐리거나 끊김. 진한 펜, 밝은 곳에서 다시 촬영 |
| "치수 숫자를 읽지 못했습니다" | 숫자를 크게, 벽과 조금 떨어뜨려 적기 |
| 크기는 맞는데 문이 이상한 위치 | 인식 결과 이미지 확인. 벽 선이 중간에 끊기면 문으로 인식됨 |
| `//schem load` 실패 | 파일 위치, 게임 버전(1.20.1), WorldEdit 설치 확인 |

인식이 틀리면 **원본 사진 + 인식 결과 이미지**를 단톡에 공유.

## 8. 폴더 구조

```
app.py                 웹 서버 (Flask)
templates/index.html   웹 화면, 3D 미리보기
contracts.py           모듈 간 데이터 형식
pipeline/
  ocr.py               숫자 인식 (PaddleOCR PP-OCRv6)
  walls.py             기울기 보정, 벽·문 검출 (OpenCV)
  match.py             숫자-벽 연결, 블록 좌표 변환
  run.py               전체 실행 흐름, CLI
builder/
  build_house.py       .schem 생성 (mcschematic)
tools/make_sample.py   테스트 이미지 생성
samples/               테스트 이미지
```
