"""Traffic demand: scenarios, density levels and the Poisson arrival generator.

Arrivals are generated *independently of the signal controller*: every
approach has its own seeded random stream, so the table-driven agent and the
fixed-time controller see exactly the same vehicles arriving at exactly the
same times when they are evaluated with the same seed.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass
from typing import Callable

from . import config


@dataclass(frozen=True)
class Scenario:
    """A named traffic pattern: per-direction multipliers on the base rate."""

    name: str
    description: str
    weights: Callable[[float], dict[str, float]]


def _static(n: float, s: float, e: float, w: float) -> Callable[[float], dict[str, float]]:
    return lambda _t: {"N": n, "S": s, "E": e, "W": w}


def _rush_hour(t: float) -> dict[str, float]:
    """Demand that shifts from N-S to E-W and back over a 6-minute cycle."""
    phase = 0.5 + 0.5 * math.sin(2 * math.pi * t / 360.0)  # 0..1
    ns = 0.4 + 1.2 * phase
    ew = 0.4 + 1.2 * (1 - phase)
    return {"N": ns, "S": ns, "E": ew, "W": ew}


SCENARIOS: dict[str, Scenario] = {
    "balanced": Scenario("balanced", "Equal demand on all four approaches", _static(1, 1, 1, 1)),
    "ns_heavy": Scenario("ns_heavy", "Main road runs North-South", _static(1.6, 1.6, 0.4, 0.4)),
    "ew_heavy": Scenario("ew_heavy", "Main road runs East-West", _static(0.4, 0.4, 1.6, 1.6)),
    "one_way_peak": Scenario("one_way_peak", "Heavy inbound flow from the North", _static(2.0, 0.7, 0.6, 0.6)),
    "rush_hour": Scenario("rush_hour", "Demand swings between axes over time", _rush_hour),
}
SCENARIO_ORDER = list(SCENARIOS)


def arrival_rates(scenario: str, density: int, t: float = 0.0) -> dict[str, float]:
    """Arrival rate per approach in vehicles **per second** at time ``t``."""
    if density not in config.DENSITY_LEVELS:
        raise ValueError(f"density must be one of {sorted(config.DENSITY_LEVELS)}")
    base_per_min = config.DENSITY_LEVELS[density][1]
    weights = SCENARIOS[scenario].weights(t)
    return {d: base_per_min * weights[d] / 60.0 for d in config.DIRECTIONS}


def _pick_vehicle_type(rng: random.Random) -> str:
    r = rng.random()
    acc = 0.0
    for name, (_l, _w, _v, p) in config.VEHICLE_TYPES.items():
        acc += p
        if r <= acc:
            return name
    return "car"


class ArrivalGenerator:
    """Poisson arrival process per approach with its own random stream."""

    def __init__(self, scenario: str = "balanced", density: int = config.DEFAULT_DENSITY, seed: int = 0):
        if scenario not in SCENARIOS:
            raise ValueError(f"unknown scenario {scenario!r}")
        self.scenario = scenario
        self.density = density
        self.seed = seed
        self._rngs = {d: random.Random(f"{seed}-{d}") for d in config.DIRECTIONS}
        self._next: dict[str, float] = {}
        for d in config.DIRECTIONS:
            self._next[d] = self._sample_gap(d, 0.0)

    def _sample_gap(self, direction: str, t: float) -> float:
        rate = arrival_rates(self.scenario, self.density, t)[direction]
        rate = max(rate, 1e-6)
        return t + self._rngs[direction].expovariate(rate)

    def set_density(self, density: int, now: float) -> None:
        self.density = density
        for d in config.DIRECTIONS:  # resample so the change takes effect promptly
            self._next[d] = self._sample_gap(d, now)

    def set_scenario(self, scenario: str, now: float) -> None:
        if scenario not in SCENARIOS:
            raise ValueError(f"unknown scenario {scenario!r}")
        self.scenario = scenario
        for d in config.DIRECTIONS:
            self._next[d] = self._sample_gap(d, now)

    def arrivals_until(self, t_end: float) -> list[tuple[str, float, str]]:
        """Return all ``(direction, arrival_time, vehicle_type)`` up to ``t_end``."""
        out: list[tuple[str, float, str]] = []
        for d in config.DIRECTIONS:
            while self._next[d] <= t_end:
                t_arr = self._next[d]
                out.append((d, t_arr, _pick_vehicle_type(self._rngs[d])))
                self._next[d] = self._sample_gap(d, t_arr)
        out.sort(key=lambda x: x[1])
        return out
