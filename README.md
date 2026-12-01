# Smart Traffic Light Agent

A Python simulation of a four-way intersection where a **Table-Driven Agent** decides when the traffic lights change. Every decision comes from a predefined lookup table: the agent perceives the traffic, turns what it sees into a discrete state, looks that state up, and carries out the action stored there. The project includes a Pygame visualisation, a comparison with a conventional fixed-time controller, and a pytest suite of 87 tests.

![Main simulation view](docs/screenshots/main_agent.png)

---

## Contents

1. [Introduction](#1-introduction)
2. [Problem statement](#2-problem-statement)
3. [Objectives](#3-objectives)
4. [Technologies](#4-technologies)
5. [Table-driven agents: theory](#5-table-driven-agents-theory)
6. [System architecture](#6-system-architecture)
7. [Agent architecture](#7-agent-architecture)
8. [Percepts, states and actions](#8-percepts-states-and-actions)
9. [The lookup table](#9-the-lookup-table)
10. [Unknown states](#10-unknown-states)
11. [Simulation model](#11-simulation-model)
12. [Performance evaluation](#12-performance-evaluation)
13. [Installation](#13-installation)
14. [Running the simulation](#14-running-the-simulation)
15. [Testing](#15-testing)
16. [Screenshots](#16-screenshots)
17. [Known limitations](#17-known-limitations)

---

## 1. Introduction

Traffic lights at most junctions still run on fixed timers. A fixed plan gives each road the same green time whether it has twenty cars waiting or none. This project replaces the timer with a simple intelligent agent and measures the difference.

The agent is intentionally a **table-driven agent**, the most basic agent design in Russell & Norvig's *Artificial Intelligence: A Modern Approach*. It contains no learning, no search and no hand-written if/else policy. All of its behaviour is stored as data in [`traffic_agent/data/lookup_table.csv`](traffic_agent/data/lookup_table.csv).

## 2. Problem statement

Design an agent for a four-way (North, South, East, West) intersection that:

* observes traffic on all four approaches,
* decides which direction should have green,
* bases every decision on a predefined lookup table, and
* performs measurably better than a fixed-time signal under the same traffic.

The simulation must look and behave realistically enough to show this: vehicles queue, stop at red, react to yellow, and discharge when the light turns green.

## 3. Objectives

* Implement the percept → state → table lookup → action cycle with Python classes.
* Make every decision traceable to a specific table row.
* Handle states missing from the table in a documented way that is still table-driven.
* Simulate variable arrival rates, traffic densities and demand patterns.
* Visualise the intersection and the agent's reasoning in real time with Pygame.
* Compare against a fixed-time controller on identical traffic, with charts and statistics.
* Verify the system with automated tests.

## 4. Technologies

| Technology | Used for |
|---|---|
| Python 3.10+ | Everything (developed on 3.13) |
| Pygame 2 | Graphical simulation and controls |
| Pandas | Time series, decision traces, comparison tables |
| Matplotlib | Comparison charts (PNG files and the in-app Compare view) |
| Pytest | Automated tests |

## 5. Table-driven agents: theory

An **agent** perceives its environment through *sensors* and acts on it through *actuators*. The **agent function** maps every possible percept history to an action. The **agent program** is the code that implements this function.

The **table-driven agent** implements the agent function as directly as possible: as a lookup table.

```
function TABLE-DRIVEN-AGENT(percept) returns an action
    persistent: percepts, a sequence, initially empty
                table, a table of actions, indexed by percept sequences
    append percept to the end of percepts
    action ← LOOKUP(percepts, table)
    return action
```

**Strengths.** The behaviour is fully explicit, auditable and easy to change. To change what the agent does, you edit a row. Every action can be explained by pointing to the row that produced it.

**The fundamental weakness** is size. Indexed by full percept *sequences*, the table needs Σₜ |P|ᵗ entries. Even our small sensor (four counts plus a phase) would need astronomically many rows after a few seconds. Nobody could build such a table, store it, or fill it in correctly.

**The practical form.** Every realistic table-driven agent therefore makes two reductions, and this project uses both:

1. **Percept abstraction.** Raw readings are discretised into a few levels. For example, 0–40 vehicles becomes EMPTY / LOW / MEDIUM / HIGH.
2. **Internal state instead of the full history.** The agent still keeps the percept sequence, but only stores the part of the history it needs. Here, that is *when it first saw the current green phase*, so it knows how long the green has lasted.

The table is then indexed by **state** = f(current percept, memory), not by the raw sequence. The decision mechanism is still a pure lookup. The table has 2,048 rows instead of an infinite number.

### How this implementation demonstrates the concept

| Concept | Where it is in the code |
|---|---|
| Environment | `TrafficEnvironment` (`environment.py`): vehicles, signals and arrivals |
| Sensors / percept | `TrafficEnvironment.get_percept()` → `Percept` (`percepts.py`) |
| Percept sequence | `TableDrivenAgent.percepts` (a bounded deque) |
| Internal state | `TableDrivenAgent.memory` (`InternalState`: phase and phase start time) |
| State interpretation | `TableDrivenAgent.interpret()` → `TrafficState` (`state.py`) |
| Lookup table | `LookupTable` (`lookup_table.py`), a `dict[TrafficState, TableEntry]` loaded from CSV |
| LOOKUP | `self.table.lookup(state)` in `TableDrivenAgent.program()` |
| Actions / actuators | `Action.KEEP` / `Action.SWITCH` → `TrafficEnvironment.apply_action()` |
| Performance measure | `PerformanceTracker` (`metrics.py`) |

## 6. System architecture

```
Smart-Traffic-Light-Agent/
├── main.py                      # launches the Pygame application
├── compare.py                   # runs the agent vs fixed-time evaluation
├── traffic_agent/
│   ├── config.py                # all constants (geometry, timings, thresholds)
│   ├── scenarios.py             # demand patterns, densities, Poisson arrivals
│   ├── vehicles.py              # Vehicle (IDM movement) + VehicleManager (lanes, queues, spawning)
│   ├── signals.py               # SignalController: phases, yellow, all-red, min-green
│   ├── environment.py           # TrafficEnvironment: step / get_percept / apply_action
│   ├── percepts.py              # Percept (sensor reading)
│   ├── state.py                 # TrafficState + discretisation
│   ├── actions.py               # Action enum (KEEP, SWITCH)
│   ├── lookup_table.py          # LookupTable: dict + CSV load/save
│   ├── data/lookup_table.csv    # ← the agent's entire behaviour (2,048 rows)
│   ├── table_builder.py         # design-time tool that authored the CSV (not used at runtime)
│   ├── agent.py                 # TableDrivenAgent
│   ├── baseline.py              # FixedTimeController
│   ├── simulation.py            # agent–environment loop
│   ├── metrics.py               # PerformanceTracker
│   ├── evaluation.py            # comparisons, aggregation, charts
│   └── gui/
│       ├── app.py               # main loop, controls, overlays
│       ├── renderer.py          # roads, sensors, lights, vehicles
│       ├── dashboard.py         # percept → state → lookup → action panel, metrics
│       ├── widgets.py           # buttons
│       └── theme.py             # colours and fonts
├── tests/                       # pytest suite
├── results/                     # evaluation output (CSV + PNG)
└── docs/screenshots/
```

The modules depend on each other in one direction only:

```
            ┌──────────────── Simulation (loop) ───────────────┐
            │                                                   │
   percept  │                                                   │  action
 ┌──────────▼─────────┐                              ┌──────────┴─────────┐
 │ TrafficEnvironment │── get_percept() ───────────▶ │  TableDrivenAgent  │
 │  ├ VehicleManager  │                              │  ├ percepts (seq)  │
 │  ├ SignalController│◀── apply_action(KEEP/SWITCH) │  ├ memory          │
 │  └ ArrivalGenerator│                              │  └ LookupTable ◀── lookup_table.csv
 └────────────────────┘                              └────────────────────┘
            │ step results
            ▼
   PerformanceTracker ──▶ evaluation (pandas, matplotlib) ──▶ GUI / results/
```

The environment knows nothing about how decisions are made. The agent knows nothing about vehicles or pixels: it only receives `Percept` objects. The GUI reads state from both, but never makes decisions.

## 7. Agent architecture

`TableDrivenAgent.program(percept)` is the whole agent:

```python
def program(self, percept):
    self.percepts.append(percept)           # 1. remember the percept
    self.update_memory(percept)             # 2. update internal state
    state = self.interpret(percept)         # 3. percept + memory -> TrafficState
    entry = self.table.lookup(state)        # 4. dictionary lookup
    if entry is not None:
        action = entry.action               # 5a. the table's action
    else:
        action = self.default_action        # 5b. documented default (KEEP)
    record Decision(time, percept, state, action, entry_id, rationale, ...)
    return action
```

The agent contains no other decision logic. A test checks that `agent.py` does not import the table designer. A second test inverts every row of the table and confirms that the agent obeys the inverted table.

**Decision cycle.** `Simulation.tick()` advances the physics by 0.05 s. Every **1 simulated second**, and immediately whenever a new green phase starts, the environment produces a percept, the agent returns an action, and the environment applies it. The agent is not consulted during yellow or all-red, because the signal hardware is already running a transition.

**Traceability.** Every call produces a `Decision` record with the percept, the state key, the table row id, the action and the row's rationale. The GUI shows these records live. `agent.trace_frame()` exports them as a pandas DataFrame, and `compare.py` writes one to `results/agent_decision_trace.csv`:

```
time,phase,count_N,count_S,count_E,count_W,phase_elapsed,state,table_hit,entry_id,action,source,rationale
1.1,NS_GREEN,0,0,1,0,1.0,NS|MIN|EMPTY|EMPTY|LOW|EMPTY,True,5,KEEP,table row #5,Minimum green not reached: hold phase
```

## 8. Percepts, states and actions

### Percepts (what the sensors report)

| Field | Meaning |
|---|---|
| `time` | simulation clock |
| `vehicle_counts[N/S/E/W]` | vehicles on each approach that have not yet entered the junction, including moving vehicles and vehicles queued off-screen |
| `queued_counts[N/S/E/W]` | how many of those are stopped (shown in the GUI only) |
| `phase` | `NS_GREEN`, `EW_GREEN` or `TRANSITION` |

### State (what the table is indexed by)

`TrafficState(phase, timer, north, south, east, west)`

| Component | Values | Derived from |
|---|---|---|
| `phase` | `NS`, `EW` | perceived phase |
| `timer` | `MIN` < 6 s ≤ `NORMAL` < 20 s ≤ `EXTENDED` < 40 s ≤ `MAX` | **internal state**: time since the agent first saw this phase |
| `north`…`west` | `EMPTY` (0), `LOW` (1–3), `MEDIUM` (4–7), `HIGH` (8+) | vehicle counts |

State space: 2 × 4 × 4⁴ = **2,048 states**. Each state has a canonical key such as `NS|NORMAL|LOW|EMPTY|HIGH|MEDIUM`.

### Actions

| Action | Effect |
|---|---|
| `KEEP` | keep the current green |
| `SWITCH` | end the current green: yellow (3 s) → all-red (2 s) → green for the cross direction |

The signal hardware (`SignalController`), not the agent, enforces yellow, all-red, and a 6 s minimum green, as in a real controller cabinet. If a `SWITCH` arrives during minimum green, the controller rejects it. The rejection is shown in the GUI, and the action stays in the agent's trace.

## 9. The lookup table

The table is a CSV file with one row per state:

```
id,phase,timer,north,south,east,west,action,rationale
374,NS,NORMAL,LOW,HIGH,LOW,LOW,KEEP,N-S demand (4) still comparable to E-W (2): hold
...
```

At startup, `LookupTable.from_csv()` loads it into a Python `dict` that maps `TrafficState → TableEntry(id, action, rationale)`. Lookups are O(1).

**How the table was authored.** Writing 2,048 rows by hand is error-prone, so the designer's intent was written down as six guidelines in `table_builder.py` and used **once, offline** to fill in the CSV. From then on, the CSV is the artefact: it can be reviewed, edited row by row, or replaced with `--table my_table.csv`. The agent never calls the builder. A test confirms that the shipped CSV matches the documented guidelines.

The guidelines (G = score of the green approaches, C = score of the waiting cross approaches, with EMPTY=0, LOW=1, MEDIUM=2, HIGH=3):

| # | Condition | Action | Why |
|---|---|---|---|
| 1 | timer = MIN | KEEP | let the green establish |
| 2 | C = 0 | KEEP | nobody is waiting on the cross street |
| 3 | G = 0 | SWITCH | green is being wasted on an empty road |
| 4 | timer = MAX | SWITCH | anti-starvation cap (about 40 s) |
| 5 | timer = NORMAL | SWITCH if C ≥ G + 2, or cross has HIGH while green ≤ LOW | cross demand clearly higher |
| 6 | timer = EXTENDED | SWITCH if C ≥ G, or cross has HIGH and green does not | stop extending once demand evens out |

Result: 1,126 KEEP rows and 922 SWITCH rows. The table is symmetric between the two axes, which a test also checks.

Press **T** in the app to browse the table with the row behind the latest decision highlighted.

## 10. Unknown states

The shipped table covers the whole state space, but the agent must still cope with a state that is not in its table. This happens when:

* someone supplies a partial or edited table (`--table`, `--partial-table 0.6`),
* a sensor reading is invalid (missing direction, negative count), or
* the state space is later extended without adding rows.

**Strategy:** the agent applies a single documented **default action, `KEEP`**. It records the decision as `source = "DEFAULT (unknown state)"`, increments `misses`, and logs the state key in `agent.unknown_states`. The GUI shows misses in red.

This is **not** a hidden fallback controller. The default is a constant, with no computation and no rules, so the agent stays table-driven. The limitation is real and deliberate: when many states are missing, the agent can hold a green for too long, because the table is the only source of knowledge. Run `python main.py --partial-table 0.6` to see this. The fix is to add the missing rows, not to add logic to the agent.

## 11. Simulation model

* **Geometry.** There is one inbound lane per approach, with right-hand traffic. Vehicles drive straight through.
* **Arrivals.** Each approach has a Poisson process with its own seeded random stream, so arrivals do not depend on the controller. Both controllers therefore see identical traffic for the same seed.
* **Density levels.** 1–5 = 3, 6, 9, 12 or 15 vehicles/min per approach (base rate).
* **Scenarios:**
  * `balanced`
  * `ns_heavy`
  * `ew_heavy`
  * `one_way_peak` (heavy from the North)
  * `rush_hour` (demand swings between the two axes over a 6-minute cycle)
* **Vehicle types.** Car, bus and motorbike, each with its own length and top speed.
* **Movement.** The **Intelligent Driver Model** gives smooth acceleration, braking, car-following gaps, queue formation and realistic queue discharge.
* **Signals:**
  * Red means stop at the line.
  * Yellow means stop if comfortable braking allows it, otherwise proceed (the dilemma-zone rule).
  * Once a vehicle passes the stop line, it is committed and continues through.
* **Backlog.** When a queue reaches the edge of the screen, new arrivals wait off-screen. They still count in the percept and in waiting time.
* **Safety.** A test runs 400 s of heavy traffic with each controller and asserts that conflicting directions are never in the junction box at the same time.

## 12. Performance evaluation

| Metric | Definition |
|---|---|
| Vehicles processed | vehicles whose front crossed the stop line |
| Average / maximum waiting time | time spent stopped before the stop line, including off-screen queueing, over processed vehicles |
| Average queue length | time-weighted mean of stopped vehicles, summed over all approaches |
| Vehicles per minute | processed ÷ elapsed minutes |
| Congestion time | time during which any approach had ≥ 8 queued vehicles |

`python compare.py` runs **6 traffic cases × 3 seeds × 600 s** for both controllers on identical arrivals. It writes these files to `results/`:

* `comparison_runs.csv`
* `comparison_summary.csv`
* `improvement_pct.csv`
* `agent_decision_trace.csv`
* three charts

Mean over seeds 1–3:

| Scenario | Density | Avg wait: agent / fixed | Avg queue: agent / fixed | Congestion: agent / fixed | Throughput Δ |
|---|---|---|---|---|---|
| balanced | 2 | **3.4 s** / 7.1 s | **1.3** / 2.8 | 0 s / 0.6 s | +1.7 % |
| balanced | 4 | **5.2 s** / 8.1 s | **4.0** / 6.2 | 6 s / 55 s | +1.0 % |
| ns_heavy | 4 | **4.7 s** / 25.0 s | **3.6** / 19.5 | 11 s / 392 s | +7.3 % |
| one_way_peak | 3 | **4.2 s** / 14.1 s | **2.4** / 8.1 | 5 s / 211 s | +2.7 % |
| rush_hour | 4 | **5.2 s** / 12.8 s | **4.0** / 10.1 | 10 s / 186 s | +1.1 % |
| balanced | 5 | **9.4 s** / 11.6 s | **9.0** / 11.2 | 134 s / 195 s | +0.1 % |

![Comparison charts](results/comparison_metrics.png)
![Queue over time](results/queue_timeseries.png)

**Interpretation.**

* **Unbalanced or shifting demand** (`ns_heavy`, `one_way_peak`, `rush_hour`): the agent cuts average waiting time by 59–81 % and almost eliminates congestion. It gives green where the queues are, while the fixed plan gives the quiet road the same 20 s.
* **Light traffic:** the agent avoids holding a red against an empty green, which halves waiting time.
* **Near saturation** (balanced, density 5): the gain shrinks to about 19 %. When every approach is HIGH, the best any two-phase controller can do is alternate, and a fixed plan already does that.
* **Throughput** is similar in most cases, because over 10 minutes both controllers eventually serve almost all arriving vehicles. The difference shows up in waiting and queueing.

The app's **Compare** button (**C**) runs the same comparison for the current scenario, density and seed, and shows the charts in a window over the simulation.

## 13. Installation

```bash
git clone <your-repo-url> Smart-Traffic-Light-Agent
cd Smart-Traffic-Light-Agent
python -m venv .venv
# Windows: .venv\Scripts\activate     macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
```

## 14. Running the simulation

```bash
python main.py                                   # default: balanced traffic, medium density
python main.py --scenario rush_hour --density 4
python main.py --controller fixed                # start with the fixed-time controller
python main.py --table path/to/table.csv         # run the agent with a different table
python main.py --partial-table 0.6               # unknown-state demo (60 % of rows kept)
python compare.py                                # full evaluation -> results/
python -m traffic_agent.table_builder            # regenerate lookup_table.csv from the guidelines
```

### Controls

| Button | Key | Action |
|---|---|---|
| Start / Pause | Space | start or pause the simulation |
| Reset | R | restart with the same seed |
| Density − / + | ↓ / ↑ | change traffic density (1–5) |
| Slower / Faster | ← / → | 0.5×, 1×, 2×, 4×, 8× speed |
| Scenario | S | cycle demand pattern |
| Use fixed-time / Use agent | M | swap controller (restarts the run) |
| Lookup table | T | browse the table; the active row is highlighted |
| Compare | C | agent vs fixed-time charts for the current settings |
| Help | H | explanation of the agent cycle |
| | Esc | close overlay / quit |

### Reading the screen

* **Left side.** The intersection. Approach sensor zones are tinted by level (green LOW, amber MEDIUM, red HIGH). Labels show count, level and any off-screen backlog. Arrows in the junction show the flow that currently has green. Brake lights glow on slowing or stopped vehicles.
* **Panel 1 – Percepts.** Live sensor counts per approach, with their level.
* **Panel 2 – State.** Signal phase, how long the green has lasted (internal state), the timer bucket, and the exact table key.
* **Panel 3 – Lookup → Action.** The chosen action, the table row it came from, that row's rationale, and table hits and misses.
* **Panel 4 – Decision trace.** The last four decisions with state, row and action.
* **Panel 5 – Performance.** Live metrics, plus a 2-minute queue sparkline.

## 15. Testing

```bash
python -m pytest            # 87 tests, about 3 s
python -m pytest -v tests/test_agent.py
```

| File | Covers |
|---|---|
| `test_lookup_table.py` | completeness (2,048 rows), valid actions, unique ids, specific entries, axis symmetry, CSV round-trip, the shipped CSV matching the documented design, invalid rows |
| `test_state_and_percepts.py` | level and timer boundaries, state keys, percept validity, percept collection from the environment (including backlog and excluding vehicles already in the junction) |
| `test_agent.py` | action selection, internal state, **every one of the 2,048 states reproduced through the agent and checked against the table**, obedience to an inverted table, a 300 s run where every decision traces to its row, unknown/invalid states, partial tables, the fixed-time schedule |
| `test_signals.py` | full phase sequence and timings, min-green enforcement, requests ignored during transitions, never two axes moving |
| `test_vehicles.py` | movement on green, stopping at red, restart, car-following gap, dilemma zone, committed vehicles, waiting-time accumulation, backlog wait, queue formation, lane geometry, **no conflicting vehicles in the junction** |
| `test_metrics_and_evaluation.py` | wait statistics, time-weighted queue, congestion, throughput, sampling, controller-independent arrivals, comparison output, charts |
| `test_gui.py` | headless rendering, keyboard and mouse controls, overlays |

GUI tests use SDL's dummy video driver, so they run without a display.

## 16. Screenshots

| | |
|---|---|
| ![Agent running](docs/screenshots/main_agent.png) **Agent running** (rush hour, high density) | ![Fixed-time](docs/screenshots/main_fixed.png) **Fixed-time controller** on N-S-heavy traffic: long queues build up |
| ![Lookup table](docs/screenshots/lookup_table.png) **Lookup table browser**: the row behind the current decision is highlighted | ![Compare](docs/screenshots/comparison.png) **In-app comparison** on identical traffic |
| ![Unknown state](docs/screenshots/unknown_state.png) **Partial table**: `DEFAULT` decisions and misses shown in red | ![Help](docs/screenshots/help.png) **Help overlay** |

To regenerate them headlessly:

```bash
python main.py --headless --scenario rush_hour --density 4 --warmup 140 --autostart --frames 3 --screenshot docs/screenshots/main_agent.png
```

## 17. Known limitations

* **State abstraction loses information.** Nine and thirty vehicles are both `HIGH`. Waiting time is not part of the state, so a single car can wait up to the MAX bucket (about 40 s plus transitions) before the starvation rule acts.
* **Table size grows exponentially.** Adding one more level per approach or one more percept dimension multiplies the table. That is the classic table-driven trade-off, and the reason the state is kept coarse.
* **The table is only as good as its author.** The agent cannot improve it or generalise from it. Unknown states fall back to a fixed `KEEP`, which can hold a green too long when a table is very incomplete (see §10).
* **Two-phase, straight-through traffic only.** There are no turning movements, protected left-turn phases, pedestrians or emergency vehicles. Each approach has a single lane.
* **Idealised sensing.** The approach sensor counts every vehicle exactly, including the off-screen backlog. There is no sensor noise or detector range.
* **Simplified physics.** Vehicles follow IDM in one dimension per lane, and their stopping at a red line is ideal.
* **Evaluation scope.** The metrics come from simulation, not from real traffic data. The fixed-time baseline uses one plan (20 s/20 s). A carefully tuned or actuated controller would be a stronger baseline.
