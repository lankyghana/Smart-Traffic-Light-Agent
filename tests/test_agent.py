"""Agent action selection, internal state, traceability and unknown states."""

import inspect

from traffic_agent import agent as agent_module
from traffic_agent.actions import Action
from traffic_agent.agent import TableDrivenAgent
from traffic_agent.baseline import FixedTimeController
from traffic_agent.lookup_table import LookupTable
from traffic_agent.simulation import Simulation
from traffic_agent.state import TrafficState, all_states
from traffic_agent.table_builder import build_partial_table


def test_agent_selects_action_from_table(default_table, make_percept):
    agent = TableDrivenAgent(default_table)
    agent(make_percept(phase="NS_GREEN", time=0.0))                 # phase first seen at t=0
    action = agent(make_percept(1, 0, 5, 2, "NS_GREEN", time=10.0))  # NORMAL timer
    d = agent.last_decision
    assert d.state == TrafficState("NS", "NORMAL", "LOW", "EMPTY", "MEDIUM", "LOW")
    assert d.table_hit
    entry = default_table.lookup(d.state)
    assert action == entry.action and d.entry_id == entry.entry_id
    assert d.source == f"table row #{entry.entry_id}"


def test_internal_state_tracks_phase_duration(default_table, make_percept):
    agent = TableDrivenAgent(default_table)
    agent(make_percept(phase="EW_GREEN", time=100.0))
    agent(make_percept(phase="EW_GREEN", time=125.0))
    assert agent.memory.phase == "EW_GREEN"
    assert agent.last_decision.state.timer == "EXTENDED"
    agent(make_percept(phase="NS_GREEN", time=131.0))   # new phase resets the timer
    assert agent.last_decision.state.timer == "MIN"
    assert len(agent.percepts) == 3                      # percept history retained


def test_agent_obeys_any_table_even_counterintuitive_ones(make_percept):
    """Proves decisions come from the table: invert every action and the agent follows."""
    base = LookupTable.load_default().as_dict()
    inverted = {s: (Action.SWITCH if a == Action.KEEP else Action.KEEP) for s, a in base.items()}
    agent = TableDrivenAgent(LookupTable.from_mapping(inverted))
    agent(make_percept(phase="NS_GREEN", time=0))
    act = agent(make_percept(0, 0, 0, 0, "NS_GREEN", time=1))   # base table: KEEP
    assert act == Action.SWITCH


def test_every_state_maps_to_its_table_action(default_table):
    """For every state in the table, drive the agent into it and check the action."""
    agent = TableDrivenAgent(default_table)
    reps = {"EMPTY": 0, "LOW": 2, "MEDIUM": 5, "HIGH": 9}
    elapsed = {"MIN": 1.0, "NORMAL": 10.0, "EXTENDED": 30.0, "MAX": 50.0}
    from traffic_agent.percepts import Percept
    for st in all_states():
        agent.reset()
        phase = f"{st.phase}_GREEN"
        agent(Percept(0.0, {"N": 0, "S": 0, "E": 0, "W": 0}, phase))
        counts = {"N": reps[st.north], "S": reps[st.south], "E": reps[st.east], "W": reps[st.west]}
        act = agent(Percept(elapsed[st.timer], counts, phase))
        assert agent.last_decision.state == st
        assert act == default_table.action_for(st)


def test_simulation_trace_is_fully_traceable_to_table(default_table):
    agent = TableDrivenAgent(default_table, history=5000)
    sim = Simulation(agent, "rush_hour", 4, seed=3)
    sim.run(300, 0.1)
    trace = agent.trace_frame()
    assert len(trace) > 200
    assert trace["table_hit"].all()
    for d in agent.decisions:
        entry = default_table.lookup(d.state)
        assert entry is not None
        assert d.entry_id == entry.entry_id and d.action == entry.action


def test_agent_has_no_decision_logic_besides_lookup():
    """The agent must not import the table designer or compare vehicle counts itself."""
    src = inspect.getsource(agent_module)
    assert "table_builder" not in src
    assert "design_action" not in src
    prog = inspect.getsource(TableDrivenAgent.program)
    assert "self.table.lookup" in prog


# ----------------------------------------------------------- unknown states
def test_unknown_state_uses_default_and_is_logged(make_percept):
    st = TrafficState("NS", "NORMAL", "LOW", "EMPTY", "HIGH", "EMPTY")
    full = LookupTable.load_default().as_dict()
    full.pop(st)
    agent = TableDrivenAgent(LookupTable.from_mapping(full))
    agent(make_percept(phase="NS_GREEN", time=0))
    act = agent(make_percept(2, 0, 9, 0, "NS_GREEN", time=10))
    assert act == Action.KEEP
    d = agent.last_decision
    assert not d.table_hit and d.entry_id is None and d.state == st
    assert d.source.startswith("DEFAULT")
    assert agent.misses == 1 and agent.unknown_states[st.key] == 1


def test_invalid_percept_is_unknown_state():
    from traffic_agent.percepts import Percept
    agent = TableDrivenAgent()
    act = agent(Percept(0.0, {"N": 1, "S": -3, "E": 0, "W": 0}, "NS_GREEN"))
    assert act == Action.KEEP
    assert agent.last_decision.state is None
    assert agent.misses == 1


def test_empty_table_always_defaults(make_percept):
    agent = TableDrivenAgent(LookupTable([]))
    for t in range(5):
        assert agent(make_percept(9, 9, 9, 9, "EW_GREEN", time=t * 20)) == Action.KEEP
    assert agent.hits == 0 and agent.misses == 5 and agent.hit_rate == 0.0


def test_partial_table_runs_and_records_misses():
    table = build_partial_table(0.5, seed=1)
    assert 0.3 < table.coverage() < 0.7
    agent = TableDrivenAgent(table)
    sim = Simulation(agent, "balanced", 4, seed=1)
    s = sim.run(300, 0.1)
    assert agent.misses > 0 and agent.hits > 0
    assert s["table_misses"] == agent.misses
    for d in agent.decisions:
        assert d.table_hit == (d.state in table)


# ------------------------------------------------------------ fixed-time
def test_fixed_time_switches_on_schedule(make_percept):
    c = FixedTimeController(green_time=20)
    assert c(make_percept(9, 9, 9, 9, "NS_GREEN", time=0)) == Action.KEEP
    assert c(make_percept(0, 0, 0, 0, "NS_GREEN", time=19)) == Action.KEEP
    assert c(make_percept(0, 0, 0, 0, "NS_GREEN", time=20)) == Action.SWITCH
