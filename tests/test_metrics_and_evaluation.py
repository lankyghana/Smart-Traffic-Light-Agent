"""Performance metrics and controller comparison."""

from types import SimpleNamespace

import pytest

from traffic_agent import config
from traffic_agent.agent import TableDrivenAgent
from traffic_agent.baseline import FixedTimeController
from traffic_agent.evaluation import aggregate, compare, head_to_head, improvement_table, plot_head_to_head
from traffic_agent.metrics import PerformanceTracker
from traffic_agent.scenarios import ArrivalGenerator, arrival_rates
from traffic_agent.simulation import Simulation


def q(n=0, s=0, e=0, w=0):
    return {"N": n, "S": s, "E": e, "W": w}


def test_wait_time_statistics():
    m = PerformanceTracker()
    m.record_crossings([SimpleNamespace(direction="N", wait_time=w) for w in (0, 4, 8, 20)])
    assert m.processed == 4
    assert m.avg_wait == pytest.approx(8.0)
    assert m.max_wait == 20
    assert m.processed_by_dir["N"] == 4


def test_time_weighted_queue_and_congestion():
    m = PerformanceTracker()
    for i in range(10):
        m.record_step(i + 1, 1.0, q(2, 2), "NS_GREEN")              # total 4 for 10 s
    for i in range(10):
        m.record_step(11 + i, 1.0, q(config.CONGESTION_QUEUE_THRESHOLD, 0, 0, 0), "EW_GREEN")  # 8 for 10 s
    assert m.avg_queue == pytest.approx(6.0)
    assert m.congestion_time == pytest.approx(10.0)
    assert m.avg_queue_by_dir()["N"] == pytest.approx(5.0)
    assert m.congestion_share == pytest.approx(0.5)


def test_throughput_per_minute():
    m = PerformanceTracker()
    m.record_crossings([SimpleNamespace(direction="E", wait_time=0)] * 30)
    for i in range(120):
        m.record_step(i + 1, 1.0, q(), "")
    assert m.throughput_per_min == pytest.approx(15.0)
    s = m.summary()
    assert s["vehicles_processed"] == 30 and s["vehicles_per_min"] == 15.0


def test_empty_tracker_is_safe():
    m = PerformanceTracker()
    assert m.avg_wait == m.max_wait == m.avg_queue == m.throughput_per_min == 0.0
    assert m.timeseries_frame().empty


def test_timeseries_sampling():
    m = PerformanceTracker()
    for i in range(100):
        m.record_step((i + 1) * 0.1, 0.1, q(1), "NS_GREEN")
    df = m.timeseries_frame()
    assert len(df) == 11          # samples at t=0.1, 1, 2, ..., 10
    assert {"time", "queue_N", "total_queue", "processed"} <= set(df.columns)


def test_arrivals_are_independent_of_controller():
    g1, g2 = ArrivalGenerator("rush_hour", 4, seed=9), ArrivalGenerator("rush_hour", 4, seed=9)
    assert g1.arrivals_until(300) == g2.arrivals_until(300)
    a = Simulation(TableDrivenAgent(), "balanced", 3, seed=5)
    f = Simulation(FixedTimeController(), "balanced", 3, seed=5)
    a.run(200, 0.1)
    f.run(200, 0.1)
    assert a.env.total_arrived == f.env.total_arrived


def test_arrival_rate_matches_density():
    r = arrival_rates("balanced", 3)
    assert r["N"] == pytest.approx(config.DENSITY_LEVELS[3][1] / 60)
    g = ArrivalGenerator("balanced", 3, seed=1)
    n = len(g.arrivals_until(3600))
    expected = 4 * config.DENSITY_LEVELS[3][1] * 60
    assert abs(n - expected) / expected < 0.08


def test_simulation_summary_contains_required_metrics():
    s = Simulation(TableDrivenAgent(), "balanced", 3, seed=1).run(120, 0.1)
    for k in ("vehicles_processed", "avg_wait_s", "max_wait_s", "avg_queue_len",
              "vehicles_per_min", "congestion_time_s", "table_hits", "table_misses"):
        assert k in s
    assert s["vehicles_processed"] > 0


def test_comparison_runs_both_controllers_on_same_traffic():
    summaries, ts = compare([("ns_heavy", 4)], seeds=[1], duration=200)
    assert set(summaries.controller) == {TableDrivenAgent.name, FixedTimeController.name}
    assert summaries.vehicles_arrived.nunique() == 1
    agg = aggregate(summaries)
    imp = improvement_table(agg)
    assert len(imp) == 1
    # with unbalanced demand the adaptive agent should clearly reduce waiting
    assert imp.avg_wait_s.iloc[0] < 0


def test_head_to_head_plot():
    df, ts = head_to_head("balanced", 3, 1, duration=60)
    fig = plot_head_to_head(df, ts)
    assert len(fig.axes) == 6
