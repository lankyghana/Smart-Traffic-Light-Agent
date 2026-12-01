"""Vehicle management: spawning, queues, car-following movement, waiting time.

Each approach is a single inbound lane modelled in one dimension. ``s`` is
the distance of a vehicle's *front bumper* from the spawn point. Vehicles
follow the Intelligent Driver Model (IDM), which gives realistic smooth
acceleration, braking, queue formation and queue discharge.

Stop-line logic
---------------
* RED    -> stop at the stop line.
* YELLOW -> stop if the vehicle can do so with comfortable braking,
            otherwise continue through (the classic "dilemma zone" rule).
* Once the front bumper passes the stop line the vehicle is committed and
  ignores the signal.
"""

from __future__ import annotations

import itertools
import math
from collections import deque
from dataclasses import dataclass, field

from . import config
from .signals import Light

_ids = itertools.count(1)


@dataclass
class Vehicle:
    direction: str
    vtype: str = "car"
    arrival_time: float = 0.0
    s: float = 0.0
    speed: float = 0.0
    wait_time: float = 0.0
    id: int = field(default_factory=lambda: next(_ids))
    entered_time: float | None = None   # time the front crossed the stop line

    def __post_init__(self) -> None:
        length, width, vmax, _p = config.VEHICLE_TYPES[self.vtype]
        self.length = float(length)
        self.width = float(width)
        self.max_speed = float(vmax)

    # ---------------------------------------------------------------- status
    @property
    def rear(self) -> float:
        return self.s - self.length

    @property
    def passed_stop_line(self) -> bool:
        return self.entered_time is not None

    @property
    def is_stopped(self) -> bool:
        return self.speed < config.STOPPED_SPEED

    @property
    def is_queued(self) -> bool:
        """Stopped (or crawling) before the stop line."""
        return not self.passed_stop_line and self.is_stopped

    @property
    def in_box(self) -> bool:
        """Any part of the vehicle is inside the intersection box."""
        return self.s > config.BOX_ENTRY_S and self.rear < config.BOX_EXIT_S

    @property
    def done(self) -> bool:
        return self.rear > config.EXIT_S

    def distance_to_stop_line(self) -> float:
        return config.STOP_LINE_S - self.s

    # --------------------------------------------------------------- physics
    def idm_acceleration(self, gap: float | None, leader_speed: float = 0.0) -> float:
        """IDM acceleration for a bumper-to-bumper ``gap`` (None = free road)."""
        a, b = config.IDM_ACCEL, config.IDM_DECEL
        v = self.speed
        free_term = 1.0 - (v / self.max_speed) ** 4
        if gap is None:
            return a * free_term
        dv = v - leader_speed
        s_star = config.IDM_MIN_GAP + max(0.0, v * config.IDM_HEADWAY + v * dv / (2 * math.sqrt(a * b)))
        gap = max(gap, 0.01)
        return a * (free_term - (s_star / gap) ** 2)

    def must_stop_for(self, light: Light) -> bool:
        """Whether the signal requires this vehicle to stop at the stop line."""
        if self.passed_stop_line:
            return False
        if light == Light.GREEN:
            return False
        if light == Light.RED:
            return True
        # YELLOW: stop only if comfortable braking distance is available.
        braking = self.speed ** 2 / (2 * config.IDM_DECEL)
        return braking <= self.distance_to_stop_line() + 1.0

    def update(self, dt: float, light: Light, leader: "Vehicle | None", now: float) -> bool:
        """Advance one step. Returns True if the vehicle crossed the stop line."""
        accs = []
        limit = math.inf
        if leader is not None:
            gap = leader.rear - self.s
            accs.append(self.idm_acceleration(gap, leader.speed))
            limit = min(limit, leader.rear - 0.5)
        if self.must_stop_for(light):
            # Treat the stop line as a stationary virtual vehicle whose rear is
            # one jam-gap beyond the line, so the front settles on the line.
            gap = config.STOP_LINE_S + config.IDM_MIN_GAP - self.s
            accs.append(self.idm_acceleration(gap, 0.0))
            limit = min(limit, config.STOP_LINE_S)
        acc = min(accs) if accs else self.idm_acceleration(None)
        acc = max(acc, -config.MAX_EMERGENCY_DECEL)

        self.speed = max(0.0, min(self.max_speed, self.speed + acc * dt))
        new_s = self.s + self.speed * dt
        if new_s > limit:
            new_s = max(self.s, limit)
            self.speed = 0.0 if new_s <= self.s else self.speed
        self.s = new_s

        if not self.passed_stop_line:
            if self.is_stopped:
                self.wait_time += dt
            if self.s >= config.STOP_LINE_S - 1e-6 and not self.must_stop_for(light):
                self.entered_time = now
                return True
        return False

    # -------------------------------------------------------- screen position
    def position(self) -> tuple[float, float, float]:
        """Centre (x, y) of the vehicle body on the canvas and heading (deg)."""
        c = config.CENTER
        mid = self.s - self.length / 2 - config.SPAWN_DISTANCE  # signed offset from centre
        off = config.LANE_OFFSET
        if self.direction == "N":      # southbound, keeps right -> west side
            return c - off, c + mid, 90.0
        if self.direction == "S":      # northbound -> east side
            return c + off, c - mid, 270.0
        if self.direction == "E":      # westbound -> north side
            return c - mid, c - off, 180.0
        return c + mid, c + off, 0.0   # "W" eastbound -> south side


