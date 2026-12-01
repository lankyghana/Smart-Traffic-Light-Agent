"""Smart Traffic Light Agent - a table-driven agent controlling a four-way intersection."""

from .actions import Action
from .agent import Decision, TableDrivenAgent
from .baseline import FixedTimeController
from .environment import TrafficEnvironment
from .lookup_table import LookupTable, TableEntry
from .percepts import Percept
from .simulation import Simulation
from .state import TrafficState

__all__ = [
    "Action", "Decision", "TableDrivenAgent", "FixedTimeController", "TrafficEnvironment",
    "LookupTable", "TableEntry", "Percept", "Simulation", "TrafficState",
]
__version__ = "1.0.0"
