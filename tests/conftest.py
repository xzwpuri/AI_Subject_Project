import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))


def pytest_addoption(parser):
    parser.addoption("--skip-ocr", action="store_true", help="skip tests that load PaddleOCR")


def pytest_collection_modifyitems(config, items):
    if config.getoption("--skip-ocr"):
        skip = pytest.mark.skip(reason="--skip-ocr")
        for it in items:
            if "ocr" in it.keywords:
                it.add_marker(skip)
