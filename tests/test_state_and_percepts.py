"""Percept collection and state representation."""

import pytest

from traffic_agent import config
from traffic_agent.environment import TrafficEnvironment
from traffic_agent.percepts import Percept
from traffic_agent.signals import Phase
from traffic_agent.state import TrafficState, all_states, queue_level, timer_bucket
from traffic_agent.vehicles import Vehicle


@pytest.mark.parametrize("count,level", [
    (0, "EMPTY"), (1, "LOW"), (3, "LOW"), (4, "MEDIUM"), (7, "MEDIUM"), (8, "HIGH"), (40, "HIGH"),
])
def test_queue_level_boundaries(count, level):
    assert queue_level(count) == level


@pytest.mark.parametrize("elapsed,bucket", [
    (0, "MIN"), (5.99, "MIN"), (6.0, "NORMAL"), (19.9, "NORMAL"), (20, "EXTENDED"),
    (39.9, "EXTENDED"), (40, "MAX"), (500, "MAX"),
])
def test_timer_bucket_boundaries(elapsed, bucket):
    assert timer_bucket(elapsed) == bucket


def test_negative_inputs_rejected():
    with pytest.raises(ValueError):
        queue_level(-1)
    with pytest.raises(ValueError):
        timer_bucket(-0.1)


def test_state_key_roundtrip():
    st = TrafficState("NS", "NORMAL", "LOW", "EMPTY", "HIGH", "MEDIUM")
    assert st.key == "NS|NORMAL|LOW|EMPTY|HIGH|MEDIUM"
    assert TrafficState.from_key(st.key) == st
    assert st.short() == "NS/NORMAL/L0HM"
    with pytest.raises(ValueError):
        TrafficState.from_key("NS|NORMAL|LOW")
    with pytest.raises(ValueError):
        TrafficState.from_key("NS|NORMAL|LOW|EMPTY|HUGE|MEDIUM")


def test_state_space_enumeration_is_complete_and_unique():
    states = list(all_states())
    assert len(states) == len(set(states)) == 2048


def test_percept_validity(make_percept):
    assert make_percept(1, 2, 3, 4).is_valid()
    assert not Percept(0, {"N": 1, "S": 0, "E": 0}, "NS_GREEN").is_valid()          # missing W
    assert not Percept(0, {"N": -1, "S": 0, "E": 0, "W": 0}, "NS_GREEN").is_valid()  # negative
    assert not Percept(0, {"N": 1, "S": 0, "E": 0, "W": 0}, "PURPLE").is_valid()     # bad phase


def _place(env, direction, s, speed=0.0, vtype="car"):
    v = Vehicle(direction, vtype)
    v.s, v.speed = s, speed
    env.vehicles.lanes[direction].append(v)
    env.vehicles.lanes[direction].sort(key=lambda x: -x.s)
    return v


def test_environment_percept_counts_vehicles_per_approach():
    env = TrafficEnvironment(seed=0)
    _place(env, "N", 300)
    _place(env, "N", 200)
    _place(env, "E", 370)
    passed = _place(env, "S", 450, speed=100)
    passed.entered_time = 0.0               # already in the box -> not counted
    env.vehicles.add_arrival("W", 0.0, "car")  # off-screen backlog is counted
    p = env.get_percept()
    assert p.vehicle_counts == {"N": 2, "S": 0, "E": 1, "W": 1}
    assert p.phase == "NS_GREEN"
    assert p.is_valid()


def test_percept_reports_transition_phase():
    env = TrafficEnvironment(seed=0)
    env.signals.elapsed = config.MIN_GREEN
    env.signals.request_switch()
    assert env.signals.phase == Phase.NS_YELLOW
    assert env.get_percept().phase == "TRANSITION"


def test_queued_counts_only_stopped_vehicles():
    env = TrafficEnvironment(seed=0)
    _place(env, "N", 374, speed=0)
    _place(env, "N", 200, speed=80)
    assert env.get_percept().queued_counts["N"] == 1