class VehicleManager:
    """Owns the four inbound lanes, off-screen backlogs and spawning."""

    def __init__(self) -> None:
        self.lanes: dict[str, list[Vehicle]] = {d: [] for d in config.DIRECTIONS}
        # Vehicles that have arrived but cannot enter the screen yet because the
        # queue reaches the spawn point. They are part of the queue.
        self.backlog: dict[str, deque[tuple[float, str]]] = {d: deque() for d in config.DIRECTIONS}
        self.completed: int = 0

    # --------------------------------------------------------------- arrivals
    def add_arrival(self, direction: str, arrival_time: float, vtype: str) -> None:
        self.backlog[direction].append((arrival_time, vtype))

    def _try_spawn(self, direction: str, now: float) -> None:
        lane = self.lanes[direction]
        queue = self.backlog[direction]
        while queue:
            arrival_time, vtype = queue[0]
            last = lane[-1] if lane else None
            if last is not None and last.rear < config.IDM_MIN_GAP:
                return  # no room at the entry point
            v = Vehicle(direction, vtype, arrival_time=arrival_time)
            v.wait_time = max(0.0, now - arrival_time)  # time spent waiting off-screen
            if last is not None:
                gap = last.rear
                v.speed = min(v.max_speed, last.speed, math.sqrt(2 * config.IDM_DECEL * max(0.0, gap - config.IDM_MIN_GAP)))
            else:
                v.speed = v.max_speed * 0.85
            lane.append(v)
            queue.popleft()

    # ------------------------------------------------------------------ step
    def step(self, dt: float, lights: dict[str, Light], now: float) -> list[Vehicle]:
        """Move every vehicle; return those that crossed the stop line this step."""
        crossed: list[Vehicle] = []
        for d in config.DIRECTIONS:
            self._try_spawn(d, now)
            lane = self.lanes[d]
            leader = None
            for v in lane:  # front-most first
                if v.update(dt, lights[d], leader, now):
                    crossed.append(v)
                leader = v
            before = len(lane)
            self.lanes[d] = [v for v in lane if not v.done]
            self.completed += before - len(self.lanes[d])
        return crossed

    # --------------------------------------------------------------- sensing
    def approach_count(self, direction: str) -> int:
        """Vehicles on the approach that have not entered the intersection."""
        on_road = sum(1 for v in self.lanes[direction] if not v.passed_stop_line)
        return on_road + len(self.backlog[direction])

    def queued_count(self, direction: str) -> int:
        """Vehicles stopped before the stop line (including off-screen backlog)."""
        on_road = sum(1 for v in self.lanes[direction] if v.is_queued)
        return on_road + len(self.backlog[direction])

    def waiting_vehicles(self, direction: str) -> list[Vehicle]:
        return [v for v in self.lanes[direction] if not v.passed_stop_line]

    def current_max_wait(self, now: float) -> float:
        best = 0.0
        for d in config.DIRECTIONS:
            for v in self.waiting_vehicles(d):
                best = max(best, v.wait_time)
            for arrival_time, _ in self.backlog[d]:
                best = max(best, now - arrival_time)
        return best

    def all_vehicles(self) -> list[Vehicle]:
        return [v for d in config.DIRECTIONS for v in self.lanes[d]]
