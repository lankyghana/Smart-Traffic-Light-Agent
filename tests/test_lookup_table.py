"""Lookup table correctness."""

import pytest

from traffic_agent.actions import Action
from traffic_agent.lookup_table import LookupTable, TableEntry
from traffic_agent.state import STATE_SPACE_SIZE, TrafficState, all_states
from traffic_agent.table_builder import build_table, design_action


def S(phase, timer, n, s, e, w):
    return TrafficState(phase, timer, n, s, e, w)


def test_table_covers_entire_state_space(default_table):
    assert STATE_SPACE_SIZE == 2048
    assert len(default_table) == STATE_SPACE_SIZE
    assert default_table.missing_states() == []
    assert default_table.coverage() == 1.0


def test_every_entry_has_valid_action_unique_id_and_rationale(default_table):
    ids = [e.entry_id for e in default_table]
    assert len(set(ids)) == len(ids)
    for e in default_table:
        assert e.action in (Action.KEEP, Action.SWITCH)
        assert e.rationale


def test_shipped_csv_matches_documented_design():
    """The CSV on disk must be exactly what the documented design guidelines specify."""
    shipped = LookupTable.load_default().as_dict()
    assert shipped == build_table().as_dict()


@pytest.mark.parametrize("state,expected", [
    # 1. minimum green -> always keep, even with a huge cross queue
    (S("NS", "MIN", "EMPTY", "EMPTY", "HIGH", "HIGH"), Action.KEEP),
    # 2. nobody waiting on the cross street -> keep
    (S("NS", "MAX", "HIGH", "HIGH", "EMPTY", "EMPTY"), Action.KEEP),
    (S("EW", "EXTENDED", "EMPTY", "EMPTY", "LOW", "EMPTY"), Action.KEEP),
    # 3. empty green, cross waiting -> switch
    (S("NS", "NORMAL", "EMPTY", "EMPTY", "LOW", "EMPTY"), Action.SWITCH),
    (S("EW", "NORMAL", "LOW", "EMPTY", "EMPTY", "EMPTY"), Action.SWITCH),
    # 4. maximum green with cross demand -> switch (anti-starvation)
    (S("NS", "MAX", "HIGH", "HIGH", "LOW", "EMPTY"), Action.SWITCH),
    # 5. normal green: cross much heavier -> switch; comparable -> keep
    (S("NS", "NORMAL", "LOW", "EMPTY", "MEDIUM", "LOW"), Action.SWITCH),
    (S("NS", "NORMAL", "LOW", "LOW", "LOW", "LOW"), Action.KEEP),
    (S("NS", "NORMAL", "LOW", "EMPTY", "HIGH", "EMPTY"), Action.SWITCH),
    # 6. extended green: switch if cross >= green, else extend
    (S("NS", "EXTENDED", "LOW", "LOW", "LOW", "LOW"), Action.SWITCH),
    (S("NS", "EXTENDED", "HIGH", "MEDIUM", "LOW", "EMPTY"), Action.KEEP),
])
def test_specific_entries(default_table, state, expected):
    assert default_table.action_for(state) == expected


def test_table_is_symmetric_between_axes(default_table):
    """Swapping the axes (and the phase) must give the same action."""
    for st in all_states():
        mirror = TrafficState("EW" if st.phase == "NS" else "NS", st.timer, st.east, st.west, st.north, st.south)
        assert default_table.action_for(st) == default_table.action_for(mirror)


def test_csv_roundtrip(tmp_path, default_table):
    p = tmp_path / "t.csv"
    default_table.to_csv(p)
    again = LookupTable.from_csv(p)
    assert again.as_dict() == default_table.as_dict()
    assert [e.entry_id for e in again] == [e.entry_id for e in default_table]


def test_duplicate_and_invalid_entries_rejected():
    st = S("NS", "MIN", "EMPTY", "EMPTY", "EMPTY", "EMPTY")
    t = LookupTable([TableEntry(1, st, Action.KEEP)])
    with pytest.raises(ValueError):
        t.add(TableEntry(2, st, Action.SWITCH))
    with pytest.raises(ValueError):
        LookupTable([TableEntry(1, S("XX", "MIN", "EMPTY", "EMPTY", "EMPTY", "EMPTY"), Action.KEEP)])


def test_invalid_action_in_csv_raises(tmp_path):
    p = tmp_path / "bad.csv"
    p.write_text("id,phase,timer,north,south,east,west,action,rationale\n"
                 "1,NS,MIN,EMPTY,EMPTY,EMPTY,EMPTY,JUMP,oops\n")
    with pytest.raises(ValueError, match="invalid action"):
        LookupTable.from_csv(p)


def test_lookup_of_none_returns_none(default_table):
    assert default_table.lookup(None) is None


def test_design_action_returns_rationale():
    action, why = design_action(S("NS", "MAX", "LOW", "EMPTY", "LOW", "EMPTY"))
    assert action == Action.SWITCH and "Maximum green" in why
