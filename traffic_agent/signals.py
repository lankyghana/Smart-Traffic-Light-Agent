"""Traffic signal management.

The intersection runs a two-phase plan (North-South vs East-West). The
*decision* to change phase belongs to the controller (the table-driven agent
or the fixed-time baseline). The *mechanics* of a change - yellow, all-red
clearance, minimum green - are enforced here, as they are by real signal
hardware, so no controller can produce an unsafe sequence.

    NS_GREEN -> NS_YELLOW -> ALL_RED_TO_EW -> EW_GREEN -> EW_YELLOW -> ALL_RED_TO_NS -> NS_GREEN
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

from . import config


class Light(str, Enum):
    GREEN = "GREEN"
    YELLOW = "YELLOW"
    RED = "RED"


class Phase(str, Enum):
    NS_GREEN = "NS_GREEN"
    NS_YELLOW = "NS_YELLOW"
    ALL_RED_TO_EW = "ALL_RED_TO_EW"
    EW_GREEN = "EW_GREEN"
    EW_YELLOW = "EW_YELLOW"
    ALL_RED_TO_NS = "ALL_RED_TO_NS"


_NEXT = {
    Phase.NS_YELLOW: (Phase.ALL_RED_TO_EW, config.YELLOW_TIME),
    Phase.ALL_RED_TO_EW: (Phase.EW_GREEN, config.ALL_RED_TIME),
    Phase.EW_YELLOW: (Phase.ALL_RED_TO_NS, config.YELLOW_TIME),
    Phase.ALL_RED_TO_NS: (Phase.NS_GREEN, config.ALL_RED_TIME),
}
_YELLOW_OF = {Phase.NS_GREEN: Phase.NS_YELLOW, Phase.EW_GREEN: Phase.EW_YELLOW}
GREEN_PHASES = (Phase.NS_GREEN, Phase.EW_GREEN)


@dataclass(frozen=True)
class Transition:
    time: float
    from_phase: Phase
    to_phase: Phase


@dataclass(frozen=True)
class SwitchResult:
    accepted: bool
    reason: str


class SignalController:
    """Owns the signal phase and its timed transitions."""

    def __init__(self, initial: Phase = Phase.NS_GREEN):
        if initial not in GREEN_PHASES:
            raise ValueError("initial phase must be a green phase")
        self.phase = initial
        self.elapsed = 0.0          # time spent in the current phase
        self.time = 0.0             # controller clock
        self.history: list[Transition] = []

    # ----------------------------------------------------------------- queries
    @property
    def is_green_phase(self) -> bool:
        return self.phase in GREEN_PHASES

    @property
    def green_axis(self) -> str | None:
        if self.phase == Phase.NS_GREEN:
            return "NS"
        if self.phase == Phase.EW_GREEN:
            return "EW"
        return None

    def light_for(self, direction: str) -> Light:
        axis = config.AXIS_OF[direction]
        p = self.phase
        if axis == "NS":
            if p == Phase.NS_GREEN:
                return Light.GREEN
            if p == Phase.NS_YELLOW:
                return Light.YELLOW
            return Light.RED
        if p == Phase.EW_GREEN:
            return Light.GREEN
        if p == Phase.EW_YELLOW:
            return Light.YELLOW
        return Light.RED

    def lights(self) -> dict[str, Light]:
        return {d: self.light_for(d) for d in config.DIRECTIONS}

    # ---------------------------------------------------------------- commands
    def request_switch(self) -> SwitchResult:
        """Ask to end the current green. Starts the yellow interval if allowed."""
        if not self.is_green_phase:
            return SwitchResult(False, "transition already in progress")
        if self.elapsed < config.MIN_GREEN:
            return SwitchResult(False, f"minimum green ({config.MIN_GREEN:.0f}s) not reached")
        self._enter(_YELLOW_OF[self.phase])
        return SwitchResult(True, "switching")

    def update(self, dt: float) -> list[Transition]:
        """Advance the clock; returns the automatic transitions that happened."""
        changes: list[Transition] = []
        remaining = dt
        while remaining > 0:
            if self.phase in _NEXT:
                nxt, duration = _NEXT[self.phase]
                left = duration - self.elapsed
                if remaining >= left - 1e-9:
                    self.time += left
                    remaining -= left
                    changes.append(self._enter(nxt))
                    continue
            self.time += remaining
            self.elapsed += remaining
            remaining = 0
        return changes

    def _enter(self, phase: Phase) -> Transition:
        tr = Transition(self.time, self.phase, phase)
        self.history.append(tr)
        self.phase = phase
        self.elapsed = 0.0
        return tr
