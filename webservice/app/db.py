"""DB 연결 설정. SQLite 파일 하나(data/app.db)에 모든 데이터를 저장한다."""
from pathlib import Path

from sqlmodel import Session, SQLModel, create_engine

from app.config import DATA_DIR  # 환경 변수 DATA_DIR 사용 (기본값 ./data)

UPLOAD_DIR = DATA_DIR / "uploads"   # 사용자가 올린 도면 이미지
RESULT_DIR = DATA_DIR / "results"   # 만들어진 .schem 파일

for d in (DATA_DIR, UPLOAD_DIR, RESULT_DIR):
    d.mkdir(parents=True, exist_ok=True)

engine = create_engine(
    f"sqlite:///{DATA_DIR / 'app.db'}",
    connect_args={"check_same_thread": False},  # 백그라운드 작업에서도 DB 사용
)


def init_db() -> None:
    from app import models  # noqa: F401  (테이블 정의를 불러와야 생성됨)
    SQLModel.metadata.create_all(engine)


def get_session():
    """FastAPI 의존성: 요청마다 DB 세션을 하나 열고 끝나면 닫는다."""
    with Session(engine) as session:
        yield session
