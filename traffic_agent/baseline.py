"""Conventional fixed-time traffic light controller (comparison baseline).

It ignores vehicle counts entirely and switches every ``green_time`` seconds.
It uses the same signal hardware (yellow, all-red, min green) and receives
the same percepts on the same schedule as the table-driven agent.
"""

from __future__ import annotations

from collections import deque

from . import config
from .actions import Action
from .agent import Decision, InternalState
from .percepts import Percept


class FixedTimeController:
    name = "Fixed-Time Controller"
    short_name = "Fixed-time"

    def __init__(self, green_time: float = config.FIXED_GREEN_TIME, history: int = 1000):
        if green_time < config.MIN_GREEN:
            raise ValueError("green_time must be at least MIN_GREEN")
        self.green_time = green_time
        self._history = history
        self.reset()

    def reset(self) -> None:
        self.memory = InternalState()
        self.decisions: deque[Decision] = deque(maxlen=self._history)
        self.last_decision: Decision | None = None

    def __call__(self, percept: Percept) -> Action:
        return self.program(percept)

    def program(self, percept: Percept) -> Action:
        if percept.phase != self.memory.phase:
            self.memory.phase = percept.phase
            self.memory.phase_start = percept.time
        elapsed = self.memory.elapsed(percept.time)
        action = Action.SWITCH if elapsed >= self.green_time - 1e-6 else Action.KEEP
        d = Decision(percept.time, percept, None, action, False, None,
                     f"Fixed plan: {elapsed:.0f}s of {self.green_time:.0f}s green",
                     elapsed, "fixed-time plan")
        self.decisions.append(d)
        self.last_decision = d
        return action
