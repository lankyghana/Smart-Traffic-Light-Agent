"""The Table-Driven Agent.

Russell & Norvig's TABLE-DRIVEN-AGENT::

    function TABLE-DRIVEN-AGENT(percept) returns an action
        persistent: percepts, a sequence, initially empty
                    table, a table of actions, indexed by percept sequences
        append percept to the end of percepts
        action <- LOOKUP(percepts, table)
        return action

Indexing by the raw percept *sequence* is infeasible, so this agent keeps the
sequence but summarises it into a discrete internal state (current phase and
how long it has lasted) before the lookup::

    function SMART-TRAFFIC-AGENT(percept) returns an action
        append percept to percepts                 # percept history
        memory <- UPDATE-MEMORY(memory, percept)   # internal state
        state  <- INTERPRET(percept, memory)       # TrafficState
        entry  <- table[state]                     # dictionary lookup
        if entry is missing: action <- DEFAULT_ACTION (KEEP), log unknown state
        else:                action <- entry.action
        return action

There is no other decision logic in this class: every action is either a
table entry (with its row id recorded) or the documented default for a
state the table does not contain.
"""

from __future__ import annotations

from collections import Counter, deque
from dataclasses import dataclass

from .actions import Action
from .lookup_table import LookupTable
from .percepts import Percept
from .state import TrafficState, queue_level, timer_bucket

UNKNOWN_STATE_DEFAULT = Action.KEEP


@dataclass(frozen=True)
class Decision:
    """A traceable record of one agent decision."""

    time: float
    percept: Percept
    state: TrafficState | None
    action: Action
    table_hit: bool
    entry_id: int | None
    rationale: str
    phase_elapsed: float
    source: str

    def as_row(self) -> dict:
        return {
            "time": round(self.time, 2),
            "phase": self.percept.phase,
            **{f"count_{d}": self.percept.vehicle_counts.get(d) for d in ("N", "S", "E", "W")},
            "phase_elapsed": round(self.phase_elapsed, 2),
            "state": self.state.key if self.state else None,
            "table_hit": self.table_hit,
            "entry_id": self.entry_id,
            "action": self.action.value,
            "source": self.source,
            "rationale": self.rationale,
        }


@dataclass
class InternalState:
    """What the agent remembers between percepts."""

    phase: str | None = None
    phase_start: float = 0.0

    def elapsed(self, now: float) -> float:
        return max(0.0, now - self.phase_start)


class TableDrivenAgent:
    """Selects actions exclusively by looking states up in a :class:`LookupTable`."""

    name = "Table-Driven Agent"
    short_name = "Agent"

    def __init__(self, table: LookupTable | None = None, history: int = 1000,
                 default_action: Action = UNKNOWN_STATE_DEFAULT):
        self.table = table if table is not None else LookupTable.load_default()
        self.default_action = default_action
        self._history = history
        self.reset()

    def reset(self) -> None:
        self.percepts: deque[Percept] = deque(maxlen=self._history)
        self.memory = InternalState()
        self.decisions: deque[Decision] = deque(maxlen=self._history)
        self.hits = 0
        self.misses = 0
        self.unknown_states: Counter[str] = Counter()
        self.last_decision: Decision | None = None

    # --------------------------------------------------------------- program
    def __call__(self, percept: Percept) -> Action:
        return self.program(percept)

    def program(self, percept: Percept) -> Action:
        self.percepts.append(percept)
        self.update_memory(percept)
        state = self.interpret(percept)
        entry = self.table.lookup(state)
        elapsed = self.memory.elapsed(percept.time)

        if entry is not None:
            self.hits += 1
            decision = Decision(percept.time, percept, state, entry.action, True, entry.entry_id,
                                entry.rationale, elapsed, f"table row #{entry.entry_id}")
        else:
            self.misses += 1
            key = state.key if state is not None else f"<invalid percept: {percept.describe()}>"
            self.unknown_states[key] += 1
            decision = Decision(percept.time, percept, state, self.default_action, False, None,
                                "State not in lookup table: default action", elapsed,
                                "DEFAULT (unknown state)")
        self.decisions.append(decision)
        self.last_decision = decision
        return decision.action

    # ------------------------------------------------------- internal state
    def update_memory(self, percept: Percept) -> None:
        """Remember when the currently displayed phase was first perceived."""
        if percept.phase != self.memory.phase:
            self.memory.phase = percept.phase
            self.memory.phase_start = percept.time

    def interpret(self, percept: Percept) -> TrafficState | None:
        """Map a percept (+ memory) to a discrete :class:`TrafficState`.

        Returns ``None`` for percepts that cannot be represented (sensor
        fault, or the signal is in a yellow/all-red transition).
        """
        if not percept.is_valid() or percept.phase == "TRANSITION":
            return None
        c = percept.vehicle_counts
        return TrafficState(
            phase=percept.phase.split("_")[0],
            timer=timer_bucket(self.memory.elapsed(percept.time)),
            north=queue_level(c["N"]),
            south=queue_level(c["S"]),
            east=queue_level(c["E"]),
            west=queue_level(c["W"]),
        )

    # ---------------------------------------------------------------- stats
    @property
    def hit_rate(self) -> float:
        total = self.hits + self.misses
        return self.hits / total if total else 1.0

    def trace_frame(self):
        import pandas as pd
        return pd.DataFrame([d.as_row() for d in self.decisions])
