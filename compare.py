"""Run the head-to-head evaluation and write charts + CSVs to ./results.

Usage:
    python compare.py                      # 6 traffic cases x 3 seeds x 600 s
    python compare.py --duration 300 --seeds 1 2
"""

from __future__ import annotations

import argparse

import pandas as pd

from traffic_agent.evaluation import aggregate, improvement_table, write_report


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--duration", type=float, default=600.0, help="simulated seconds per run")
    p.add_argument("--seeds", type=int, nargs="+", default=[1, 2, 3])
    p.add_argument("--out", default="results")
    args = p.parse_args()

    paths = write_report(args.out, seeds=args.seeds, duration=args.duration,
                         progress=lambda m: print("  running", m))
    agg = pd.read_csv(paths["summary"])
    pd.set_option("display.width", 160)
    print("\nMean metrics per case:\n")
    print(agg.to_string(index=False))
    print("\nAgent vs fixed-time (% change; negative wait/queue/congestion = agent better):\n")
    print(improvement_table(aggregate(pd.read_csv(paths["runs"]))).to_string(index=False))
    print("\nWrote:")
    for k, v in paths.items():
        print(f"  {k:12s} {v}")


if __name__ == "__main__":
    main()
