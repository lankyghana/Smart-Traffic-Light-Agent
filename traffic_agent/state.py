"""State representation used as the key of the lookup table.

A full table indexed by *percept sequences* is infeasible (it grows as
|P|^t). Like every practical table-driven agent, ours compresses the
percept history into a small, discrete **state**:

    TrafficState(phase, timer, north, south, east, west)

* ``phase``  - which axis currently has green: ``NS`` or ``EW`` (perceived).
* ``timer``  - how long that green has lasted, bucketed:
               ``MIN`` (< 6 s) | ``NORMAL`` (6-20 s) | ``EXTENDED`` (20-40 s) | ``MAX`` (>= 40 s).
               This is *internal state*: the agent derives it from its memory
               of when it first perceived the current phase.
* ``north..west`` - vehicles detected on each approach, bucketed:
               ``EMPTY`` (0) | ``LOW`` (1-3) | ``MEDIUM`` (4-7) | ``HIGH`` (8+).

State space: 2 x 4 x 4^4 = 2,048 states.
"""

from __future__ import annotations

import itertools
from typing import Iterator, NamedTuple

from . import config

PHASES = ("NS", "EW")


class TrafficState(NamedTuple):
    phase: str
    timer: str
    north: str
    south: str
    east: str
    west: str

    @property
    def key(self) -> str:
        """Canonical string key, e.g. ``NS|NORMAL|LOW|EMPTY|HIGH|MEDIUM``."""
        return "|".join(self)

    @classmethod
    def from_key(cls, key: str) -> "TrafficState":
        parts = key.strip().split("|")
        if len(parts) != 6:
            raise ValueError(f"malformed state key {key!r}")
        state = cls(*parts)
        validate_state(state)
        return state

    def level(self, direction: str) -> str:
        return {"N": self.north, "S": self.south, "E": self.east, "W": self.west}[direction]

    def short(self) -> str:
        abbrev = {"EMPTY": "0", "LOW": "L", "MEDIUM": "M", "HIGH": "H"}
        lv = "".join(abbrev[x] for x in (self.north, self.south, self.east, self.west))
        return f"{self.phase}/{self.timer}/{lv}"


def queue_level(count: int) -> str:
    """Discretise a vehicle count into EMPTY / LOW / MEDIUM / HIGH."""
    if count < 0:
        raise ValueError("vehicle count cannot be negative")
    for name, upper in config.QUEUE_LEVELS:
        if count <= upper:
            return name
    raise AssertionError("unreachable")  # pragma: no cover


def timer_bucket(elapsed: float) -> str:
    """Discretise elapsed green time into MIN / NORMAL / EXTENDED / MAX."""
    if elapsed < 0:
        raise ValueError("elapsed time cannot be negative")
    for name, upper in config.TIMER_BUCKETS:
        if elapsed < upper:
            return name
    raise AssertionError("unreachable")  # pragma: no cover


def validate_state(state: TrafficState) -> None:
    if state.phase not in PHASES:
        raise ValueError(f"bad phase {state.phase!r}")
    if state.timer not in config.TIMER_BUCKET_NAMES:
        raise ValueError(f"bad timer bucket {state.timer!r}")
    for lv in state[2:]:
        if lv not in config.QUEUE_LEVEL_NAMES:
            raise ValueError(f"bad queue level {lv!r}")


def all_states() -> Iterator[TrafficState]:
    """Enumerate the complete abstract state space (2,048 states)."""
    for phase, timer in itertools.product(PHASES, config.TIMER_BUCKET_NAMES):
        for levels in itertools.product(config.QUEUE_LEVEL_NAMES, repeat=4):
            yield TrafficState(phase, timer, *levels)


STATE_SPACE_SIZE = len(PHASES) * len(config.TIMER_BUCKET_NAMES) * len(config.QUEUE_LEVEL_NAMES) ** 4
