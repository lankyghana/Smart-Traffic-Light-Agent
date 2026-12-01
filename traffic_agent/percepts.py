"""Percepts: what the agent's sensors report about the environment.

A percept is a snapshot produced by the environment's sensors at one
instant. It deliberately contains *raw observations only* (vehicle counts and
the signal phase on display). Interpreting those observations into a
discrete state is the agent's job (see :mod:`traffic_agent.state`).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Mapping

from . import config

#: The phase reported by the signal sensor.
PERCEIVED_PHASES = ("NS_GREEN", "EW_GREEN", "TRANSITION")


@dataclass(frozen=True)
class Percept:
    """Sensor reading delivered to the agent.

    Attributes
    ----------
    time:
        Simulation clock at which the reading was taken (s).
    vehicle_counts:
        Vehicles detected on each approach that have not yet entered the
        intersection, keyed by direction ``"N"``, ``"S"``, ``"E"``, ``"W"``.
        This is the demand signal the agent uses.
    queued_counts:
        Of those, the vehicles that are stopped (informational; shown in GUI).
    phase:
        Signal phase currently displayed: ``NS_GREEN``, ``EW_GREEN`` or
        ``TRANSITION`` (yellow / all-red).
    """

    time: float
    vehicle_counts: Mapping[str, int]
    phase: str
    queued_counts: Mapping[str, int] = field(default_factory=dict)

    def count(self, direction: str) -> int:
        return int(self.vehicle_counts[direction])

    def is_valid(self) -> bool:
        """Sensor sanity check: all four directions present and non-negative."""
        if self.phase not in PERCEIVED_PHASES:
            return False
        for d in config.DIRECTIONS:
            c = self.vehicle_counts.get(d)
            if c is None or not isinstance(c, (int,)) or isinstance(c, bool) or c < 0:
                return False
        return True

    def describe(self) -> str:
        counts = " ".join(f"{d}={self.vehicle_counts.get(d, '?')}" for d in config.DIRECTIONS)
        return f"t={self.time:.1f}s phase={self.phase} {counts}"
