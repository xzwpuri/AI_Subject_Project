"""설계도 맡겨도 - Streamlit UI (spec 5).

Run: .venv/bin/streamlit run app.py
"""
import hashlib

import streamlit as st

from blueprint import config
from blueprint.coordinate_converter import block_summary, default_door, door_to_offset
from blueprint.models import BlueprintError, BuildSettings
from blueprint.ocr_service import default_engine
from blueprint.pipeline import analyze
from blueprint.preprocess import load_upload
from blueprint.preview import analysis_overlay, plan_grid
from blueprint.schematic_generator import generate

st.set_page_config(page_title="설계도 맡겨도", page_icon="🧱", layout="wide")


@st.cache_resource(show_spinner="OCR 모델 불러오는 중...")
def ocr_engine():
    return default_engine()


def reset(upload_id):
    for k in list(st.session_state):
        del st.session_state[k]
    st.session_state.upload_id = upload_id


# ---------- A. 소개 ----------
st.title("설계도 맡겨도")
st.write("손으로 그린 평면도를 업로드하면 Minecraft 건축물(`.schem`)로 변환합니다.")
with st.expander("지원 도면 형식"):
    st.markdown(
        "- 흰 종이, 검은 펜으로 굵게 그린 **직사각형 외벽 1개** (단층)\n"
        "- **위쪽 벽 바깥**에 가로 길이, **왼쪽 벽 바깥**에 세로 길이를 숫자로 (단위: 블록)\n"
        "- 숫자는 벽에 닿지 않게\n"
        "- **문 1개** = 벽 한 곳을 끊어서 빈틈으로 표시\n"
        f"- PNG / JPG, 최대 10MB · 가로·세로 {config.WIDTH_RANGE[0]}~{config.WIDTH_RANGE[1]}블록"
    )

# ---------- B. 업로드 ----------
st.header("1. 설계도 업로드")
up = st.file_uploader("설계도 이미지", type=sorted(config.ALLOWED_EXTENSIONS))
image = None
if up is not None:
    data = up.getvalue()
    uid = hashlib.sha1(data).hexdigest()
    if st.session_state.get("upload_id") != uid:
        reset(uid)  # new image -> drop previous analysis
    try:
        image = load_upload(up.name, data)
    except BlueprintError as e:
        st.error(str(e))
elif "upload_id" in st.session_state:
    reset(None)

if image is not None:
    st.image(image[:, :, ::-1], caption=f"원본 ({image.shape[1]}×{image.shape[0]})", width=480)

if st.button("이미지 분석 시작", type="primary", disabled=image is None):
    with st.status("분석 중...", expanded=True) as status:
        try:
            st.write("OCR 모델 준비")
            engine = ocr_engine()
            st.write("전처리 · 숫자 인식 · 외벽 분석")
            st.session_state.analysis = analyze(image, engine)
            st.session_state.run = st.session_state.get("run", 0) + 1  # fresh widget keys
            st.session_state.pop("result", None)
            status.update(label="분석 완료", state="complete")
        except BlueprintError as e:
            st.session_state.pop("analysis", None)
            status.update(label="분석 실패", state="error")
            st.error(str(e))

a = st.session_state.get("analysis")

# ---------- C. 분석 결과 ----------
if a is not None:
    st.header("2. 분석 결과")
    left, right = st.columns([3, 2])
    with left:
        st.image(analysis_overlay(a.pre.ocr_image, a.walls, a.ocr, a.match),
                 caption="초록=외벽, 빨강 원=문 후보(D1..), 파랑=선택된 치수, 회색=기타 숫자")
    with right:
        def show(label, cand, value, estimated):
            if cand:
                flag = " ⚠️ 확인 필요" if cand.ocr.needs_check else ""
                st.metric(label, cand.ocr.value, help=f"OCR '{cand.ocr.text}' 신뢰도 {cand.ocr.confidence:.2f}")
                st.caption(f"OCR 신뢰도 {cand.ocr.confidence:.2f}{flag}")
            elif estimated:
                st.metric(label, f"{value} (추정)")
            else:
                st.metric(label, "인식 실패")

        c1, c2 = st.columns(2)
        with c1:
            show("가로 (X)", a.match and a.match.width, a.width, a.width_estimated)
        with c2:
            show("세로 (Z)", a.match and a.match.depth, a.depth, a.depth_estimated)
        if a.door_detected:
            st.metric("감지된 문", f"{config.WALLS[a.door_wall]} · {a.door_offset}번째 블록")
        else:
            st.metric("감지된 문", "없음 (수동 지정)")
        st.caption(f"기울기 보정 {a.pre.skew_deg:+.1f}° · 선명도 {a.pre.blur_score:.0f}")
        for m in a.messages:
            st.warning(m)
        if a.ocr:
            st.dataframe(
                [{"값": o.value, "원문": o.text, "신뢰도": round(o.confidence, 3),
                  "상태": "확인 필요" if o.needs_check else "정상"} for o in a.ocr],
                hide_index=True, width="stretch",
            )

