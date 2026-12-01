"""The traffic environment: a four-way intersection.

The environment owns the world (vehicles, signals, arrivals) and exposes the
two operations an agent needs:

* :meth:`TrafficEnvironment.get_percept` - sensors -> :class:`Percept`
* :meth:`TrafficEnvironment.apply_action` - :class:`Action` -> actuators

It has no knowledge of how decisions are made.
"""

from __future__ import annotations

from dataclasses import dataclass

from . import config
from .actions import Action
from .percepts import Percept
from .scenarios import ArrivalGenerator
from .signals import Phase, SignalController, Transition
from .vehicles import Vehicle, VehicleManager


@dataclass(frozen=True)
class ActionResult:
    action: Action
    applied: bool
    message: str


@dataclass
class StepResult:
    crossed: list[Vehicle]
    transitions: list[Transition]


class TrafficEnvironment:
    def __init__(self, scenario: str = "balanced", density: int = config.DEFAULT_DENSITY, seed: int = 0):
        self.seed = seed
        self.time = 0.0
        self.arrivals = ArrivalGenerator(scenario, density, seed)
        self.vehicles = VehicleManager()
        self.signals = SignalController(Phase.NS_GREEN)
        self.total_arrived = 0

    # --------------------------------------------------------------- settings
    @property
    def scenario(self) -> str:
        return self.arrivals.scenario

    @property
    def density(self) -> int:
        return self.arrivals.density

    def set_density(self, density: int) -> None:
        density = max(min(density, max(config.DENSITY_LEVELS)), min(config.DENSITY_LEVELS))
        self.arrivals.set_density(density, self.time)

    def set_scenario(self, scenario: str) -> None:
        self.arrivals.set_scenario(scenario, self.time)

    # ------------------------------------------------------------------- step
    def step(self, dt: float) -> StepResult:
        t_end = self.time + dt
        for direction, t_arr, vtype in self.arrivals.arrivals_until(t_end):
            self.vehicles.add_arrival(direction, t_arr, vtype)
            self.total_arrived += 1
        crossed = self.vehicles.step(dt, self.signals.lights(), t_end)
        transitions = self.signals.update(dt)
        self.time = t_end
        return StepResult(crossed, transitions)

    # ---------------------------------------------------------------- sensors
    def perceived_phase(self) -> str:
        if self.signals.phase == Phase.NS_GREEN:
            return "NS_GREEN"
        if self.signals.phase == Phase.EW_GREEN:
            return "EW_GREEN"
        return "TRANSITION"

    def get_percept(self) -> Percept:
        return Percept(
            time=round(self.time, 6),
            vehicle_counts={d: self.vehicles.approach_count(d) for d in config.DIRECTIONS},
            queued_counts={d: self.vehicles.queued_count(d) for d in config.DIRECTIONS},
            phase=self.perceived_phase(),
        )

    # -------------------------------------------------------------- actuators
    def apply_action(self, action: Action) -> ActionResult:
        if action == Action.KEEP:
            return ActionResult(action, True, "hold current phase")
        if action == Action.SWITCH:
            res = self.signals.request_switch()
            return ActionResult(action, res.accepted, res.reason)
        raise ValueError(f"unknown action {action!r}")

    # ---------------------------------------------------------------- queries
    def queued_counts(self) -> dict[str, int]:
        return {d: self.vehicles.queued_count(d) for d in config.DIRECTIONS}
