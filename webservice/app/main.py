"""FastAPI 앱. 실행:  uvicorn app.main:app --reload   →  http://127.0.0.1:8000/docs"""
import asyncio
import shutil
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Annotated, Optional

from fastapi import BackgroundTasks, Depends, FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from sqlmodel import Session, select

from app.config import MAX_UPLOAD_MB
from app.db import UPLOAD_DIR, engine, get_session, init_db
from app.models import Dimension, ImageView, Job, JobImage, JobStatus
from app.pipeline import run_build, run_recognition
from app.schemas import (Box, DimensionOut, ImageOut, JobCreated, JobListItem, JobOut,
                         RecognitionOut, RecognitionUpdate)
from app.team import coords as _coords
from app.team import lines as _lines
from app.team import ocr as _ocr
from app.team import schem as _schem

ALLOWED_EXT = {".png", ".jpg", ".jpeg"}
MAX_BYTES = MAX_UPLOAD_MB * 1024 * 1024

PNG_MAGIC = b"\x89PNG\r\n\x1a\n"
JPEG_MAGIC = b"\xFF\xD8\xFF"


async def _cleanup_loop() -> None:
    """매 1시간마다 보관 기간이 지난 작업(파일 + DB 기록)을 삭제한다."""
    from app.config import RETENTION_HOURS
    while True:
        await asyncio.sleep(3600)
        cutoff = datetime.now(timezone.utc) - timedelta(hours=RETENTION_HOURS)
        with Session(engine) as session:
            old_jobs = session.exec(select(Job).where(Job.created_at < cutoff)).all()
            for job in old_jobs:
                paths = [i.path for i in job.images]
                if job.schem_path:
                    paths.append(job.schem_path)
                for p in paths:
                    Path(p).unlink(missing_ok=True)
                for row in list(job.images) + list(job.dimensions):
                    session.delete(row)
                session.delete(job)
            if old_jobs:
                session.commit()


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    task = asyncio.create_task(_cleanup_loop())
    yield
    task.cancel()
    try:
        await task
    except asyncio.CancelledError:
        pass


