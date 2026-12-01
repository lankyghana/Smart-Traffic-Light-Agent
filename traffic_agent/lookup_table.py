"""The lookup table: the *only* place where the agent's behaviour lives.

The table is stored as a plain CSV file (``traffic_agent/data/lookup_table.csv``)
with one row per state::

    id,phase,timer,north,south,east,west,action,rationale
    1,NS,MIN,EMPTY,EMPTY,EMPTY,EMPTY,KEEP,Minimum green not reached ...

At runtime it is loaded into a Python ``dict`` mapping
``TrafficState -> TableEntry``. The agent does nothing but look states up in
this dictionary - change a row in the CSV and the agent's behaviour changes
accordingly.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Iterator, Mapping

from .actions import Action
from .state import TrafficState, all_states, validate_state

DEFAULT_TABLE_PATH = Path(__file__).resolve().parent / "data" / "lookup_table.csv"
CSV_FIELDS = ["id", "phase", "timer", "north", "south", "east", "west", "action", "rationale"]


@dataclass(frozen=True)
class TableEntry:
    entry_id: int
    state: TrafficState
    action: Action
    rationale: str = ""


class LookupTable:
    """Dictionary-backed state -> action table."""

    def __init__(self, entries: Iterable[TableEntry] = (), name: str = "lookup table"):
        self.name = name
        self._table: dict[TrafficState, TableEntry] = {}
        for e in entries:
            self.add(e)

    # ------------------------------------------------------------- building
    def add(self, entry: TableEntry) -> None:
        validate_state(entry.state)
        if entry.state in self._table:
            raise ValueError(f"duplicate table entry for state {entry.state.key}")
        if not isinstance(entry.action, Action):
            raise ValueError(f"invalid action {entry.action!r}")
        self._table[entry.state] = entry

    @classmethod
    def from_mapping(cls, mapping: Mapping[TrafficState, Action], name: str = "custom table") -> "LookupTable":
        return cls(
            (TableEntry(i, s, a, "custom entry") for i, (s, a) in enumerate(mapping.items(), start=1)),
            name=name,
        )

    # --------------------------------------------------------------- lookup
    def lookup(self, state: TrafficState | None) -> TableEntry | None:
        """Return the entry for ``state`` or ``None`` if the state is not in the table."""
        if state is None:
            return None
        return self._table.get(state)

    def action_for(self, state: TrafficState) -> Action:
        return self._table[state].action

    def __contains__(self, state: object) -> bool:
        return state in self._table

    def __len__(self) -> int:
        return len(self._table)

    def __iter__(self) -> Iterator[TableEntry]:
        return iter(sorted(self._table.values(), key=lambda e: e.entry_id))

    def as_dict(self) -> dict[TrafficState, Action]:
        return {s: e.action for s, e in self._table.items()}

    def missing_states(self) -> list[TrafficState]:
        return [s for s in all_states() if s not in self._table]

    def coverage(self) -> float:
        total = sum(1 for _ in all_states())
        return len(self._table) / total

    def action_counts(self) -> dict[str, int]:
        out = {a.value: 0 for a in Action}
        for e in self._table.values():
            out[e.action.value] += 1
        return out

    # -------------------------------------------------------------- storage
    def to_csv(self, path: str | Path) -> None:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", newline="", encoding="utf-8") as fh:
            writer = csv.writer(fh)
            writer.writerow(CSV_FIELDS)
            for e in self:
                writer.writerow([e.entry_id, *e.state, e.action.value, e.rationale])

    @classmethod
    def from_csv(cls, path: str | Path) -> "LookupTable":
        path = Path(path)
        entries = []
        with path.open(newline="", encoding="utf-8") as fh:
            reader = csv.DictReader(fh)
            missing = set(CSV_FIELDS) - set(reader.fieldnames or [])
            if missing:
                raise ValueError(f"{path}: missing columns {sorted(missing)}")
            for row in reader:
                state = TrafficState(row["phase"], row["timer"], row["north"], row["south"], row["east"], row["west"])
                try:
                    action = Action(row["action"].strip().upper())
                except ValueError as exc:
                    raise ValueError(f"{path}: row {row['id']} has invalid action {row['action']!r}") from exc
                entries.append(TableEntry(int(row["id"]), state, action, row.get("rationale", "")))
        return cls(entries, name=path.name)

    @classmethod
    def load_default(cls) -> "LookupTable":
        return cls.from_csv(DEFAULT_TABLE_PATH)
