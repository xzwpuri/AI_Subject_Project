# 실행 가이드

웹에서 사진을 분석하거나 격자에 도면을 직접 그려 Minecraft 건축물을 만들 수 있습니다.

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
git switch main
```

이미 clone 했다면:

```bash
git fetch origin
git switch main
git status
```

> 로컬 변경이 있으면 `git status`로 작업 상태를 먼저 확인한다.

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

1. 설계도 이미지를 선택하고 **분석**을 누른다. `samples/`의 이미지로 시작할 수 있다.
2. 외벽, 인식된 치수와 문 후보를 확인한다. 가로·세로·벽 높이와 문이 놓일 외벽, 벽을 따라 센 위치, 방향을 수정할 수 있다.
3. 건축 테마를 선택하고 필요한 부위의 재료를 바꾼다.
4. **미리보기**에서 크기, 문·창문 배치와 필요 재료를 확인한다. 평면에서 **문 추가** 또는 **창문 추가·크기 조절**을 고르고 외벽 칸을 눌러 바로 배치할 수 있다.
   - 창문 모드에서 외벽을 따라 드래그하면 여러 칸으로 만들 수 있다. 기존 창문은 끝 칸을 드래그해서 넓히거나 줄인다. 창문을 누르면 **선택한 창문 높이**와 **시작 높이 (바닥 기준)**를 바꿀 수 있다. 시작 높이 1은 바닥 바로 위이며, 창문 위에 벽 한 칸을 남기는 위치만 선택할 수 있다.
   - 창문을 선택한 상태에서 **창문 유리**의 **유리 블록** 또는 **유리판** 목록을 고르면 해당 창문에만 적용된다. 3D 미리보기와 필요 재료에서 형태와 종류를 확인할 수 있다.
   - **이동**을 고르면 기존 문이나 창문을 먼저 누르고, 옮길 외벽 칸을 누른다.
   - **삭제**를 고르면 외벽을 누른 자리의 문이나 창문을 지운다.
   - 평면에서 바꾼 값은 미리보기에 즉시 반영된다. 입력란에서 치수나 재료 등을 바꿨다면 **미리보기**를 다시 누른다.
5. **.schem 생성** 뒤 **.schem 다운로드**를 누른다.

OCR 모델 없이 확인하려면 **예제 불러오기**를 누르고 2~5단계를 진행한다.
3D는 Three.js와 WebGL을 사용할 수 있을 때 표시된다.

## 4. 설계도 그리는 규칙

1. 흰 종이에 검은 펜으로 집 외벽을 **직사각형**으로 그린다.
2. 문 자리는 벽을 **끊어서 비워** 둔다.
3. **위쪽 벽 바깥**에 가로 길이, **왼쪽 벽 바깥**에 세로 길이를 숫자로 적는다 (단위: 블록).
4. 사진은 종이 전체가 나오게, 그림자 없이 위에서 찍는다.

지원 안 함: 안쪽 벽, ㄱ자 건물, 창문·문 기호 자동 인식.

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
4. 빈 시험 월드에서 바닥의 가로·세로, 바닥 위 벽 높이, 문이 외벽을 대체한 위치를 미리보기와 비교한다.
5. 문을 열고 닫아 위·아래 블록이 함께 움직이며 통과할 수 있는지 확인한다. F3의 대상 블록을 보면 두 블록의 `facing`이 같고, `half`가 각각 `lower`, `upper`인지 볼 수 있다.
6. 예제로 가로 9, 세로 6, 높이 3, 동쪽 벽 문 위치 3을 지정하면 바닥 원점 기준 문은 `(8,1,3)`과 `(8,2,3)`에 놓인다. 문 벽을 북·남·서쪽으로 바꿔 반복 확인한다.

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

OCR 없이 예시 JSON으로 생성: `.venv/bin/python -m builder.build_house samples/floorplan_12x8.json`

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

## 지붕 설정과 FoldCraft

건축 설정에서 평지붕, 박공지붕, 지붕 없음을 선택한 뒤 미리보기를 갱신합니다. 지붕 보기 체크박스는 미리보기의 지붕과 박공 벽을 함께 숨깁니다. 저장된 기존 계획에서 지붕 설정이 빠져 있으면 평지붕을 사용합니다.

다운로드한 `.schem`은 WorldEdit로 직접 붙여 넣거나 Paper 서버에서 FoldCraft로 펼칠 수 있습니다. 빌드, 서버 설치 및 시연 절차는 [FoldCraft 실행 가이드](../foldcraft/README.md)를 참고하세요.


### Minecraft로 직접 보내기

1. FoldCraft 1.1.0을 설치하고 Minecraft 서버의 `plugins/FoldCraft/config.yml`에서 `transfer.web-url`을 웹 서비스 주소로 설정합니다. 같은 서버에서 두 서비스를 실행하면 기본값 `http://127.0.0.1:8000`을 사용합니다.
2. 웹에서 **미리보기 → .schem 생성 → Minecraft로 보내기**를 누릅니다.
3. 10분 이내에 게임 채팅에 표시된 `/fold import <코드>`를 입력합니다. 등록된 설계도에서 건축 블록을 지급받아 설치합니다.

로컬 개발 중 Minecraft 서버가 다른 컴퓨터에 있는 경우 SSH 역방향 터널을 열어 서버의 `127.0.0.1:8000`을 개발 컴퓨터의 Flask에 연결할 수 있습니다.

```bash
ssh -N -o ExitOnForwardFailure=yes -R 127.0.0.1:8000:127.0.0.1:8000 사용자명@서버주소
```

Flask와 SSH 터널은 가져오기를 시연하는 동안 켜 둡니다. 공개 서비스에서는 Minecraft 서버와 사용자가 접근할 수 있는 HTTPS 주소로 웹을 배포합니다.
