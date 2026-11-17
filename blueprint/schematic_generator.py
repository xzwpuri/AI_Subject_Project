"""BuildSettings -> .schem file with MCSchematic (spec 4.7, 4.8).

Depends only on BuildSettings: no image, no OCR.
CLI: python -m blueprint.schematic_generator 12 8 4 south 6
"""
import os
import sys
import uuid
from typing import Optional

import mcschematic

from blueprint import config
from blueprint.coordinate_converter import iter_blocks
from blueprint.models import BuildResult, BuildSettings


def file_stem(s: BuildSettings) -> str:
    return f"minecraft_house_{s.width}x{s.depth}"


def generate(s: BuildSettings, out_dir: Optional[str] = None) -> BuildResult:
    errs = s.errors()
    if errs:
        return BuildResult(False, error=" ".join(errs))

    # one folder per job so concurrent sessions never overwrite each other
    out_dir = out_dir or os.path.join(config.OUTPUT_DIR, uuid.uuid4().hex[:12])
    try:
        os.makedirs(out_dir, exist_ok=True)
        schem = mcschematic.MCSchematic()
        count = 0
        for pos, block in iter_blocks(s):
            schem.setBlock(pos, block)
            if block != s.materials["interior"]:
                count += 1
        stem = file_stem(s)
        schem.save(out_dir, stem, getattr(mcschematic.Version, config.MC_VERSION))
    except Exception as e:  # mcschematic raises plain exceptions
        return BuildResult(False, error=f"건축물 생성 실패: {e}")

    path = os.path.join(out_dir, f"{stem}.schem")
    if not os.path.isfile(path) or os.path.getsize(path) == 0:
        return BuildResult(False, error=".schem 파일 저장에 실패했습니다.")
    return BuildResult(True, file_path=path, block_count=count)


if __name__ == "__main__":
    w, d, h = (int(v) for v in (sys.argv[1:4] if len(sys.argv) >= 4 else (12, 8, 4)))
    wall = sys.argv[4] if len(sys.argv) > 4 else "south"
    off = int(sys.argv[5]) if len(sys.argv) > 5 else w // 2
    res = generate(BuildSettings(w, d, h, wall, off), out_dir="output")
    print(res)
