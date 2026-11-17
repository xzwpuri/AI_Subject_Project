"""Test B / D / E with the real PaddleOCR model."""
import cv2
import pytest
from make_sample import make_sample

from blueprint.models import BuildSettings
from blueprint.pipeline import analyze
from blueprint.schematic_generator import generate

pytestmark = pytest.mark.ocr


@pytest.mark.parametrize("w,d,doors,kw", [
    (12, 8, (("top", 0.5),), {}),
    (14, 9, (("bottom", 0.6),), dict(dim_lines=True, shade=True, thickness=10, skew=4.0)),
    (20, 6, (("right", 0.5),), dict(dim_lines=True)),
])
def test_image_to_schem(tmp_path, w, d, doors, kw):
    img = cv2.imread(make_sample(str(tmp_path / "p.png"), w, d, doors, seed=4, **kw))
    a = analyze(img)
    assert (a.width, a.depth) == (w, d), a.messages
    assert a.door_detected
    res = generate(a.settings(4), out_dir=str(tmp_path / "out"))
    assert res.success and res.file_path.endswith(f"minecraft_house_{w}x{d}.schem")


def test_user_correction_is_used(tmp_path):
    a = analyze(cv2.imread(make_sample(str(tmp_path / "p.png"), 12, 8, seed=0)))
    s = a.settings(4)
    fixed = BuildSettings(13, s.depth, s.height, s.door_wall, s.door_offset)
    res = generate(fixed, out_dir=str(tmp_path / "out"))
    assert a.width == 12 and res.file_path.endswith("minecraft_house_13x8.schem")
