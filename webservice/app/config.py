"""환경 변수 기반 설정. 추가 패키지 없이 os.getenv()만 사용."""
import os
from pathlib import Path

MAX_UPLOAD_MB: int = int(os.getenv("MAX_UPLOAD_MB", "10"))
RETENTION_HOURS: int = int(os.getenv("RETENTION_HOURS", "24"))
DATA_DIR: Path = Path(os.getenv("DATA_DIR", "./data"))
