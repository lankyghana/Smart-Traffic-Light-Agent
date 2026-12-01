"""The agent's action set."""

from __future__ import annotations

from enum import Enum


class Action(str, Enum):
    #: Keep the current green phase running.
    KEEP = "KEEP"
    #: End the current green: the signal goes yellow -> all-red -> cross green.
    SWITCH = "SWITCH"


ACTIONS = tuple(Action)
