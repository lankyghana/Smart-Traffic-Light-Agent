"""The agent-environment loop.

    loop:
        environment advances one physics step
        metrics record the step
        every DECISION_INTERVAL (and whenever a new green starts):
            percept <- environment.get_percept()
            action  <- controller(percept)
            environment.apply_action(action)

Controllers are only consulted while a green phase is displayed: during
yellow / all-red the signal hardware is executing a transition and there is
nothing to decide.
"""

from __future__ import annotations

from typing import Callable, Protocol

from . import config
from .actions import Action
from .environment import ActionResult, TrafficEnvironment
from .metrics import PerformanceTracker
from .percepts import Percept
from .signals import GREEN_PHASES


class Controller(Protocol):
    name: str
    short_name: str
    last_decision: object

    def __call__(self, percept: Percept) -> Action: ...
    def reset(self) -> None: ...


class Simulation:
    def __init__(self, controller: Controller, scenario: str = "balanced",
                 density: int = config.DEFAULT_DENSITY, seed: int = 0):
        self.controller = controller
        self.seed = seed
        self._scenario = scenario
        self._density = density
        self.on_decision: Callable[[Percept, Action, ActionResult], None] | None = None
        self.reset()

    def reset(self, seed: int | None = None) -> None:
        if seed is not None:
            self.seed = seed
        self.env = TrafficEnvironment(self._scenario, self._density, self.seed)
        self.controller.reset()
        self.metrics = PerformanceTracker(self.controller.name)
        self._since_decision = config.DECISION_INTERVAL  # decide on the first tick
        self.last_percept: Percept | None = None
        self.last_result: ActionResult | None = None
        self.decision_count = 0
        self.switch_count = 0

    # ------------------------------------------------------------- settings
    def set_density(self, density: int) -> None:
        self._density = max(min(density, max(config.DENSITY_LEVELS)), min(config.DENSITY_LEVELS))
        self.env.set_density(self._density)

    def set_scenario(self, scenario: str) -> None:
        self._scenario = scenario
        self.env.set_scenario(scenario)

    def set_controller(self, controller: Controller) -> None:
        self.controller = controller
        self.reset()

    @property
    def density(self) -> int:
        return self._density

    @property
    def scenario(self) -> str:
        return self._scenario

    @property
    def time(self) -> float:
        return self.env.time

    # ----------------------------------------------------------------- loop
    def tick(self, dt: float = config.SIM_DT) -> None:
        result = self.env.step(dt)
        self.metrics.record_crossings(result.crossed)
        self.metrics.record_step(self.env.time, dt, self.env.queued_counts(), self.env.signals.phase.value)

        self._since_decision += dt
        new_green = any(tr.to_phase in GREEN_PHASES for tr in result.transitions)
        if new_green or self._since_decision >= config.DECISION_INTERVAL - 1e-9:
            self._since_decision = 0.0
            if self.env.signals.is_green_phase:
                self.decide()

    def decide(self) -> ActionResult:
        percept = self.env.get_percept()
        action = self.controller(percept)
        res = self.env.apply_action(action)
        self.last_percept, self.last_result = percept, res
        self.decision_count += 1
        if action == Action.SWITCH and res.applied:
            self.switch_count += 1
        if self.on_decision:
            self.on_decision(percept, action, res)
        return res

    def run(self, duration: float, dt: float = config.SIM_DT) -> dict:
        steps = int(round(duration / dt))
        for _ in range(steps):
            self.tick(dt)
        return self.summary()

    def summary(self) -> dict:
        s = self.metrics.summary()
        unserved = sum(self.env.vehicles.approach_count(d) for d in config.DIRECTIONS)
        s.update({
            "vehicles_arrived": self.env.total_arrived,
            "vehicles_unserved": unserved,
            "max_wait_unserved_s": round(self.env.vehicles.current_max_wait(self.env.time), 2),
            "phase_switches": self.switch_count,
        })
        agent_hits = getattr(self.controller, "hits", None)
        if agent_hits is not None:
            s["table_hits"] = agent_hits
            s["table_misses"] = self.controller.misses
        return s
