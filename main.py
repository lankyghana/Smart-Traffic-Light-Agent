"""Launch the Smart Traffic Light Agent simulation.

Examples:
    python main.py
    python main.py --scenario rush_hour --density 4
    python main.py --controller fixed
    python main.py --table my_table.csv          # run the agent with another table
    python main.py --partial-table 0.8           # demo unknown-state handling
"""

from __future__ import annotations

import argparse

from traffic_agent import config
from traffic_agent.lookup_table import LookupTable
from traffic_agent.scenarios import SCENARIO_ORDER


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--scenario", choices=SCENARIO_ORDER, default="balanced")
    p.add_argument("--density", type=int, choices=sorted(config.DENSITY_LEVELS), default=config.DEFAULT_DENSITY)
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--controller", choices=["agent", "fixed"], default="agent")
    p.add_argument("--table", help="path to a lookup table CSV (default: bundled table)")
    p.add_argument("--partial-table", type=float, metavar="FRACTION",
                   help="use a table that keeps only this fraction of rows (unknown-state demo)")
    p.add_argument("--screenshot", help="save a screenshot to this path and exit (use with --frames)")
    p.add_argument("--frames", type=int, help="exit after N frames")
    p.add_argument("--warmup", type=float, default=0.0, help="simulate N seconds before showing the window")
    p.add_argument("--autostart", action="store_true", help="start running immediately")
    p.add_argument("--overlay", choices=["help", "table", "compare"], help="open an overlay on start")
    p.add_argument("--headless", action="store_true", help="use SDL's dummy video driver")
    args = p.parse_args()

    if args.headless:
        from traffic_agent.gui.app import headless
        headless()
    from traffic_agent.gui.app import TrafficApp

    table = None
    if args.table:
        table = LookupTable.from_csv(args.table)
    elif args.partial_table is not None:
        from traffic_agent.table_builder import build_partial_table
        table = build_partial_table(args.partial_table)

    app = TrafficApp(args.scenario, args.density, args.seed, table, args.controller)
    if args.warmup:
        app.started = True
    if args.overlay:
        if args.warmup:
            for _ in range(int(args.warmup / config.SIM_DT)):
                app.sim.tick(config.SIM_DT)
            args.warmup = 0
        app.toggle_overlay(args.overlay)
    app.run(max_frames=args.frames, screenshot=args.screenshot, autostart=args.autostart, warmup=args.warmup)


if __name__ == "__main__":
    main()