# ---------- D. 건축 설정 ----------
if a is not None:
    st.header("3. 건축 설정")
    st.caption("값을 고치면 고친 값으로 생성합니다.")
    run = st.session_state.get("run", 0)
    wr, dr, hr = config.WIDTH_RANGE, config.DEPTH_RANGE, config.HEIGHT_RANGE
    c1, c2, c3 = st.columns(3)
    width = c1.number_input(f"가로 길이 X ({wr[0]}~{wr[1]})", min_value=1, max_value=99, step=1,
                            value=a.width, placeholder="숫자를 입력하세요", key=f"width_{run}")
    depth = c2.number_input(f"세로 길이 Z ({dr[0]}~{dr[1]})", min_value=1, max_value=99, step=1,
                            value=a.depth, placeholder="숫자를 입력하세요", key=f"depth_{run}")
    height = c3.number_input(f"벽 높이 ({hr[0]}~{hr[1]})", min_value=hr[0], max_value=hr[1],
                             value=config.DEFAULT_HEIGHT, step=1, key=f"height_{run}")

    for label, model_v, user_v in (("가로", a.width, width), ("세로", a.depth, depth)):
        if model_v and user_v and model_v != user_v:
            st.info(f"{label}: 모델 출력 **{model_v}** → 사용자 수정 **{user_v}**")

    if width and depth:
        width, depth = int(width), int(depth)
        cands = a.walls.door_candidates
        wall, offset = (a.door_wall, a.door_offset) if a.door_detected else default_door(width)
        if len(cands) > 1:
            labels = [f"D{i + 1}: {config.WALLS[d.wall]} ({d.ratio * 100:.0f}% 지점)" for i, d in enumerate(cands)]
            pick = st.radio("문 후보 선택", range(len(cands)), format_func=lambda i: labels[i], horizontal=True)
            wall, offset = cands[pick].wall, door_to_offset(cands[pick], width, depth)

        c1, c2 = st.columns(2)
        walls = list(config.WALLS)
        door_wall = c1.selectbox("문을 배치할 외벽", walls, index=walls.index(wall),
                                 format_func=config.WALLS.get, key=f"door_wall_{run}_{wall}")
        n = width if door_wall in ("north", "south") else depth
        if n >= 3:
            axis = "서→동" if door_wall in ("north", "south") else "북→남"
            door_offset = c2.slider(f"문 위치 ({axis}, 모서리 제외)", 1, max(1, n - 2),
                                    min(max(offset, 1), n - 2), key=f"door_off_{run}_{door_wall}_{n}_{offset}")
        else:
            door_offset = 1

        settings = BuildSettings(width, depth, int(height), door_wall, int(door_offset))
        errs = settings.errors()
        for e in errs:
            st.error(e)
        if not errs:
            st.image(plan_grid(settings), caption="미리보기 (위=북). 회색=외벽, 갈색=바닥, 빨강=문", width=520)
        if st.button("건축물 생성", type="primary", disabled=bool(errs)):
            with st.spinner("블록 배치 중..."):
                st.session_state.result = (settings, generate(settings))
    else:
        st.error("가로·세로 치수를 입력해야 생성할 수 있습니다.")

# ---------- E. 생성 결과 ----------
if "result" in st.session_state:
    settings, res = st.session_state.result
    st.header("4. 생성 결과")
    if not res.success:
        st.error(res.error)
    else:
        st.success("생성 완료")
        c1, c2 = st.columns([2, 3])
        with c1:
            st.image(plan_grid(settings), caption="생성된 건축물 (평면)")
        with c2:
            st.markdown(
                f"- 크기: **{settings.width} × {settings.depth}** (X × Z), 벽 높이 **{settings.height}**\n"
                f"- 문: {config.WALLS[settings.door_wall]}, {settings.door_offset}번째 블록, 높이 {config.DOOR_HEIGHT}\n"
                f"- 블록 수: **{res.block_count}** (공기 제외)"
            )
            st.dataframe([{"블록": k, "개수": v} for k, v in block_summary(settings).items()],
                         hide_index=True, width="stretch")
            with open(res.file_path, "rb") as f:
                st.download_button(".schem 다운로드", f.read(), file_name=res.file_path.rsplit("/", 1)[-1],
                                   mime="application/octet-stream", type="primary")
            st.caption("`config/worldedit/schematics/`에 넣고 `//schem load <이름>` → `//paste`")
