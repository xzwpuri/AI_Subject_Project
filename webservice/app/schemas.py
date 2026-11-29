"""API 요청/응답 모양(Pydantic). DB 테이블과 따로 두면
DB에만 있는 값(파일 경로 등)이 밖으로 새지 않는다."""
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field

from app.models import ImageView, JobStatus, JobStep


# ---------- 1. 업로드 ----------
class JobCreated(BaseModel):
    job_id: str
    status: JobStatus
    status_url: str


# ---------- 2. 작업 상태 ----------
class ImageOut(BaseModel):
    id: int
    view: ImageView
    filename: str
    url: str


class JobOut(BaseModel):
    job_id: str
    status: JobStatus
    step: Optional[JobStep]
    progress: int
    error: Optional[str]
    wall_height: int
    wall_block: str
    floor_block: str
    scale: float
    block_count: Optional[int]
    images: list[ImageOut]
    download_url: Optional[str]   # done일 때만 값이 있음
    created_at: datetime
    updated_at: datetime


class JobListItem(BaseModel):
    job_id: str
    status: JobStatus
    progress: int
    created_at: datetime


# ---------- 3. 인식 결과 확인/수정 ----------
class Box(BaseModel):
    x: int
    y: int
    w: int
    h: int


class DimensionOut(BaseModel):
    id: int
    view: ImageView
    value: float
    corrected_value: Optional[float]
    confidence: Optional[float]
    box: Box


class RecognitionOut(BaseModel):
    job_id: str
    dimensions: list[DimensionOut]
    walls: list[list[int]] = Field(description="[x1, y1, x2, y2] 픽셀 좌표")
    doors: list[list[int]]


class DimensionFix(BaseModel):
    id: int
    corrected_value: Optional[float] = Field(
        default=None, gt=0,
        description="양수. null이면 OCR 원래 값으로 되돌림. "
                    "단위는 팀 합의 필요: 기획서는 '블록 수(1~200)'이지만 현재 스텁은 mm 단위를 사용함."
    )


class RecognitionUpdate(BaseModel):
    dimensions: list[DimensionFix] = []
    wall_height: Optional[int] = Field(default=None, ge=1, le=64)
    rebuild: bool = True   # 고친 값으로 좌표 변환 + .schem을 다시 만들지
