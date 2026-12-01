import os
import sys
from pathlib import Path

import pytest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from traffic_agent.lookup_table import LookupTable  # noqa: E402
from traffic_agent.percepts import Percept  # noqa: E402


@pytest.fixture(scope="session")
def default_table() -> LookupTable:
    return LookupTable.load_default()


@pytest.fixture
def make_percept():
    def _make(n=0, s=0, e=0, w=0, phase="NS_GREEN", time=0.0):
        return Percept(time=time, vehicle_counts={"N": n, "S": s, "E": e, "W": w}, phase=phase)
    return _make
