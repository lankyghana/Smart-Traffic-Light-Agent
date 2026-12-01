"""Vehicle movement, queues, spawning and waiting-time calculation."""

import pytest

from traffic_agent import config
from traffic_agent.agent import TableDrivenAgent
from traffic_agent.baseline import FixedTimeController
from traffic_agent.signals import Light
from traffic_agent.simulation import Simulation
from traffic_agent.vehicles import Vehicle, VehicleManager

DT = 0.05


def drive(v, light, seconds, leader=None, t0=0.0):
    t = t0
    crossed = False
    for _ in range(int(seconds / DT)):
        t += DT
        crossed |= v.update(DT, light, leader, t)
    return crossed


def test_vehicle_moves_on_green_and_crosses():
    v = Vehicle("N")
    assert drive(v, Light.GREEN, 10)
    assert v.passed_stop_line and v.s > config.STOP_LINE_S
    assert v.speed == pytest.approx(v.max_speed, rel=0.05)


def test_vehicle_stops_at_red_before_stop_line():
    v = Vehicle("E")
    v.speed = v.max_speed
    crossed = drive(v, Light.RED, 20)
    assert not crossed
    assert v.speed < config.STOPPED_SPEED
    assert config.STOP_LINE_S - 10 <= v.s <= config.STOP_LINE_S + 1e-6


def test_stopped_vehicle_starts_when_light_turns_green():
    v = Vehicle("W")
    drive(v, Light.RED, 15)
    assert drive(v, Light.GREEN, 5)


def test_follower_keeps_gap_and_never_overlaps():
    leader, follower = Vehicle("S"), Vehicle("S")
    leader.s, follower.s = 300, 200
    follower.speed = follower.max_speed
    for _ in range(int(20 / DT)):
        leader.update(DT, Light.RED, None, 0)
        follower.update(DT, Light.RED, leader, 0)
        assert follower.s <= leader.rear + 1e-6
    assert leader.rear - follower.s >= config.IDM_MIN_GAP - 2


def test_yellow_dilemma_zone():
    near_fast = Vehicle("N")
    near_fast.s, near_fast.speed = config.STOP_LINE_S - 10, 120   # cannot stop in 10 px
    assert not near_fast.must_stop_for(Light.YELLOW)
    far = Vehicle("N")
    far.s, far.speed = 100, 120
    assert far.must_stop_for(Light.YELLOW)


def test_committed_vehicle_ignores_red():
    v = Vehicle("N")
    v.s, v.speed, v.entered_time = config.STOP_LINE_S + 5, 100, 0.0
    drive(v, Light.RED, 2)
    assert v.s > config.BOX_EXIT_S


def test_wait_time_accumulates_only_while_stopped():
    v = Vehicle("S")
    v.speed = v.max_speed
    drive(v, Light.GREEN, 1.0)
    assert v.wait_time == 0.0
    drive(v, Light.RED, 15)       # approach + stop
    w = v.wait_time
    assert w > 5
    drive(v, Light.RED, 4)
    assert v.wait_time == pytest.approx(w + 4, abs=DT)
    drive(v, Light.GREEN, 5)      # no further waiting after crossing
    assert v.wait_time == pytest.approx(w + 4, abs=0.5)


def test_backlog_time_counts_as_waiting():
    vm = VehicleManager()
    vm.add_arrival("N", 0.0, "car")
    lights = {d: Light.RED for d in config.DIRECTIONS}
    vm.step(DT, lights, 3.0)       # spawned at t=3 after arriving at t=0
    assert vm.lanes["N"][0].wait_time >= 3.0


def test_queue_forms_and_spawning_respects_space():
    vm = VehicleManager()
    lights = {d: Light.RED for d in config.DIRECTIONS}
    for i in range(30):
        vm.add_arrival("W", 0.0, "car")
    t = 0.0
    for _ in range(int(60 / DT)):
        t += DT
        vm.step(DT, lights, t)
    lane = vm.lanes["W"]
    assert 5 <= len(lane) < 30 and len(vm.backlog["W"]) > 0
    for a, b in zip(lane, lane[1:]):
        assert b.s <= a.rear
    assert vm.queued_count("W") == 30
    assert vm.approach_count("W") == 30


def test_vehicle_positions_follow_lanes():
    for d, (dx, dy) in {"N": (-1, 0), "S": (1, 0), "E": (0, -1), "W": (0, 1)}.items():
        v = Vehicle(d)
        v.s = config.SPAWN_DISTANCE + v.length / 2   # body centred on the intersection
        x, y, _ = v.position()
        assert (x, y) == (config.CENTER + dx * config.LANE_OFFSET, config.CENTER + dy * config.LANE_OFFSET)


@pytest.mark.parametrize("ctrl", [TableDrivenAgent, FixedTimeController])
def test_no_conflicting_vehicles_inside_intersection(ctrl):
    sim = Simulation(ctrl(), "rush_hour", 5, seed=11)
    for _ in range(int(400 / 0.1)):
        sim.tick(0.1)
        inside = [v for v in sim.env.vehicles.all_vehicles() if v.in_box]
        axes = {config.AXIS_OF[v.direction] for v in inside}
        assert len(axes) <= 1, f"conflict at t={sim.time:.1f}"
