import pytest

from blueprint.ocr_service import parse_number, run_ocr


@pytest.mark.parametrize("text,value", [
    ("12", 12), ("8", 8), (" 12 ", 12), ("12m", 12), ("12블록", 12), ("l2", 12), ("1O", 10),
    ("abc", None), ("", None), ("0", None), ("3x4", None), ("1 2", None), ("width", None),
])
def test_parse_number(text, value):
    assert parse_number(text) == value


class FakeEngine:
    def recognize(self, image):
        return [("12", 0.99, (10, 10, 40, 30)), ("hello", 0.99, (0, 0, 1, 1)), ("8", 0.1, (0, 0, 1, 1))]


def test_run_ocr_filters():
    res = run_ocr(None, FakeEngine())
    assert [(r.value, r.bbox) for r in res] == [(12, (10, 10, 40, 30))]
