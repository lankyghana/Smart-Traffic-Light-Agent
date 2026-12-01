"""Global constants for the Smart Traffic Light simulation.

All distances are in *pixels* and all times in *simulated seconds*.
A rough real-world scale is 1 px ~ 0.14 m, so a 32 px car is ~4.5 m long
and 120 px/s is ~60 km/h.
"""

from __future__ import annotations

# --------------------------------------------------------------------------- #
# Directions
# --------------------------------------------------------------------------- #
#: A direction names the approach a vehicle comes FROM.
#: "N" = vehicle arrives from the north and travels south.
DIRECTIONS: tuple[str, ...] = ("N", "S", "E", "W")
DIRECTION_NAMES = {"N": "North", "S": "South", "E": "East", "W": "West"}
AXIS_OF = {"N": "NS", "S": "NS", "E": "EW", "W": "EW"}
AXES: tuple[str, ...] = ("NS", "EW")

# --------------------------------------------------------------------------- #
# Geometry (pixels). Each approach is modelled as a 1-D path; ``s`` is the
# distance travelled by the vehicle's front bumper since spawning.
# --------------------------------------------------------------------------- #
CANVAS_SIZE = 800
CENTER = CANVAS_SIZE // 2
ROAD_HALF_WIDTH = 60          # road is 120 px wide (one lane each way)
LANE_OFFSET = 30              # lane centre offset from road centre line
SPAWN_DISTANCE = 440          # spawn point distance from the centre
STOP_LINE_GAP = 6             # stop line sits this far before the box edge

BOX_ENTRY_S = SPAWN_DISTANCE - ROAD_HALF_WIDTH          # 380
BOX_EXIT_S = SPAWN_DISTANCE + ROAD_HALF_WIDTH           # 500
STOP_LINE_S = BOX_ENTRY_S - STOP_LINE_GAP               # 374
EXIT_S = 2 * SPAWN_DISTANCE + 60                        # fully off-screen

# --------------------------------------------------------------------------- #
# Vehicle dynamics: Intelligent Driver Model (IDM)
# --------------------------------------------------------------------------- #
IDM_ACCEL = 150.0             # max acceleration a (px/s^2)
IDM_DECEL = 250.0             # comfortable deceleration b (px/s^2)
IDM_MIN_GAP = 8.0             # jam distance s0 (px)
IDM_HEADWAY = 1.0             # desired time headway T (s)
MAX_EMERGENCY_DECEL = 1200.0  # cap on deceleration (px/s^2)
STOPPED_SPEED = 4.0           # below this a vehicle counts as stopped (px/s)

#: name -> (length px, width px, max speed px/s, probability)
VEHICLE_TYPES = {
    "car": (32, 18, 120.0, 0.72),
    "bus": (52, 21, 95.0, 0.13),
    "motorbike": (18, 9, 135.0, 0.15),
}

# --------------------------------------------------------------------------- #
# Traffic signals
# --------------------------------------------------------------------------- #
YELLOW_TIME = 3.0
ALL_RED_TIME = 2.0
MIN_GREEN = 6.0               # safety interlock enforced by the signal hardware

# --------------------------------------------------------------------------- #
# Agent / state abstraction
# --------------------------------------------------------------------------- #
DECISION_INTERVAL = 1.0       # agent receives a percept every simulated second

#: queue level thresholds: count <= upper bound -> level
QUEUE_LEVELS: tuple[tuple[str, int], ...] = (
    ("EMPTY", 0),
    ("LOW", 3),
    ("MEDIUM", 7),
    ("HIGH", 10**9),
)
QUEUE_LEVEL_NAMES: tuple[str, ...] = tuple(name for name, _ in QUEUE_LEVELS)

#: elapsed-green buckets: elapsed < upper bound -> bucket
TIMER_BUCKETS: tuple[tuple[str, float], ...] = (
    ("MIN", MIN_GREEN),
    ("NORMAL", 20.0),
    ("EXTENDED", 40.0),
    ("MAX", float("inf")),
)
TIMER_BUCKET_NAMES: tuple[str, ...] = tuple(name for name, _ in TIMER_BUCKETS)

# --------------------------------------------------------------------------- #
# Fixed-time baseline
# --------------------------------------------------------------------------- #
FIXED_GREEN_TIME = 20.0       # each axis gets 20 s green (+3 s yellow +2 s red)

# --------------------------------------------------------------------------- #
# Traffic demand
# --------------------------------------------------------------------------- #
#: density level -> base arrival rate per approach (vehicles / minute)
DENSITY_LEVELS = {
    1: ("Very low", 3.0),
    2: ("Low", 6.0),
    3: ("Medium", 9.0),
    4: ("High", 12.0),
    5: ("Very high", 15.0),
}
DEFAULT_DENSITY = 3

# --------------------------------------------------------------------------- #
# Metrics
# --------------------------------------------------------------------------- #
CONGESTION_QUEUE_THRESHOLD = 8   # an approach with >= 8 queued vehicles is congested
TIMESERIES_SAMPLE_INTERVAL = 1.0

# --------------------------------------------------------------------------- #
# Simulation
# --------------------------------------------------------------------------- #
SIM_DT = 0.05                 # physics step (s)
