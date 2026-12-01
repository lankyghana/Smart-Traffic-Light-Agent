"""Design-time tool that *authors* the lookup table CSV.

This module is **not used by the agent at runtime**. It plays the role of
the human designer who fills in the table: it walks the full state space
once, writes one row per state with an action and a human-readable
rationale, and saves the result to ``traffic_agent/data/lookup_table.csv``.

Writing 2,048 rows by hand would be error-prone, so the designer's intent is
captured as the design guidelines below and used to *fill the table offline*.
After that the CSV is the artefact: it can be reviewed, edited row by row,
or swapped for a different table, and the agent will follow it.

Design guidelines (levels scored EMPTY=0, LOW=1, MEDIUM=2, HIGH=3)
------------------------------------------------------------------
G = score of the two approaches that currently have green
C = score of the two cross approaches that are waiting at red

1. timer = MIN                -> KEEP   (let the green establish; hardware min-green)
2. C == 0                     -> KEEP   (nobody waiting on the cross street)
3. G == 0                     -> SWITCH (green is being wasted on an empty road)
4. timer = MAX                -> SWITCH (anti-starvation: cap green at ~40 s)
5. timer = NORMAL             -> SWITCH if C >= G + 2, or the cross street has a
                                 HIGH approach while green has at most LOW
6. timer = EXTENDED           -> SWITCH if C >= G, or the cross street has a HIGH
                                 approach and green does not
   otherwise                  -> KEEP
"""

from __future__ import annotations

import random
from pathlib import Path

from .actions import Action
from .lookup_table import DEFAULT_TABLE_PATH, LookupTable, TableEntry
from .state import TrafficState, all_states

SCORE = {"EMPTY": 0, "LOW": 1, "MEDIUM": 2, "HIGH": 3}


def design_action(state: TrafficState) -> tuple[Action, str]:
    """Designer's choice of action (and rationale) for one state."""
    if state.phase == "NS":
        green, cross = (state.north, state.south), (state.east, state.west)
        g_name, c_name = "N-S", "E-W"
    else:
        green, cross = (state.east, state.west), (state.north, state.south)
        g_name, c_name = "E-W", "N-S"
    g = sum(SCORE[x] for x in green)
    c = sum(SCORE[x] for x in cross)
    g_max = max(SCORE[x] for x in green)
    c_max = max(SCORE[x] for x in cross)

    if state.timer == "MIN":
        return Action.KEEP, "Minimum green not reached: hold phase"
    if c == 0:
        return Action.KEEP, f"No vehicles waiting on {c_name}: hold {g_name} green"
    if g == 0:
        return Action.SWITCH, f"{g_name} empty while {c_name} waits: switch"
    if state.timer == "MAX":
        return Action.SWITCH, "Maximum green reached: switch to prevent starvation"
    if state.timer == "NORMAL":
        if c >= g + 2:
            return Action.SWITCH, f"{c_name} demand ({c}) well above {g_name} ({g}): switch"
        if c_max == 3 and g_max <= 1:
            return Action.SWITCH, f"{c_name} has a HIGH queue, {g_name} is light: switch"
        return Action.KEEP, f"{g_name} demand ({g}) still comparable to {c_name} ({c}): hold"
    # EXTENDED
    if c >= g:
        return Action.SWITCH, f"Extended green and {c_name} demand ({c}) >= {g_name} ({g}): switch"
    if c_max == 3 and g_max < 3:
        return Action.SWITCH, f"Extended green and {c_name} has a HIGH queue: switch"
    return Action.KEEP, f"{g_name} still heavier ({g} vs {c}): extend green"


def build_table() -> LookupTable:
    entries = [
        TableEntry(i, s, *design_action(s)) for i, s in enumerate(all_states(), start=1)
    ]
    return LookupTable(entries, name="lookup_table.csv")


def build_partial_table(keep_fraction: float = 0.8, seed: int = 7) -> LookupTable:
    """A deliberately incomplete table, used to demonstrate unknown-state handling."""
    rng = random.Random(seed)
    full = build_table()
    kept = [e for e in full if rng.random() < keep_fraction]
    return LookupTable(kept, name=f"partial_table_{int(keep_fraction * 100)}.csv")


def write_default_table(path: str | Path = DEFAULT_TABLE_PATH) -> LookupTable:
    table = build_table()
    table.to_csv(path)
    return table


if __name__ == "__main__":  # pragma: no cover
    t = write_default_table()
    print(f"Wrote {len(t)} entries to {DEFAULT_TABLE_PATH} -> {t.action_counts()}")
