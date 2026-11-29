"""변환 순서를 관리한다: OCR → 선 분석 → 좌표 변환 → .schem.
팀원 함수는 app/team/ 에서 불러오기만 하고, 여기서는 상태 기록만 한다."""
import asyncio
from datetime import datetime, timezone

from sqlmodel import Session, select

from app.db import RESULT_DIR, engine
from app.exceptions import RecognitionError
from app.models import Dimension, ImageView, Job, JobImage, JobStatus, JobStep
from app.team.coords import to_coords
from app.team.lines import analyze_lines
from app.team.ocr import read_dimensions
from app.team.schem import build_schem

_lock = asyncio.Lock()   # 한 번에 1건만 처리 (전역 Lock)


def _set(session: Session, job: Job, **fields) -> None:
    for k, v in fields.items():
        setattr(job, k, v)
    job.updated_at = datetime.now(timezone.utc)
    session.add(job)
    session.commit()


async def run_recognition(job_id: str) -> None:
    """1~2단계: Lock 대기 → OCR → 선 분석 → (review_before_build면 멈춤 → run_build 호출)."""
    async with _lock:
        with Session(engine) as session:
            job = session.get(Job, job_id)
            try:
                plan = session.exec(
                    select(JobImage).where(JobImage.job_id == job_id, JobImage.view == ImageView.plan)
                ).first()

                _set(session, job, status=JobStatus.processing, step=JobStep.ocr, progress=10)
                for d in read_dimensions(plan.path):
                    x, y, w, h = d["box"]
                    session.add(Dimension(job_id=job_id, view=ImageView.plan, value=d["value"],
                                          confidence=d.get("confidence"), x=x, y=y, w=w, h=h))
                session.commit()

                _set(session, job, step=JobStep.lines, progress=35)
                _set(session, job, lines_result=analyze_lines(plan.path), progress=50)
            except RecognitionError as e:
                # 팀원이 raise RecognitionError("...") 하면 메시지 그대로 화면에 표시
                _set(session, job, status=JobStatus.failed, error=str(e))
                return
            except Exception as e:
                # 그 외 오류는 개발자용 형식으로 저장 (화면에는 일반 메시지 표시)
                _set(session, job, status=JobStatus.failed, error=f"{type(e).__name__}: {e}")
                return

            if job.review_before_build:
                _set(session, job, status=JobStatus.review, step=None)
                return
    await run_build(job_id)


async def run_build(job_id: str) -> None:
    """3~4단계: Lock 대기 → (고친) 치수로 좌표 변환 후 .schem 생성."""
    async with _lock:
        with Session(engine) as session:
            job = session.get(Job, job_id)
            try:
                dims = [{"value": d.final_value, "box": [d.x, d.y, d.w, d.h]}
                        for d in job.dimensions if d.view == ImageView.plan]

                _set(session, job, status=JobStatus.processing, step=JobStep.coords, progress=65)
                coords = to_coords(dims, job.lines_result, scale=job.scale)
                _set(session, job, coords_result=coords, step=JobStep.schem, progress=80)

                out = RESULT_DIR / f"{job_id}.schem"
                count = build_schem(coords, str(out), wall_height=job.wall_height,
                                    wall_block=job.wall_block, floor_block=job.floor_block)
                _set(session, job, status=JobStatus.done, step=None, progress=100,
                     schem_path=str(out), block_count=count, error=None)
            except RecognitionError as e:
                _set(session, job, status=JobStatus.failed, error=str(e))
            except Exception as e:
                _set(session, job, status=JobStatus.failed, error=f"{type(e).__name__}: {e}")
