"""Traffic signal transitions."""

import pytest

from traffic_agent import config
from traffic_agent.actions import Action
from traffic_agent.environment import TrafficEnvironment
from traffic_agent.signals import Light, Phase, SignalController


def test_initial_state():
    sc = SignalController()
    assert sc.phase == Phase.NS_GREEN
    assert sc.lights() == {"N": Light.GREEN, "S": Light.GREEN, "E": Light.RED, "W": Light.RED}
    with pytest.raises(ValueError):
        SignalController(Phase.NS_YELLOW)


def test_green_holds_without_request():
    sc = SignalController()
    sc.update(500)
    assert sc.phase == Phase.NS_GREEN


def test_min_green_is_enforced():
    sc = SignalController()
    sc.update(config.MIN_GREEN - 0.5)
    res = sc.request_switch()
    assert not res.accepted and "minimum green" in res.reason
    assert sc.phase == Phase.NS_GREEN


def test_full_cycle_sequence_and_timing():
    sc = SignalController()
    sc.update(config.MIN_GREEN)
    assert sc.request_switch().accepted
    assert sc.phase == Phase.NS_YELLOW
    assert sc.lights()["N"] == Light.YELLOW and sc.lights()["E"] == Light.RED
    sc.update(config.YELLOW_TIME - 0.01)
    assert sc.phase == Phase.NS_YELLOW
    sc.update(0.02)
    assert sc.phase == Phase.ALL_RED_TO_EW
    assert set(sc.lights().values()) == {Light.RED}
    sc.update(config.ALL_RED_TIME)
    assert sc.phase == Phase.EW_GREEN
    assert sc.lights() == {"N": Light.RED, "S": Light.RED, "E": Light.GREEN, "W": Light.GREEN}
    # and back again
    sc.update(config.MIN_GREEN)
    sc.request_switch()
    sc.update(config.YELLOW_TIME + config.ALL_RED_TIME)
    assert sc.phase == Phase.NS_GREEN
    phases = [t.to_phase for t in sc.history]
    assert phases == [Phase.NS_YELLOW, Phase.ALL_RED_TO_EW, Phase.EW_GREEN,
                      Phase.EW_YELLOW, Phase.ALL_RED_TO_NS, Phase.NS_GREEN]


def test_switch_request_ignored_during_transition():
    sc = SignalController()
    sc.update(config.MIN_GREEN)
    sc.request_switch()
    res = sc.request_switch()
    assert not res.accepted and sc.phase == Phase.NS_YELLOW


def test_large_dt_crosses_several_transitions():
    sc = SignalController()
    sc.update(config.MIN_GREEN)
    sc.request_switch()
    sc.update(config.YELLOW_TIME + config.ALL_RED_TIME + 1.0)
    assert sc.phase == Phase.EW_GREEN
    assert sc.elapsed == pytest.approx(1.0)


def test_never_two_axes_green_or_yellow():
    sc = SignalController()
    for step in range(4000):
        if step % 150 == 0:
            sc.request_switch()
        sc.update(0.05)
        lights = sc.lights()
        ns_go = lights["N"] != Light.RED
        ew_go = lights["E"] != Light.RED
        assert not (ns_go and ew_go)
        assert lights["N"] == lights["S"] and lights["E"] == lights["W"]


def test_environment_apply_action():
    env = TrafficEnvironment(seed=0)
    assert env.apply_action(Action.KEEP).applied
    early = env.apply_action(Action.SWITCH)
    assert not early.applied
    env.step(config.MIN_GREEN)
    assert env.apply_action(Action.SWITCH).applied
    assert env.signals.phase == Phase.NS_YELLOW