app = FastAPI(title="설계도 → Minecraft", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

# 정적 파일 (static/ 폴더가 있을 때만 마운트)
_static_dir = Path(__file__).resolve().parent.parent / "static"
if _static_dir.exists():
    app.mount("/static", StaticFiles(directory=str(_static_dir)), name="static")

SessionDep = Annotated[Session, Depends(get_session)]


# ---------- 루트 ----------
@app.get("/", include_in_schema=False)
def root():
    idx = _static_dir / "index.html"
    if idx.exists():
        return FileResponse(str(idx))
    return {"message": "설계도 → Minecraft API 서버 실행 중. /docs 에서 API 문서를 확인하세요."}


# ---------- 0. 상태 확인 ----------
@app.get("/api/health", tags=["0. 상태 확인"])
def health():
    """서버 상태, 스텁 여부, 큐 상태를 반환한다."""
    from app.pipeline import _lock
    return {
        "status": "ok",
        "is_stub": {
            "ocr": getattr(_ocr, "IS_STUB", True),
            "lines": getattr(_lines, "IS_STUB", True),
            "coords": getattr(_coords, "IS_STUB", True),
            "schem": getattr(_schem, "IS_STUB", True),
        },
        "queue_busy": _lock.locked(),
        "queue_length": 0,  # asyncio.Lock은 대기자 수를 노출하지 않음
    }


# ---------- 공통 도우미 ----------
def get_job_or_404(session: Session, job_id: str) -> Job:
    job = session.get(Job, job_id)
    if not job:
        raise HTTPException(404, "작업을 찾을 수 없어요")
    return job


def to_job_out(job: Job) -> JobOut:
    return JobOut(
        job_id=job.id, status=job.status, step=job.step, progress=job.progress, error=job.error,
        wall_height=job.wall_height, wall_block=job.wall_block, floor_block=job.floor_block,
        scale=job.scale, block_count=job.block_count,
        images=[ImageOut(id=i.id, view=i.view, filename=i.filename,
                         url=f"/api/jobs/{job.id}/images/{i.id}") for i in job.images],
        download_url=f"/api/jobs/{job.id}/download" if job.status == JobStatus.done else None,
        created_at=job.created_at, updated_at=job.updated_at,
    )


def save_upload(job_id: str, view: ImageView, file: UploadFile) -> JobImage:
    ext = Path(file.filename or "").suffix.lower()
    if ext not in ALLOWED_EXT:
        raise HTTPException(400,
            f"{view.value}: png 또는 jpg 사진만 올릴 수 있어요. 스크린샷이나 사진으로 다시 올려 주세요.")
    if file.size and file.size > MAX_BYTES:
        raise HTTPException(400,
            f"{view.value}: 사진이 너무 커요(최대 {MAX_UPLOAD_MB}MB). 해상도를 줄이거나 스크린샷으로 올려 주세요.")

    # 파일 내용 검사 (magic bytes) — 이름만 바꾼 가짜 파일 차단
    header = file.file.read(8)
    file.file.seek(0)   # ← 파일 포인터 반드시 복원 (안 하면 앞 8바이트가 잘림)
    if not (header[:8] == PNG_MAGIC or header[:3] == JPEG_MAGIC):
        raise HTTPException(400,
            f"{view.value}: 이미지를 열 수 없어요. 파일이 깨졌을 수 있어요. 다시 찍어서 올려 주세요.")

    dest = UPLOAD_DIR / f"{job_id}_{view.value}{ext}"
    with dest.open("wb") as f:
        shutil.copyfileobj(file.file, f)
    return JobImage(job_id=job_id, view=view, filename=file.filename, path=str(dest))


# ---------- 1. 업로드 ----------
@app.post("/api/jobs", response_model=JobCreated, status_code=201, tags=["1. 업로드"])
def create_job(
    session: SessionDep,
    background: BackgroundTasks,
    plan: UploadFile = File(..., description="평면도 (필수)"),
    front: Optional[UploadFile] = File(None, description="정면도 (선택)"),
    side: Optional[UploadFile] = File(None, description="측면도 (선택)"),
    wall_height: int = Form(4, ge=1, le=64),
    wall_block: str = Form("minecraft:stone_bricks"),
    floor_block: str = Form("minecraft:oak_planks"),
    scale: float = Form(1.0, gt=0, le=10),
    review_before_build: bool = Form(True),   # 기본값 True: 인식 결과 확인 후 만들기
):
    job = Job(wall_height=wall_height, wall_block=wall_block, floor_block=floor_block,
              scale=scale, review_before_build=review_before_build)
    images = [save_upload(job.id, ImageView.plan, plan)]
    for view, f in ((ImageView.front, front), (ImageView.side, side)):
        if f is not None and f.filename:
            images.append(save_upload(job.id, view, f))

    session.add(job)
    session.add_all(images)
    session.commit()

    background.add_task(run_recognition, job.id)  # 응답은 바로 주고, 처리는 뒤에서
    return JobCreated(job_id=job.id, status=job.status, status_url=f"/api/jobs/{job.id}")


# ---------- 2. 작업 상태 ----------
@app.get("/api/jobs", response_model=list[JobListItem], tags=["2. 작업 상태"])
def list_jobs(session: SessionDep, limit: int = 20):
    jobs = session.exec(select(Job).order_by(Job.created_at.desc()).limit(limit)).all()
    return [JobListItem(job_id=j.id, status=j.status, progress=j.progress, created_at=j.created_at)
            for j in jobs]


@app.get("/api/jobs/{job_id}", response_model=JobOut, tags=["2. 작업 상태"])
def get_job(job_id: str, session: SessionDep):
    return to_job_out(get_job_or_404(session, job_id))


@app.get("/api/jobs/{job_id}/images/{image_id}", tags=["2. 작업 상태"])
def get_image(job_id: str, image_id: int, session: SessionDep):
    img = session.get(JobImage, image_id)
    if not img or img.job_id != job_id:
        raise HTTPException(404, "이미지를 찾을 수 없어요")
    return FileResponse(img.path)


@app.delete("/api/jobs/{job_id}", status_code=204, tags=["2. 작업 상태"])
def delete_job(job_id: str, session: SessionDep):
    job = get_job_or_404(session, job_id)
    for p in [i.path for i in job.images] + ([job.schem_path] if job.schem_path else []):
        Path(p).unlink(missing_ok=True)
    for row in list(job.images) + list(job.dimensions):
        session.delete(row)
    session.delete(job)
    session.commit()


# ---------- 3. 인식 결과 확인/수정 ----------
@app.get("/api/jobs/{job_id}/recognition", response_model=RecognitionOut, tags=["3. 인식 결과"])
def get_recognition(job_id: str, session: SessionDep):
    job = get_job_or_404(session, job_id)
    lines = job.lines_result or {}
    return RecognitionOut(
        job_id=job.id,
        dimensions=[DimensionOut(id=d.id, view=d.view, value=d.value,
                                 corrected_value=d.corrected_value, confidence=d.confidence,
                                 box=Box(x=d.x, y=d.y, w=d.w, h=d.h)) for d in job.dimensions],
        walls=lines.get("walls", []),
        doors=lines.get("doors", []),
    )


@app.put("/api/jobs/{job_id}/recognition", response_model=JobOut, tags=["3. 인식 결과"])
def update_recognition(job_id: str, body: RecognitionUpdate, session: SessionDep,
                       background: BackgroundTasks):
    job = get_job_or_404(session, job_id)
    if job.status == JobStatus.processing or job.lines_result is None:
        raise HTTPException(409, "아직 인식이 끝나지 않았어요")

    for fix in body.dimensions:
        dim = session.get(Dimension, fix.id)
        if not dim or dim.job_id != job_id:
            raise HTTPException(404, f"치수 {fix.id}번을 찾을 수 없어요")
        dim.corrected_value = fix.corrected_value
        session.add(dim)
    if body.wall_height is not None:
        job.wall_height = body.wall_height
    if body.rebuild:
        job.status, job.progress = JobStatus.queued, 50
        background.add_task(run_build, job_id)
    session.add(job)
    session.commit()
    session.refresh(job)
    return to_job_out(job)


# ---------- 4. 결과 다운로드 ----------
@app.get("/api/jobs/{job_id}/download", tags=["4. 다운로드"])
def download(job_id: str, session: SessionDep):
    job = get_job_or_404(session, job_id)
    if job.status != JobStatus.done or not job.schem_path or not Path(job.schem_path).exists():
        raise HTTPException(409, "아직 .schem 파일이 준비되지 않았어요")
    return FileResponse(job.schem_path, media_type="application/octet-stream",
                        filename=f"building_{job.id}.schem")


@app.get("/api/jobs/{job_id}/preview", tags=["4. 다운로드"])
def preview(job_id: str, session: SessionDep):
    """웹에서 3D/2D 미리보기를 그릴 때 쓰는 블록 좌표 (to_coords 결과)."""
    job = get_job_or_404(session, job_id)
    if not job.coords_result:
        raise HTTPException(409, "아직 좌표 변환 전이에요")
    return {"wall_height": job.wall_height, **job.coords_result}
