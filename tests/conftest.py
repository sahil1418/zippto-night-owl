import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "src")]
RAW = ROOT / "data" / "raw"
os.environ["NIGHTOWL_AI"] = "off"          # tests never use a real key or the network


def pytest_collection_modifyitems(items):
    """Tests marked `raw` need the original files, which are never committed."""
    if not (RAW / "orders.csv").exists():
        for i in items:
            if "raw" in i.keywords:
                i.add_marker(pytest.mark.skip(reason="run `python -m nightowl.pipeline` once to download the raw data"))


@pytest.fixture(scope="session")
def tables():
    from nightowl import quality
    return quality.load()


@pytest.fixture(scope="session")
def db():
    from nightowl import warehouse
    return warehouse.connect()
