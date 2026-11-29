"""DB 테이블(데이터 스키마).

Job        : 변환 작업 1건 (도면 묶음 1세트 → .schem 1개)
JobImage   : 작업에 올린 이미지 (평면도 / 정면도 / 측면도)
Dimension  : OCR로 읽은 치수 숫자 1개 (사용자가 값을 고칠 수 있음)
"""
from datetime import datetime, timezone
from enum import Enum
from typing import Optional
from uuid import uuid4

from sqlalchemy import JSON, Column
from sqlmodel import Field, Relationship, SQLModel


class JobStatus(str, Enum):
    queued = "queued"          # 업로드 직후, 아직 시작 전
    processing = "processing"  # 처리 중 (어느 단계인지는 step 컬럼)
    review = "review"          # 인식 끝, 사용자가 치수를 확인/수정하는 중
    done = "done"              # .schem 완성
    failed = "failed"          # 오류 (error 컬럼에 이유)


class JobStep(str, Enum):
    ocr = "ocr"          # 1. 치수 숫자 읽기 (동욱)
    lines = "lines"      # 2. 벽·문 선 분석 (승준)
    coords = "coords"    # 3. 블록 좌표 변환 (승준)
    schem = "schem"      # 4. .schem 파일 만들기 (준민)


class ImageView(str, Enum):
    plan = "plan"    # 평면도 (필수)
    front = "front"  # 정면도 (선택)
    side = "side"    # 측면도 (선택)


def _new_id() -> str:
    return uuid4().hex[:12]


class Job(SQLModel, table=True):
    id: str = Field(default_factory=_new_id, primary_key=True)
    status: JobStatus = Field(default=JobStatus.queued)
    step: Optional[JobStep] = None
    progress: int = 0                      # 0~100 (%)
    error: Optional[str] = None

    # 사용자가 고른 옵션
    wall_height: int = 4                   # 벽 높이 (블록 수)
    wall_block: str = "minecraft:stone_bricks"
    floor_block: str = "minecraft:oak_planks"
    scale: float = 1.0                     # 1m 당 블록 수
    review_before_build: bool = False      # True면 인식 후 멈추고 사용자 확인을 기다림

    # 중간 결과 (팀원 함수의 출력 그대로 JSON 저장)
    lines_result: Optional[dict] = Field(default=None, sa_column=Column(JSON))
    coords_result: Optional[dict] = Field(default=None, sa_column=Column(JSON))
    block_count: Optional[int] = None

    schem_path: Optional[str] = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    images: list["JobImage"] = Relationship(back_populates="job")
    dimensions: list["Dimension"] = Relationship(back_populates="job")


class JobImage(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    job_id: str = Field(foreign_key="job.id", index=True)
    view: ImageView
    filename: str      # 사용자가 올린 원래 파일 이름
    path: str          # 서버에 저장된 경로

    job: Optional[Job] = Relationship(back_populates="images")


class Dimension(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    job_id: str = Field(foreign_key="job.id", index=True)
    view: ImageView = ImageView.plan
    value: float                         # OCR이 읽은 값 (예: 3600 → mm)
    corrected_value: Optional[float] = None  # 사용자가 고친 값 (없으면 value 사용)
    confidence: Optional[float] = None   # OCR 신뢰도 0~1
    # 이미지 안에서 숫자가 있는 위치 (픽셀)
    x: int
    y: int
    w: int
    h: int

    job: Optional[Job] = Relationship(back_populates="dimensions")

    @property
    def final_value(self) -> float:
        return self.corrected_value if self.corrected_value is not None else self.value
